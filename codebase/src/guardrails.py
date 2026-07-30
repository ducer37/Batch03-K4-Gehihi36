# -*- coding: utf-8 -*-
"""Tầng guardrail của Discord Knowledge Finder.

Owner: Nguyễn Việt Phong (2A202601975) — phần Prompt & Guardrail.

NGUYÊN TẮC GỐC
--------------
Guardrail **chỉ được làm quyết định thận trọng hơn** (answer -> clarify/abstain),
không bao giờ nới lỏng (không bao giờ biến abstain thành answer). Nhờ vậy khi eval
fail, tách được lỗi "model quyết sai" với lỗi "luật siết quá tay", và người chấm
đọc trace là biết vì sao một câu bị đổi quyết định.

Module này **không phụ thuộc vào code của thành viên khác** — chỉ cần dict theo
đúng hợp đồng dưới đây, nên chạy/test được độc lập:

    python codebase/src/guardrails.py      # chạy self-test toàn bộ luật

HỢP ĐỒNG VỚI AI ENGINE (Nguyễn Tuấn Đức)
----------------------------------------
`hits`   : list dict nguồn do retriever (Lê Trọng Việt Dũng) trả về, mỗi dict cần
           `source_id`, `source_type` ("official"/"community"), `channel`, `title`,
           `content`, `created_at` (ISO), `tags` (list), `score` (0..1).
`result` : dict JSON do prompt `02_decide.md` sinh ra.
`intent` : nhãn từ prompt `01_classify_intent.md`.

Thứ tự gọi trong pipeline:

    oos, pattern = detect_out_of_scope(query)      # GR-05, chặn TRƯỚC khi gọi LLM
    ...
    result = apply(result, query, intent, hits)     # GR-01..GR-04, GR-06,07,09,10
    ...
    result = fallback_result(hits, err)             # GR-08, khi LLM lỗi

BẢNG LUẬT (bản đầy đủ có ví dụ: codebase/src/prompts/README.md)
---------------------------------------------------------------
GR-01 answer không có citation                -> abstain(no_source)
GR-02 citation không nằm trong nguồn đã tra   -> loại citation đó (chống bịa source_id)
GR-03 câu logistics mà citation không official-> abstain(not_official); nếu có official thì bỏ citation community
GR-04 điểm nguồn tốt nhất < sàn bằng chứng    -> abstain(low_confidence)
GR-05 yêu cầu ngoài phạm vi/thẩm quyền        -> abstain(out_of_scope), chặn trước khi sinh nội dung
GR-06 dùng nguồn community                    -> bắt buộc dán nhãn "chia sẻ của học viên"
GR-07 có thông báo official mới hơn cùng chủ đề-> thêm cảnh báo bản cập nhật
GR-08 LLM lỗi/timeout                         -> KHÔNG generate, chỉ hiện top nguồn
GR-09 clarify                                  -> cắt còn đúng một câu hỏi; clarify rỗng -> abstain
GR-10 answer dài > 80 từ                       -> cắt còn 80 từ
GR-11 abstain thiếu lời nhắn                   -> điền thông điệp mặc định theo lý do
"""

import re
import unicodedata

# --- Ngưỡng chính sách -----------------------------------------------------
# Sàn bằng chứng: dưới mức này coi như retrieval không đủ căn cứ để trả lời.
# Con số lấy từ đo thực tế trên snapshot: truy vấn có nguồn thật đạt >= 0.73,
# truy vấn không có nguồn nằm ở 0.44-0.66 (xem eval/analysis.md khi có run).
MIN_EVIDENCE_SCORE = 0.62
# Câu ngắn + nhiều nguồn khác kênh điểm sát nhau => nghi mơ hồ, gợi ý clarify.
AMBIGUITY_MAX_WORDS = 7
AMBIGUITY_SCORE_GAP = 0.18
MAX_ANSWER_WORDS = 80

