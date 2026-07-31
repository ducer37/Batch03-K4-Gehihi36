#!/usr/bin/env python3
"""
discord_bot.py — Discord Bot cho Discord Knowledge Finder
Nhóm Gehihi36 — AI Thực Chiến Batch 03

Các chế độ hoạt động:
──────────────────────
1. CHAT VỚI BOT (LLM AGENT + TOOL CALLING):
   Tag @bot hoặc nhắn tin bất kỳ (vd: "Ở kênh Lý thuyết phòng D302 hãy tìm link slide lecturer đã cung cấp")
   → LLM nhận diện intent → Tự động gọi tool `search_discord_knowledge` → Tìm kiếm & Trả lời tự nhiên kèm Link/Citation.

2. CRAWL MODE (!crawl):
   Chỉ Mentor/Admin/Giảng viên mới được phép gọi
   Bot đọc lịch sử channel → lưu vào discord_snapshot_sample.json

3. TÌM KIẾM THỦ CÔNG (!search <query>):
   Tìm trực tiếp từ snapshot bằng Keyword / Semantic Retriever.

Cách chạy:
    python3 codebase/src/discord_bot.py
"""

import os
import sys
import json
import asyncio
import re
from pathlib import Path
from datetime import datetime, timezone

# Thêm thư mục src vào path để import ingest, retriever
sys.path.insert(0, str(Path(__file__).parent))

import discord
from discord.ext import commands

# ─────────────────────────────────────────────
# LOAD .ENV
# ─────────────────────────────────────────────

def load_env(env_path: str = ".env") -> dict:
    """Load .env file thủ công."""
    env = {}
    p = Path(env_path)
    if not p.exists():
        return env
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        env[key.strip()] = value.strip()
    return env


ENV = load_env()

BOT_TOKEN      = ENV.get("DISCORD_BOT_TOKEN") or os.environ.get("DISCORD_BOT_TOKEN", "")
GROQ_API_KEY   = ENV.get("GROQ_API_KEY") or os.environ.get("GROQ_API_KEY", "")
OPENAI_API_KEY = ENV.get("OPENAI_API_KEY") or os.environ.get("OPENAI_API_KEY", "")
SERVER_ID      = int(ENV.get("DISCORD_SERVER_ID", "0") or "0")
CRAWL_LIMIT    = int(ENV.get("CRAWL_LIMIT", "500"))
SNAPSHOT_PATH  = "codebase/data/discord_snapshot_sample.json"

# Channel whitelist: ID → (tên hiển thị, source_type)
CHANNEL_WHITELIST: dict[int, tuple[str, str]] = {}
for key, default_id in [
    ("CHANNEL_CHIA_SE_ID",   "1532588460857360429"),
    ("CHANNEL_HOI_DAP_ID",   "1532588460857360431"),
    ("CHANNEL_THONG_BAO_ID", "1532588460857360428"),
]:
    channel_name = key.replace("CHANNEL_", "").replace("_ID", "").lower().replace("_", "-")
    source_type  = "official" if "thong-bao" in channel_name else "community"
    raw_id = ENV.get(key, default_id).strip()
    if raw_id.isdigit():
        CHANNEL_WHITELIST[int(raw_id)] = (channel_name, source_type)


# ─────────────────────────────────────────────
# LAZY LOAD RETRIEVER
# ─────────────────────────────────────────────

_pipeline   = None
_retriever  = None

def get_retriever():
    global _pipeline, _retriever
    if _retriever is not None:
        return _retriever
    try:
        from ingest import IngestPipeline
        from retriever import Retriever
        _pipeline  = IngestPipeline(SNAPSHOT_PATH).run()
        _retriever = Retriever(_pipeline)
    except Exception as e:
        print(f"[BOT][WARN] Không load được Retriever nặng: {e}")
        _retriever = None
    return _retriever


# ─────────────────────────────────────────────
# SNAPSHOT MANAGEMENT
# ─────────────────────────────────────────────

