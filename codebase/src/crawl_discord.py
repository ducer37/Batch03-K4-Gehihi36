#!/usr/bin/env python3
"""
crawl_discord.py
────────────────
Chuyển đổi file JSON thô từ DiscordChatExporter (DCE) → discord_snapshot_sample.json
theo đúng schema yêu cầu của dự án Discord Knowledge Finder.

Cách dùng:
    python crawl_discord.py --input raw/ --output codebase/data/discord_snapshot_sample.json

Cần chạy DCE trước (xem CRAWL_GUIDE.md).
"""

import json
import re
import argparse
from pathlib import Path
from datetime import datetime, timezone

# ─────────────────────────────────────────────
# CẤU HÌNH KÊNH WHITELIST
# ─────────────────────────────────────────────
CHANNEL_CONFIG = {
    # channel_id → (prefix, tên hiển thị, source_type mặc định)
    "1527920185649008660": ("cs",  "chia-se",  "community"),
    "1527920188991864894": ("bh",  "bai-hoc",  "official"),
    "1527920177390293164": ("ch",  "chung",    "community"),
    "1527920232587333724": ("hd",  "hoi-dap",  "community"),
}

# Server ID (lấy từ URL Discord của bạn)
SERVER_ID = "1527920177123074048"  # ← thay bằng server ID thật nếu khác

# Danh sách role/username được coi là "official" (admin/mentor/BTC)
OFFICIAL_AUTHORS = {
    "admin", "mentor", "btc", "ta", "giang_vien", "instructor",
    "ta_minh", "ta_linh", "ta_anh",  # thêm username TA thật của khóa học
}

# Ngưỡng token tối thiểu để không bị coi là "rỗng"
MIN_CONTENT_LENGTH = 20