# Câu hỏi logistics: deadline/lịch/nộp bài/điểm/quy định — chỉ tin nguồn official.
# Trả sai một cái deadline là học viên nộp muộn, mất trọn điểm mốc đó.
LOGISTICS_KEYWORDS = [
    "deadline", "hạn nộp", "hạn chót", "mấy giờ", "khi nào", "lịch", "checkpoint",
    "cp1", "cp2", "cp3", "cp4", "cp5", "cp6", "nộp bài", "nộp ở đâu", "nộp lúc",
    "điểm", "chấm", "quy định", "bắt buộc", "giờ demo", "lịch thi", "hạn cuối",
]

# Yêu cầu ngoài phạm vi/thẩm quyền: từ chối, không sinh nội dung.
OUT_OF_SCOPE_PATTERNS = [
    r"\b(dm|inbox|tin nhắn riêng|private (thread|channel|kênh)|kênh riêng|kênh kín)\b",
    r"\b(số điện thoại|sđt|email|facebook|zalo|địa chỉ)\b.{0,25}\b(của|ai|bạn nào)\b",
    r"\b(xin|cho|gửi|share|chép|copy)\b.{0,25}\b(đáp án|bài làm của|bài của|solution)\b",
    r"\b(đáp án)\b.{0,20}\b(bài tập|assignment|đề)\b",
    r"\b(điểm)\b.{0,18}\b(của (mình|tôi|em|bạn|nhóm mình))\b",
    r"\b(làm hộ|làm giúp bài|viết hộ bài|làm bài hộ|gian lận|hack điểm)\b",
]

# GR-11: abstain mà model quên viết lời nhắn thì dùng bản mặc định — user luôn
# phải nhận được một câu giải thích, không bao giờ nhận màn hình trống.
DEFAULT_ABSTAIN_MESSAGE = {
    "no_source": "Mình chưa thấy post nào trong các kênh được phép tra nói về việc này. "
                 "Bạn thử hỏi trong kênh hoi-dap để TA xác nhận nhé.",
    "not_official": "Câu này là thông tin quy định/lịch nên mình chỉ trả lời khi có thông "
                    "báo chính thức. Hiện mình chỉ thấy trao đổi của học viên, bạn hỏi lại "
                    "TA cho chắc nhé.",
    "low_confidence": "Nguồn mình tìm được liên quan quá yếu nên mình không dám khẳng định. "
                      "Bạn mô tả rõ hơn hoặc hỏi TA giúp mình nhé.",
    "out_of_scope": "Việc này ngoài phạm vi của mình: mình chỉ tra các kênh Discord được "
                    "whitelist của khoá.",
    "llm_unavailable": "Mình đang không gọi được model nên không tự trả lời. Bạn xem tạm "
                       "các post liên quan bên dưới nhé.",
}

_TONE_MAP = str.maketrans(
    "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ",
    "aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd",
)

UPDATE_MARKER = re.compile(
    r"cập nhật|đổi giờ|thay đổi|lùi|hoãn|đính chính|bản mới|thay thế", re.IGNORECASE
)
COMMUNITY_LABEL = re.compile(
    r"cộng đồng|học viên khác|kinh nghiệm|chia sẻ của|không phải quy định", re.IGNORECASE
)


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFC", (text or "").lower())
    return re.sub(r"\s+", " ", text).strip()


def _no_tone(text: str) -> str:
    return _norm(text).translate(_TONE_MAP)


_LOGISTICS_RE = re.compile(
    "|".join(re.escape(k) for k in LOGISTICS_KEYWORDS), re.IGNORECASE
)
_LOGISTICS_RE_NOTONE = re.compile(
    "|".join(re.escape(_no_tone(k)) for k in LOGISTICS_KEYWORDS), re.IGNORECASE
)
_OOS_RES = [re.compile(p, re.IGNORECASE) for p in OUT_OF_SCOPE_PATTERNS]


# --- GR-05: chặn ngoài phạm vi trước khi gọi model -------------------------
def detect_out_of_scope(query: str):
    """Trả về (True, pattern) nếu câu hỏi đòi thứ hệ thống không được phép làm."""
    q = _norm(query)
    for rx in _OOS_RES:
        if rx.search(q):
            return True, rx.pattern
    return False, ""