def load_snapshot() -> list[dict]:
    p = Path(SNAPSHOT_PATH)
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []

def save_snapshot(records: list[dict]):
    Path(SNAPSHOT_PATH).parent.mkdir(parents=True, exist_ok=True)
    Path(SNAPSHOT_PATH).write_text(
        json.dumps(records, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


# ─────────────────────────────────────────────
# SEARCH TOOL DÙNG CHO LLM FUNCTION CALLING
# ─────────────────────────────────────────────

def is_system_or_bot_msg(author_obj, content: str) -> bool:
    """Kiểm tra tin nhắn do bot gửi hoặc các lệnh hệ thống (!crawl, !search,status status)."""
    if getattr(author_obj, "bot", False):
        return True
    c = content.strip()
    if c.startswith("!"):
        return True
    system_keywords = ["📥 đọc", "⏳ đang crawl", "🔎 đang tìm", "📌 dưới đây", "🤖 xin chào"]
    c_lower = c.lower()
    return any(kw in c_lower for kw in system_keywords)

def search_discord_knowledge_tool(query: str, channel_filter: str = "") -> list[dict]:
    """
    Tool tìm kiếm dữ liệu Discord snapshot theo query và channel filter.
    """
    records = load_snapshot()
    if not records:
        return []

    query_words = set(re.sub(r'[^\w\s]', ' ', query.lower()).split())
    chan_filter_clean = channel_filter.lower().strip() if channel_filter else ""

    scored = []
    for i, rec in enumerate(records):
        rec_channel = rec.get("channel", "").lower()
        rec_title   = rec.get("title", "").lower()
        rec_content = rec.get("content", "").lower()
        full_text   = f"{rec_channel} {rec_title} {rec_content}"

        # Bỏ qua tin nhắn hệ thống / tin nhắn bot / tin nhắn lệnh
        if is_system_or_bot_msg(None, rec_content) or is_system_or_bot_msg(None, rec_title):
            continue

        # Kiểm tra channel filter nếu có
        if chan_filter_clean and chan_filter_clean not in rec_channel and chan_filter_clean not in full_text:
            continue

        text_words = set(re.sub(r'[^\w\s]', ' ', full_text).split())
        overlap = len(query_words & text_words)
        
        # Điểm tương đồng đơn giản
        score = overlap / (len(query_words) + 1)
        if rec.get("source_type") == "official":
            score += 0.2

        if score > 0 or not query_words:
            scored.append((score, i, rec))

    scored.sort(key=lambda x: x[0], reverse=True)
    
    results = []
    for rank, (score, _, rec) in enumerate(scored[:5], start=1):
        results.append({
            "citation_id": rec.get("source_id", ""),
            "channel": rec.get("channel", ""),
            "source_type": rec.get("source_type", "community"),
            "title": rec.get("title", ""),
            "content": rec.get("content", "")[:300],
            "url": rec.get("url", ""),
            "score": round(score, 3)
        })
    return results

# ─────────────────────────────────────────────
# REAL-TIME DISCORD CHANNEL & FORUM SEARCH TOOL
# ─────────────────────────────────────────────

async def fetch_realtime_discord_messages_tool(guild: discord.Guild, channel_query: str, query_keyword: str = "", limit: int = 5) -> list[dict]:
    """
    Tìm kiếm kênh/thread/diễn đàn trong Server Discord theo tên (vd: 'D305', 'Lý thuyết', 'D302', 'Khoá 4'),
    sau đó đọc trực tiếp tin nhắn thời gian thực (Real-time) từ API Discord.
    """
    if not guild:
        return []

    c_query_clean = re.sub(r'[\s\-_]', '', channel_query.lower())
    k_query_clean = query_keyword.lower().strip()

    target_channels = []

    # 1. Quét tất cả Text Channels và Category Channels trong Server
    for ch in guild.channels:
        if isinstance(ch, (discord.TextChannel, discord.ForumChannel)):
            category_name = re.sub(r'[\s\-_]', '', ch.category.name.lower()) if ch.category else ""
            ch_name = re.sub(r'[\s\-_]', '', ch.name.lower())

            # Khớp tên kênh linh hoạt (ví dụ: 'd305' khớp với 'd-305', 'phong-d305', 'd305-ly-thuyet')
            if c_query_clean in ch_name or c_query_clean in category_name or any(part in ch_name for part in c_query_clean.split()):
                target_channels.append(ch)
            elif "thongbao" in c_query_clean or "lythuyet" in c_query_clean:
                if "thongbao" in ch_name or "lythuyet" in ch_name:
                    target_channels.append(ch)

    # 2. Quét các Active Threads (Diễn đàn / bài thảo luận)
    for thread in guild.threads:
        t_name = re.sub(r'[\s\-_]', '', thread.name.lower())
        if c_query_clean in t_name or any(part in t_name for part in c_query_clean.split()):
            if thread not in target_channels:
                target_channels.append(thread)

    if not target_channels:
        target_channels = [ch for ch in guild.text_channels]

    results = []
    # Từ khóa tài liệu phổ biến để nhận diện link / file
    DOC_KEYWORDS = {"slide", "tài liệu", "tai lieu", "file", "link", "drive", "pdf", "docx", "pptx", "bài giảng", "bai giang", "nộp bài", "form"}

    for ch in target_channels[:8]:  # Tăng số lượng kênh quét lên 8
        try:
            async for msg in ch.history(limit=50, oldest_first=False):
                raw_content = clean(msg.content or "")
                
                # Trích xuất File đính kèm
                attachment_text = ""
                if msg.attachments:
                    att_list = [f"📎 File đính kèm: [{att.filename}]({att.url})" for att in msg.attachments]
                    attachment_text = "\n".join(att_list)
                
                full_msg_text = f"{raw_content}\n{attachment_text}".strip()

                # Bỏ qua tin nhắn trống hoặc tin nhắn bot/hệ thống
                if not full_msg_text or is_system_or_bot_msg(msg.author, full_msg_text):
                    continue

                if not msg.attachments and is_trivial(raw_content):
                    continue

                # LỌC TỪ KHÓA TỰ NHIÊN LINH HOẠT (TÁCH TỪ ĐƠN LẺ)
                is_match = False
                has_attachment_or_link = bool(msg.attachments) or ("http://" in full_msg_text or "https://" in full_msg_text)
                
                if not k_query_clean:
                    is_match = True
                elif has_attachment_or_link:
                    # Nếu có File hoặc Link ➔ Luôn ưu tiên giữ lại!
                    is_match = True
                else:
                    # Kiểm tra xem có từ đơn lẻ nào trong query trùng với nội dung không
                    k_words = set(re.sub(r'[^\w\s]', ' ', k_query_clean).split())
                    msg_words = set(re.sub(r'[^\w\s]', ' ', full_msg_text.lower()).split())
                    if (k_words & msg_words) or any(doc_kw in full_msg_text.lower() for doc_kw in DOC_KEYWORDS):
                        is_match = True

                if not is_match:
                    continue

                url = f"https://discord.com/channels/{guild.id}/{ch.id}/{msg.id}"
                results.append({
                    "channel_name": getattr(ch, "name", str(ch)),
                    "author": str(msg.author.display_name or msg.author.name),
                    "is_official": is_author_official(msg.author),
                    "content": full_msg_text,
                    "created_at": msg.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "url": url
                })
                if len(results) >= limit * 2:
                    break
        except Exception as e:
            print(f"[REALTIME SEARCH WARN] Không thể đọc #{getattr(ch, 'name', '')}: {e}")

    # Sắp xếp ưu tiên: Tin nhắn từ Giảng viên/Official lên đầu -> Tin nhắn có File/Link -> Thời gian
    results.sort(key=lambda x: (x["is_official"], "📎" in x["content"] or "http" in x["content"]), reverse=True)
    return results[:limit]


# ─────────────────────────────────────────────
# LLM AGENT WITH FUNCTION CALLING
# ─────────────────────────────────────────────

async def ask_llm_agent(user_prompt: str, guild: discord.Guild = None) -> str:
    """
    Phân tích ý định người dùng và gọi Tool Search (Real-time Discord API hoặc Snapshot) bằng LLM.
    Bảo mật thông tin hệ thống, kiểm soát ngôn ngữ chuẩn mực.
    """
    prompt_lower = user_prompt.lower().strip()
    
    # 0. Small talk / Giới thiệu bản thân
    if any(kw in prompt_lower for kw in ["bạn là ai", "bạn là gì", "who are you", "bạn làm được gì", "xin chào", "chào bot", "trợ giúp", "help"]):
        return (
            "🤖 **Xin chào! Tôi là Trợ lý AI Discord Knowledge Finder** của môn học AI Thực Chiến (Nhóm Gehihi36).\n\n"
            "Tôi có thể giúp bạn:\n"
            "• 🔍 **Tìm kiếm real-time:** Tìm link slide, form nộp bài, tin nhắn gần nhất trong bất kỳ kênh/phòng/diễn đàn nào trên Discord.\n"
            "• ❓ **Giải đáp thắc mắc:** Nhắn câu hỏi trực tiếp hoặc tag tên tôi trong kênh chat.\n"
            "• 📥 **Crawl dữ liệu:** Dành cho Mentor/Admin sử dụng lệnh `!crawl`."
        )

    tools = [
        {
            "type": "function",
            "function": {
                "name": "fetch_realtime_discord_messages",
                "description": "Đọc và tìm kiếm tin nhắn TRỰC TIẾP REAL-TIME từ bất kỳ kênh chat, phòng học (D305, D302...), danh mục (Khoá 4), hoặc diễn đàn/thread nào trong Discord Server.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "channel_query": {
                            "type": "string",
                            "description": "Tên kênh, phòng học, lớp học hoặc diễn đàn cần tìm (ví dụ: 'D305', 'Lý thuyết', 'Thông báo', 'D302', 'Khoá 4')"
                        },
                        "query_keyword": {
                            "type": "string",
                            "description": "Từ khóa nội dung tin nhắn nếu có (ví dụ: 'slide', 'form nộp bài', 'link', 'deadline'). Để trống nếu tìm thông báo chung."
                        }
                    },
                    "required": ["channel_query"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "search_discord_knowledge",
                "description": "Tìm kiếm trong cơ sở dữ liệu snapshot Discord đã lưu trữ.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Từ khóa tìm kiếm chính"
                        },
                        "channel_filter": {
                            "type": "string",
                            "description": "Tên kênh cần lọc nếu có"
                        }
                    },
                    "required": ["query"]
                }
            }
        }
    ]

    messages = [
        {
            "role": "system",
            "content": (
                "Bạn là Trợ lý AI Discord Knowledge Finder chuyên nghiệp cho môn học AI Thực Chiến.\n"
                "QUY TẮC PHẢN HỒI (BẮT BUỘC):\n"
                "1. Luôn phản hồi bằng tiếng Việt lịch sự, thân thiện, rõ ràng và chuẩn mực.\n"
                "2. Tuyệt đối KHÔNG tiết lộ thông tin nội bộ hệ thống như tên nhà cung cấp (Groq, OpenAI), tên mô hình (Llama, GPT), API Key hay mã lỗi.\n"
                "3. Khi người dùng yêu cầu tìm tin nhắn, slide, form, link hay bài đăng trong kênh/phòng/diễn đàn cụ thể (vd: phòng D305, D302, diễn đàn Lý thuyết), "
                "hãy ưu tiên gọi tool `fetch_realtime_discord_messages` để đọc trực tiếp tin nhắn thời gian thực từ Discord.\n"
                "4. Hãy trích dẫn chính xác nội dung tin nhắn, tên người gửi (author), thời gian và LUÔN kèm đường link URL gốc."
            )
        },
        {"role": "user", "content": user_prompt}
    ]

    async def execute_tool_call(func_name, args):
        if func_name == "fetch_realtime_discord_messages":
            c_q = str(args.get("channel_query", ""))
            q_k = str(args.get("query_keyword", ""))
            try:
                lim = int(args.get("limit", 5))
            except Exception:
                lim = 5
            res = await fetch_realtime_discord_messages_tool(guild, c_q, q_k, lim)
            return json.dumps(res, ensure_ascii=False)
        elif func_name == "search_discord_knowledge":
            q = args.get("query", user_prompt)
            c = args.get("channel_filter", "")
            res = search_discord_knowledge_tool(q, c)
            return json.dumps(res, ensure_ascii=False)
        return "[]"

    # 1. THỬ DÙNG GROQ PROVIDER
    if GROQ_API_KEY:
        try:
            from groq import Groq
            client = Groq(api_key=GROQ_API_KEY)
            model_name = "llama-3.3-70b-versatile"

            res = client.chat.completions.create(
                model=model_name,
                messages=messages,
                tools=tools,
                tool_choice="auto",
                temperature=0.2
            )
            msg = res.choices[0].message
            if msg.tool_calls:
                messages.append(msg)
                for tc in msg.tool_calls:
                    args = json.loads(tc.function.arguments)
                    tool_result_str = await execute_tool_call(tc.function.name, args)
                    messages.append({
                        "tool_call_id": tc.id,
                        "role": "tool",
                        "name": tc.function.name,
                        "content": tool_result_str
                    })
                res2 = client.chat.completions.create(model=model_name, messages=messages)
                return res2.choices[0].message.content
            return msg.content or "Xin lỗi, tôi chưa tìm thấy thông tin phù hợp cho yêu cầu này."
        except Exception as e:
            print(f"[GROQ LOG] {e}")

    # 2. THỬ DÙNG OPENAI PROVIDER
    if OPENAI_API_KEY:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=OPENAI_API_KEY)
            res = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                tools=tools,
                tool_choice="auto",
                temperature=0.2
            )
            msg = res.choices[0].message
            if msg.tool_calls:
                messages.append(msg)
                for tc in msg.tool_calls:
                    args = json.loads(tc.function.arguments)
                    tool_result_str = await execute_tool_call(tc.function.name, args)
                    messages.append({
                        "tool_call_id": tc.id,
                        "role": "tool",
                        "name": tc.function.name,
                        "content": tool_result_str
                    })
                res2 = client.chat.completions.create(model="gpt-4o-mini", messages=messages)
                return res2.choices[0].message.content
            return msg.content or "Xin lỗi, tôi chưa tìm thấy thông tin phù hợp cho yêu cầu này."
        except Exception as e:
            print(f"[OPENAI LOG] {e}")

    # 3. FALLBACK LOCAL SEARCH (KHÔNG LỘ THÔNG TIN KỸ THUẬT)
    results = search_discord_knowledge_tool(user_prompt)
    if not results:
        return "Xin lỗi, hiện tại tôi chưa tìm thấy thông tin phù hợp trong dữ liệu của lớp."
    return "📌 **Dưới đây là các thông tin liên quan nhất tìm thấy từ Discord:**\n\n" + \
           "\n\n".join([f"• **[{r['title']}]({r['url']})** (Kênh: #{r['channel']})\n{r['content']}" for r in results[:3]])