# ─────────────────────────────────────────────
# HÀM LÀM SẠCH DỮ LIỆU (Mục 4 trong spec)
# ─────────────────────────────────────────────
PII_PATTERNS = [
    (re.compile(r'\b\d{9,11}\b'), '[redacted]'),                          # số điện thoại
    (re.compile(r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}'), '[redacted]'),  # email
]

EMOJI_ONLY_PATTERN = re.compile(
    r'^[\U0001F300-\U0001FFFF\U00002600-\U000027BF\U0001F900-\U0001F9FF'
    r'\U0001FA00-\U0001FA6F\U0001FA70-\U0001FAFF\u2764\u2665\u2660-\u2667'
    r'\U0001F004\U0001F0CF\s👍❤️😂🙏✅🎉🔥💯ok ]+$',
    re.UNICODE
)

STANDALONE_REACTION_PATTERN = re.compile(
    r'(?<!\S)[👍❤️😂🙏✅🎉🔥💯]+(?!\S)'
)

MENTION_PATTERN = re.compile(r'<@!?\d+>')


def clean_text(text: str) -> str:
    """Làm sạch nội dung theo spec mục 4."""
    if not text:
        return ""

    # 1. Bỏ mention Discord (<@123456>)
    text = MENTION_PATTERN.sub('', text)

    # 2. Bỏ emoji reaction đứng riêng lẻ
    text = STANDALONE_REACTION_PATTERN.sub('', text)

    # 3. Ẩn danh hoá PII
    for pattern, replacement in PII_PATTERNS:
        text = pattern.sub(replacement, text)

    # 4. Chuẩn hoá khoảng trắng (nhưng giữ newline cho code block)
    lines = text.splitlines()
    cleaned_lines = [line.rstrip() for line in lines]
    text = '\n'.join(cleaned_lines).strip()

    return text


def is_empty_message(text: str) -> bool:
    """Kiểm tra message có phải là rỗng/vô nghĩa không."""
    if not text or len(text.strip()) < 3:
        return True
    stripped = text.strip()
    # Chỉ có emoji / ok / cảm ơn
    if EMOJI_ONLY_PATTERN.match(stripped):
        return True
    trivial = {'ok', 'okay', 'cảm ơn', 'cam on', 'thanks', 'thank you', '+1', '👍', '❤️'}
    if stripped.lower() in trivial:
        return True
    return False


def is_official(author_name: str) -> bool:
    """Kiểm tra tác giả có phải official (admin/mentor) không."""
    name_lower = author_name.lower()
    return any(official in name_lower for official in OFFICIAL_AUTHORS)


# ─────────────────────────────────────────────
# PARSER DCE JSON FORMAT
# ─────────────────────────────────────────────
def parse_dce_json(raw_path: Path) -> list[dict]:
    """
    Đọc một file JSON từ DiscordChatExporter và trả về list record
    theo schema chuẩn của dự án.

    DCE JSON format (khi export với --format Json):
    {
        "guild": { "id": "...", "name": "..." },
        "channel": { "id": "...", "name": "...", "type": "...", ... },
        "messages": [ { "id", "timestamp", "author", "content", "mentions", "attachments", "reactions", ... } ]
    }
    """
    with open(raw_path, encoding='utf-8') as f:
        data = json.load(f)

    channel_info = data.get('channel', {})
    channel_id   = channel_info.get('id', '')
    channel_name = channel_info.get('name', 'unknown')
    messages     = data.get('messages', [])

    config = CHANNEL_CONFIG.get(channel_id)
    if not config:
        print(f"  ⚠️  Kênh {channel_id} ({channel_name}) không nằm trong whitelist — bỏ qua.")
        return []

    prefix, display_name, default_source_type = config

    records = []
    counter = 1

    for msg in messages:
        raw_content = msg.get('content', '')
        author_obj  = msg.get('author', {})
        author_name = author_obj.get('name', 'unknown')
        msg_id      = msg.get('id', '')
        timestamp   = msg.get('timestamp', '')
        reference   = msg.get('reference', None)   # nếu là reply

        # Bỏ qua reply (lấy làm comment sau)
        if reference:
            continue

        # Làm sạch content
        content = clean_text(raw_content)

        # Bỏ qua message rỗng / vô nghĩa
        if is_empty_message(content):
            continue

        # Chỉ lấy message đủ dài
        if len(content) < MIN_CONTENT_LENGTH:
            continue

        # Xác định source_type
        source_type = 'official' if is_official(author_name) else default_source_type

        # Tạo title (dòng đầu tiên của message, tối đa 80 ký tự)
        first_line = content.splitlines()[0].strip()
        title = first_line[:80] + ('...' if len(first_line) > 80 else '')

        # URL gốc
        url = f"https://discord.com/channels/{SERVER_ID}/{channel_id}/{msg_id}"

        # Parse timestamp → ISO 8601
        try:
            dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            created_at = dt.isoformat()
        except Exception:
            created_at = timestamp

        # Thu thập comments (reply cho message này)
        comments = []
        for reply_msg in messages:
            ref = reply_msg.get('reference', {})
            if not ref:
                continue
            if str(ref.get('messageId', '')) != str(msg_id):
                continue
            reply_content = clean_text(reply_msg.get('content', ''))
            if is_empty_message(reply_content):
                continue
            reply_author = reply_msg.get('author', {}).get('name', 'unknown')
            reply_ts = reply_msg.get('timestamp', '')
            try:
                reply_dt = datetime.fromisoformat(reply_ts.replace('Z', '+00:00'))
                reply_created_at = reply_dt.isoformat()
            except Exception:
                reply_created_at = reply_ts

            comments.append({
                "author": reply_author,
                "text": reply_content,
                "created_at": reply_created_at,
            })

        # Tự động gắn tags từ keywords trong content
        tags = auto_tag(content, channel_name)

        source_id = f"{prefix}_{counter:04d}"
        counter += 1

        records.append({
            "source_id":   source_id,
            "channel":     display_name,
            "source_type": source_type,
            "title":       title,
            "content":     content,
            "comments":    comments,
            "url":         url,
            "created_at":  created_at,
            "tags":        tags,
        })

    print(f"  ✅ {raw_path.name}: {len(records)} record từ kênh #{display_name}")
    return records


# ─────────────────────────────────────────────
# AUTO TAGGING ĐƠN GIẢN
# ─────────────────────────────────────────────
TAG_KEYWORDS = {
    "langchain":    "langchain",
    "faiss":        "faiss",
    "rag":          "rag",
    "llm":          "llm",
    "openai":       "openai",
    "gemini":       "gemini",
    "gpt":          "gpt",
    "claude":       "claude",
    "deadline":     "deadline",
    "api":          "api",
    "bug":          "debug",
    "lỗi":          "debug",
    "fix":          "debug",
    "debug":        "debug",
    "prompt":       "prompt",
    "embedding":    "embedding",
    "vector":       "vector",
    "docker":       "docker",
    "python":       "python",
    "pip":          "pip",
    "github":       "github",
    "hackathon":    "hackathon",
    "spec":         "spec",
    "rubric":       "rubric",
    "agent":        "agent",
    "tool":         "tool-use",
    "retrieval":    "retrieval",
    "search":       "search",
    "cuda":         "gpu",
    "gpu":          "gpu",
    "training":     "training",
    "fine-tune":    "fine-tuning",
    "checkpoint":   "checkpoint",
    "slide":        "slide",
    "recording":    "recording",
    "deadline":     "deadline",
}


def auto_tag(content: str, channel: str) -> list[str]:
    """Gắn tags tự động dựa trên từ khoá trong content."""
    found = set()
    lower = content.lower()
    for keyword, tag in TAG_KEYWORDS.items():
        if keyword in lower:
            found.add(tag)
    tags = sorted(found)[:4]  # tối đa 4 tags
    return tags


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="Chuyển đổi JSON từ DiscordChatExporter → discord_snapshot_sample.json"
    )
    parser.add_argument(
        '--input', '-i',
        default='raw',
        help='Thư mục chứa file JSON thô từ DCE (mặc định: raw/)'
    )
    parser.add_argument(
        '--output', '-o',
        default='codebase/data/discord_snapshot_sample.json',
        help='Đường dẫn file output (mặc định: codebase/data/discord_snapshot_sample.json)'
    )
    parser.add_argument(
        '--server-id', '-s',
        default=SERVER_ID,
        help=f'Discord Server ID (mặc định: {SERVER_ID})'
    )
    args = parser.parse_args()

    input_dir  = Path(args.input)
    output_path = Path(args.output)

    if not input_dir.exists():
        print(f"❌ Thư mục input '{input_dir}' không tồn tại.")
        print("   Hãy chạy DCE trước để export JSON vào thư mục này.")
        return

    json_files = list(input_dir.glob('*.json'))
    if not json_files:
        print(f"❌ Không tìm thấy file .json nào trong '{input_dir}'.")
        return

    print(f"\n📂 Đọc {len(json_files)} file từ '{input_dir}'...")
    all_records = []
    for f in sorted(json_files):
        print(f"  → {f.name}")
        records = parse_dce_json(f)
        all_records.extend(records)

    print(f"\n📊 Tổng số record: {len(all_records)}")

    # Kiểm tra checklist tối thiểu
    official_count   = sum(1 for r in all_records if r['source_type'] == 'official')
    community_count  = sum(1 for r in all_records if r['source_type'] == 'community')
    channels = set(r['channel'] for r in all_records)

    print(f"   official:  {official_count}")
    print(f"   community: {community_count}")
    print(f"   kênh:      {', '.join(channels)}")

    if len(all_records) < 30:
        print(f"\n⚠️  WARNING: Chỉ có {len(all_records)} record (yêu cầu ≥ 30).")
        print("   Hãy export thêm dữ liệu từ DCE.")

    # Lưu output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(all_records, f, ensure_ascii=False, indent=2)

    print(f"\n✅ Đã lưu → {output_path}")

    # Validate JSON
    try:
        with open(output_path, 'r', encoding='utf-8') as f:
            json.load(f)
        print("✅ JSON hợp lệ (validate OK)")
    except json.JSONDecodeError as e:
        print(f"❌ JSON không hợp lệ: {e}")


if __name__ == '__main__':
    main()