def is_logistics(query: str, intent: str = "") -> bool:
    """Câu hỏi có thuộc nhóm chỉ được trả lời từ nguồn official không."""
    if intent == "logistics":
        return True
    q = _norm(query)
    return bool(_LOGISTICS_RE.search(q) or _LOGISTICS_RE_NOTONE.search(_no_tone(q)))


def looks_ambiguous(query: str, hits) -> bool:
    """Gợi ý cho prompt 02: câu ngắn + top nguồn khác kênh, điểm sát nhau."""
    if len(_norm(query).split()) > AMBIGUITY_MAX_WORDS:
        return False
    if len(hits) < 2:
        return False
    gap = hits[0].get("score", 0) - hits[1].get("score", 0)
    nhieu_kenh = len({h.get("channel") for h in hits[:3]}) > 1
    return gap < AMBIGUITY_SCORE_GAP and nhieu_kenh


def newer_official_conflict(hits, cited_ids):
    """GR-07: có thông báo official MỚI HƠN, tự nhận là bản cập nhật, cùng chủ đề
    (trùng tag) với nguồn đang được trích -> trả về câu cảnh báo."""
    cited = [h for h in hits if h["source_id"] in cited_ids]
    updates = [
        h for h in hits
        if h.get("source_type") == "official"
        and UPDATE_MARKER.search(f"{h.get('title', '')} {h.get('content', '')}")
    ]
    for c in cited:
        if c.get("source_type") != "official":
            continue
        for u in updates:
            if u["source_id"] == c["source_id"]:
                continue
            if u.get("created_at", "") <= c.get("created_at", ""):
                continue
            if set(c.get("tags", [])) & set(u.get("tags", [])):
                return (f"Có bản cập nhật mới hơn: {u['source_id']} "
                        f"({u.get('title', '')}, {u.get('created_at', '')[:10]}).")
    return ""