# ─────────────────────────────────────────────
# HELPER AUTH
# ─────────────────────────────────────────────

def is_author_official(author) -> bool:
    if hasattr(author, "guild_permissions"):
        if author.guild_permissions.administrator or author.guild_permissions.manage_messages:
            return True
    if hasattr(author, "roles"):
        official_role_names = {"mentor", "giảng viên", "giang vien", "lab coach", "ta", "btc", "admin", "teacher"}
        for role in author.roles:
            if role.name.lower() in official_role_names:
                return True
    name_lower = author.name.lower()
    return any(kw in name_lower for kw in ["mentor", "giangvien", "labcoach", "admin", "ta_"])

EMOJI_ONLY = re.compile(r'^[\U0001F300-\U0001FFFF\U00002600-\U000027BF\s👍❤️😂🙏✅🎉🔥ok]+$', re.UNICODE)
TRIVIAL    = {"ok", "cảm ơn", "cam on", "thanks", "+1", "👍"}
MENTION_RE = re.compile(r"<@!?\d+>")

def clean(text: str) -> str:
    text = MENTION_RE.sub("", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()

def is_trivial(text: str) -> bool:
    s = text.strip().lower()
    return len(s) < 5 or s in TRIVIAL or bool(EMOJI_ONLY.match(s))

def auto_tag(text: str) -> list[str]:
    TAG_KW = {
        "deadline": "deadline", "lịch": "lịch", "slide": "slide",
        "link": "link", "recording": "recording", "lỗi": "debug",
        "bug": "debug", "api": "api", "prompt": "prompt", "llm": "llm",
    }
    lower = text.lower()
    return sorted({tag for kw, tag in TAG_KW.items() if kw in lower})[:4]

def msg_to_record(msg: discord.Message, channel_name: str, source_type: str) -> dict | None:
    raw_content = clean(msg.content or "")
    
    # Trích xuất thông tin File đính kèm
    attachment_text = ""
    if msg.attachments:
        att_list = [f"📎 File đính kèm: [{att.filename}]({att.url})" for att in msg.attachments]
        attachment_text = "\n".join(att_list)
        
    full_content = f"{raw_content}\n{attachment_text}".strip()

    if not full_content or is_system_or_bot_msg(msg.author, full_content):
        return None
    if not msg.attachments and is_trivial(raw_content):
        return None

    final_source_type = "official" if is_author_official(msg.author) else source_type
    url = f"https://discord.com/channels/{msg.guild.id}/{msg.channel.id}/{msg.id}"
    return {
        "source_id": f"{channel_name[:2]}_{msg.id}",
        "channel": channel_name,
        "source_type": final_source_type,
        "title": full_content.splitlines()[0][:80],
        "content": full_content,
        "comments": [],
        "url": url,
        "created_at": msg.created_at.replace(tzinfo=timezone.utc).isoformat(),
        "tags": auto_tag(full_content),
    }


# ─────────────────────────────────────────────
# BOT EVENT & COMMANDS
# ─────────────────────────────────────────────

intents = discord.Intents.default()
intents.message_content = True
intents.messages = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    print(f"\n[BOT] Logged in as: {bot.user} (ID: {bot.user.id})")
    print(f"[BOT] OpenAI LLM Status: {'✅ Registered' if OPENAI_API_KEY else '⚠️ Missing API Key'}")
    snapshot = load_snapshot()
    print(f"[BOT] Snapshot hiện tại: {len(snapshot)} records")
    print("[BOT] Sẵn sàng nhận câu hỏi chat tự do hoặc lệnh !crawl, !search.\n")


@bot.event
async def on_message(msg: discord.Message):
    """Xử lý tin nhắn: Commands, Tag @Bot, DM hoặc câu hỏi trực tiếp."""
    if msg.author.bot:
        return

    # Xử lý các lệnh prefix ! (vd: !crawl, !search, !status)
    if msg.content.startswith("!"):
        await bot.process_commands(msg)
        return

    # Kiểm tra xem bot có được tag @mention hoặc được nhắn trực tiếp không
    is_mentioned = bot.user in msg.mentions or isinstance(msg.channel, discord.DMChannel)
    is_in_whitelisted_channel = msg.channel.id in CHANNEL_WHITELIST

    # Nếu không tag bot và không phải channel whitelist -> bỏ qua tin nhắn chat thường
    if not is_mentioned and not is_in_whitelisted_channel:
        return

    clean_content = clean(msg.content)
    if is_trivial(clean_content):
        return

    # Kích hoạt LLM Agent với Tool Calling!
    async with msg.channel.typing():
        response_text = await ask_llm_agent(clean_content, msg.guild)
        await msg.reply(response_text, mention_author=False)


@bot.command(name="crawl")
async def cmd_crawl(ctx: commands.Context, mode: str = ""):
    """!crawl — Thu thập dữ liệu Discord tin nhắn (Chỉ Mentor/Admin)"""
    if not is_author_official(ctx.author):
        await ctx.reply("❌ Bạn không có quyền sử dụng lệnh này. Chỉ Mentor, Giảng viên hoặc Lab Coach mới có quyền crawl.")
        return

    await ctx.send(f"⏳ Đang crawl dữ liệu... (limit {CRAWL_LIMIT} tin/channel)")

    channels_to_crawl = []
    if mode == "all":
        for ch_id in CHANNEL_WHITELIST:
            ch = ctx.guild.get_channel(ch_id)
            if ch:
                channels_to_crawl.append(ch)
    else:
        channels_to_crawl = [ctx.channel]

    existing = load_snapshot()
    existing_ids = {r["source_id"] for r in existing}
    new_records = []

    for channel in channels_to_crawl:
        ch_name, src_type = CHANNEL_WHITELIST.get(channel.id, (channel.name, "community"))
        await ctx.send(f"📥 Đang đọc #{channel.name}...")

        all_msgs = {}
        async for message in channel.history(limit=CRAWL_LIMIT, oldest_first=True):
            all_msgs[message.id] = message

        ch_records = {}
        for msg_id, message in all_msgs.items():
            if message.reference and message.reference.message_id in all_msgs:
                continue
            rec = msg_to_record(message, ch_name, src_type)
            if rec and rec["source_id"] not in existing_ids:
                ch_records[msg_id] = rec

        new_records.extend(ch_records.values())

    all_records = existing + new_records
    save_snapshot(all_records)

    await ctx.send(
        f"✅ **Crawl thành công!**\n"
        f"• Đã thêm mới: **{len(new_records)}** bài viết\n"
        f"• Tổng số dữ liệu snapshot: **{len(all_records)}** bài viết\n"
        f"• Lưu tại: `{SNAPSHOT_PATH}`"
    )


@bot.command(name="search")
async def cmd_search(ctx: commands.Context, *, query: str = ""):
    """!search <query> — Tìm kiếm dữ liệu snapshot bằng Keyword search."""
    if not query:
        await ctx.send("⚠️ Cú pháp: `!search <từ khóa>`")
        return

    results = search_discord_knowledge_tool(query)
    if not results:
        await ctx.send("❌ Không tìm thấy thông tin phù hợp.")
        return

    embed = discord.Embed(title=f"🔍 Kết quả tìm kiếm: {query[:50]}", color=0x57F287)
    for r in results:
        embed.add_field(
            name=f"[{r['source_type'].upper()}] {r['title'][:60]}",
            value=f"{r['content'][:150]}...\n[Mở tin nhắn gốc]({r['url']}) · Kênh: `{r['channel']}`",
            inline=False
        )
    await ctx.send(embed=embed)


@bot.command(name="status")
async def cmd_status(ctx: commands.Context):
    """!status — Xem trạng thái snapshot."""
    records = load_snapshot()
    embed = discord.Embed(title="📊 Discord Knowledge Finder Status", color=0x5865F2)
    embed.add_field(name="Tổng records", value=str(len(records)), inline=True)
    embed.add_field(name="LLM Agent", value="✅ GPT-4o-mini Tool Calling" if OPENAI_API_KEY else "⚠️ Offline", inline=True)
    await ctx.send(embed=embed)


if __name__ == "__main__":
    if not BOT_TOKEN or BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("❌ Chưa có DISCORD_BOT_TOKEN trong .env")
        sys.exit(1)

    print("[BOT] Khởi động Discord Bot với LLM Agent...")
    bot.run(BOT_TOKEN, log_handler=None)