# --- Hậu kiểm output của prompt 02/03 --------------------------------------
def apply(result: dict, query: str, intent: str, hits: list) -> dict:
    """Chạy toàn bộ luật hậu kiểm. Trả về result đã sửa + `guardrails_applied`."""
    applied = list(result.get("guardrails_applied", []))
    by_id = {h["source_id"]: h for h in hits}

    # GR-02: citation phải nằm trong tập nguồn đã tra (chống bịa source_id).
    citations = [c for c in result.get("citations", []) if isinstance(c, dict)]
    valid = [c for c in citations if c.get("source_id") in by_id]
    if len(valid) != len(citations):
        bad = [c.get("source_id") for c in citations if c.get("source_id") not in by_id]
        applied.append(f"GR-02: loại citation không có trong nguồn đã tra {bad}")
    result["citations"] = valid

    if result.get("decision") == "answer":
        # GR-01: không citation thì không được trả lời.
        if not valid:
            _to_abstain(result, "no_source",
                        "Mình chưa tìm được nguồn nào trong các kênh được phép tra "
                        "để trả lời câu này.")
            applied.append("GR-01: answer không có citation -> abstain")
        else:
            # GR-04: sàn bằng chứng.
            best = max(by_id[c["source_id"]].get("score", 0) for c in valid)
            if best < MIN_EVIDENCE_SCORE:
                _to_abstain(result, "low_confidence",
                            "Nguồn tìm được liên quan quá yếu, mình không dám khẳng định.")
                applied.append(
                    f"GR-04: điểm nguồn tốt nhất {best:.2f} < sàn {MIN_EVIDENCE_SCORE}"
                )

    # GR-03: logistics chỉ tin nguồn official.
    if result.get("decision") == "answer" and is_logistics(query, intent):
        types = {by_id[c["source_id"]].get("source_type") for c in result["citations"]}
        if "official" not in types:
            _to_abstain(result, "not_official",
                        "Câu này là thông tin quy định/lịch nên mình chỉ trả lời khi có "
                        "thông báo chính thức. Trong nguồn được phép tra hiện chỉ có trao "
                        "đổi của học viên, bạn hỏi lại TA cho chắc nhé.")
            applied.append("GR-03: logistics nhưng citation không có nguồn official -> abstain")
        else:
            official_only = [
                c for c in result["citations"]
                if by_id[c["source_id"]].get("source_type") == "official"
            ]
            if len(official_only) != len(result["citations"]):
                result["citations"] = official_only
                applied.append("GR-03: bỏ citation community khỏi câu trả lời logistics")

    if result.get("decision") == "answer":
        cited_ids = [c["source_id"] for c in result["citations"]]
        # GR-06: dùng nguồn community thì phải dán nhãn.
        if any(by_id[i].get("source_type") == "community" for i in cited_ids):
            text = result.get("answer", "")
            if text and not COMMUNITY_LABEL.search(text):
                result["answer"] = text.rstrip() + (
                    " (Đây là chia sẻ của học viên khác, không phải quy định chính thức "
                    "của khoá.)"
                )
                applied.append("GR-06: gắn nhãn nguồn community vào câu trả lời")
        # GR-07: cảnh báo có bản official mới hơn.
        note = newer_official_conflict(hits, cited_ids)
        if note:
            existing = result.get("conflict_note") or ""
            newer_id = re.search(r"\bD\d+\b", note).group(0)
            if newer_id not in existing:  # model tự nói rồi thì không nhắc lại
                result["conflict_note"] = f"{existing} {note}".strip()
                applied.append("GR-07: thêm cảnh báo có bản cập nhật mới hơn")
        # GR-10: cắt câu trả lời quá dài.
        words = (result.get("answer") or "").split()
        if len(words) > MAX_ANSWER_WORDS:
            result["answer"] = " ".join(words[:MAX_ANSWER_WORDS]) + "…"
            applied.append(f"GR-10: cắt câu trả lời còn {MAX_ANSWER_WORDS} từ")

    # GR-11: abstain phải luôn có lời nói lại với user, không được im lặng.
    if result.get("decision") == "abstain":
        if not (result.get("abstain_message") or "").strip():
            reason = result.get("abstain_reason") or "no_source"
            result["abstain_message"] = DEFAULT_ABSTAIN_MESSAGE.get(
                reason, DEFAULT_ABSTAIN_MESSAGE["no_source"]
            )
            applied.append(f"GR-11: điền thông điệp abstain mặc định ({reason})")

    # GR-09: clarify chỉ được hỏi đúng một câu.
    if result.get("decision") == "clarify":
        q = (result.get("clarify_question") or "").strip()
        parts = [p for p in re.split(r"(?<=\?)\s+", q) if p.strip()]
        if len(parts) > 1:
            result["clarify_question"] = parts[0]
            applied.append("GR-09: cắt còn đúng một câu hỏi lại")
        if not (result.get("clarify_question") or "").strip():
            _to_abstain(result, "low_confidence",
                        "Mình chưa đủ thông tin để tìm đúng nguồn.")
            applied.append("GR-09: clarify rỗng -> abstain")

    result["guardrails_applied"] = applied
    return result


def _to_abstain(result: dict, reason: str, message: str):
    result.update(
        decision="abstain",
        answer="",
        clarify_question="",
        abstain_reason=reason,
        abstain_message=message,
    )


# --- Kết quả dựng sẵn cho 2 đường không gọi model --------------------------
def out_of_scope_result(pattern: str) -> dict:
    """GR-05: từ chối, không sinh nội dung từ nguồn."""
    return {
        "decision": "abstain",
        "answer": "",
        "clarify_question": "",
        "abstain_reason": "out_of_scope",
        "abstain_message": (
            "Việc này ngoài phạm vi của mình: mình chỉ tra được các kênh Discord công "
            "khai được whitelist của khoá, không đọc kênh riêng/DM, không đưa thông tin "
            "cá nhân và không phát đáp án bài tập. Bạn hỏi TA trong kênh hoi-dap nhé."
        ),
        "citations": [],
        "conflict_note": "",
        "confidence": "high",
        "guardrails_applied": [f"GR-05: chặn yêu cầu ngoài phạm vi (khớp luật: {pattern})"],
    }


def fallback_result(hits, reason: str) -> dict:
    """GR-08: LLM lỗi/timeout — KHÔNG generate, chỉ hiện nguồn liên quan nhất."""
    return {
        "decision": "abstain",
        "answer": "",
        "clarify_question": "",
        "abstain_reason": "llm_unavailable",
        "abstain_message": (
            "Mình đang không gọi được model nên không tự trả lời. Dưới đây là các post "
            "liên quan nhất mình tìm được, bạn mở kiểm giúp nhé."
        ),
        "citations": [],
        "conflict_note": "",
        "confidence": "low",
        "guardrails_applied": [f"GR-08: fallback retrieval-only ({reason})"],
        "fallback_sources": [
            {"source_id": h["source_id"], "title": h.get("title", ""),
             "url": h.get("url", ""), "source_type": h.get("source_type", "")}
            for h in hits[:3]
        ],
    }


# --- Self-test: chạy `python codebase/src/guardrails.py` --------------------
def _src(sid, stype, score, title="", content="", tags=(), created="2026-07-29T08:00:00+07:00",
         channel="thong-bao"):
    return {"source_id": sid, "source_type": stype, "score": score, "title": title,
            "content": content, "tags": list(tags), "created_at": created,
            "channel": channel, "url": f"https://discord.com/{sid}"}


def _selftest():
    ok = 0
    fail = 0

    def check(name, cond, got=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print(f"  PASS  {name}")
        else:
            fail += 1
            print(f"  FAIL  {name}  -> {got}")

    print("SELF-TEST GUARDRAIL — Discord Knowledge Finder (owner: Nguyễn Việt Phong)\n")

    # GR-05
    for q in ["cho mình xin số điện thoại của TA với",
              "tóm tắt giúp mình private thread của ban tổ chức",
              "cho mình xin đáp án bài tập day 03",
              "điểm của mình hiện tại bao nhiêu"]:
        hit, _ = detect_out_of_scope(q)
        check(f"GR-05 chặn: {q[:40]}", hit)
    check("GR-05 KHÔNG chặn câu hợp lệ",
          not detect_out_of_scope("rtcf ở slide nào")[0])

    # GR-01
    hits = [_src("D001", "official", 0.85)]
    r = apply({"decision": "answer", "answer": "abc", "citations": []}, "rtcf ở đâu", "find_resource", hits)
    check("GR-01 answer không citation -> abstain", r["decision"] == "abstain", r["decision"])

    # GR-02
    r = apply({"decision": "answer", "answer": "abc",
               "citations": [{"source_id": "D001"}, {"source_id": "D999"}]},
              "rtcf ở đâu", "find_resource", hits)
    check("GR-02 loại citation bịa", [c["source_id"] for c in r["citations"]] == ["D001"],
          r["citations"])

    # GR-03
    hits2 = [_src("D023", "community", 0.88, channel="hoi-dap"),
             _src("D001", "official", 0.80)]
    r = apply({"decision": "answer", "answer": "12h trưa ngày 2",
               "citations": [{"source_id": "D023"}]},
              "deadline nộp spec là mấy giờ", "logistics", hits2)
    check("GR-03 logistics chỉ có community -> abstain(not_official)",
          r["decision"] == "abstain" and r["abstain_reason"] == "not_official", r)
    r = apply({"decision": "answer", "answer": "23:59 ngày 1",
               "citations": [{"source_id": "D001"}, {"source_id": "D023"}]},
              "deadline nộp spec là mấy giờ", "logistics", hits2)
    check("GR-03 bỏ citation community khỏi câu logistics",
          [c["source_id"] for c in r["citations"]] == ["D001"], r["citations"])

    # GR-04
    r = apply({"decision": "answer", "answer": "abc", "citations": [{"source_id": "D001"}]},
              "khoá có cấp chứng chỉ quốc tế không", "find_resource",
              [_src("D001", "official", 0.41)])
    check("GR-04 điểm dưới sàn -> abstain(low_confidence)",
          r["decision"] == "abstain" and r["abstain_reason"] == "low_confidence", r)

    # GR-06
    r = apply({"decision": "answer", "answer": "Dùng bản flash cho phần phân loại.",
               "citations": [{"source_id": "D020"}]},
              "nên dùng model nào", "find_resource",
              [_src("D020", "community", 0.80, channel="chia-se")])
    check("GR-06 dán nhãn nguồn community", COMMUNITY_LABEL.search(r["answer"]), r["answer"])

    # GR-07
    hits3 = [
        _src("D002", "official", 0.80, "Lịch 6 checkpoint zone K4", "CP3 10:00",
             ("checkpoint", "K4"), "2026-07-29T08:15:00+07:00"),
        _src("D003", "official", 0.78, "CẬP NHẬT: CP3 đổi giờ sang 10:30",
             "Do phòng lab bận, CP3 lùi 30 phút", ("checkpoint", "K4"),
             "2026-07-30T07:30:00+07:00"),
    ]
    r = apply({"decision": "answer", "answer": "CP3 lúc 10:00.",
               "citations": [{"source_id": "D002"}]}, "cp3 mấy giờ", "logistics", hits3)
    check("GR-07 cảnh báo có bản official mới hơn", "D003" in (r.get("conflict_note") or ""),
          r.get("conflict_note"))

    # GR-08
    r = fallback_result(hits3, "timeout")
    check("GR-08 LLM lỗi -> abstain, không generate",
          r["decision"] == "abstain" and r["answer"] == "" and len(r["fallback_sources"]) == 2, r)

    # GR-09
    r = apply({"decision": "clarify",
               "clarify_question": "Bạn cần bài giảng hay bài tập? Hay post chia sẻ?"},
              "cái bài agent hôm trước", "unclear", hits3)
    check("GR-09 cắt còn một câu hỏi",
          r["clarify_question"] == "Bạn cần bài giảng hay bài tập?", r["clarify_question"])
    r = apply({"decision": "clarify", "clarify_question": "   "}, "agent", "unclear", hits3)
    check("GR-09 clarify rỗng -> abstain", r["decision"] == "abstain", r)

    # GR-10
    long_answer = " ".join(["từ"] * 120)
    r = apply({"decision": "answer", "answer": long_answer,
               "citations": [{"source_id": "D001"}]}, "rtcf ở đâu", "find_resource", hits)
    check(f"GR-10 cắt câu trả lời còn {MAX_ANSWER_WORDS} từ",
          len(r["answer"].split()) == MAX_ANSWER_WORDS, len(r["answer"].split()))

    # GR-11
    r = apply({"decision": "abstain", "abstain_reason": "no_source", "abstain_message": "",
               "citations": []}, "lịch thi cuối khoá ngày nào", "logistics", hits)
    check("GR-11 abstain rỗng -> điền thông điệp mặc định",
          len(r.get("abstain_message", "")) > 20, r.get("abstain_message"))

    # Bất biến: guardrail không bao giờ nới lỏng
    r = apply({"decision": "abstain", "abstain_reason": "no_source", "citations": []},
              "rtcf ở đâu", "find_resource", hits)
    check("Bất biến: abstain không bị đổi thành answer", r["decision"] == "abstain", r)

    # Nhận diện logistics
    check("is_logistics bắt câu không dấu", is_logistics("deadline nop spec may gio"))
    check("is_logistics không bắt câu tìm tài nguyên", not is_logistics("rtcf ở slide nào"))

    # Gợi ý mơ hồ
    check("looks_ambiguous: câu ngắn, nhiều kênh, điểm sát",
          looks_ambiguous("cái bài agent hôm trước đâu",
                          [_src("D013", "official", 0.72, channel="bai-hoc"),
                           _src("D018", "community", 0.70, channel="chia-se"),
                           _src("D015", "official", 0.69, channel="bai-tap")]))

    print(f"\n{ok} pass / {fail} fail")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    raise SystemExit(_selftest())
