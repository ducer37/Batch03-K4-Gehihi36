import type { FreshIndexResponse, RetrievalResult, Scope, SyncSummary } from "../types";

export const defaultScope: Scope = {
  course: "Khóa 4",
  category: "Thực hành",
  forum_channel_name: "Thực hành",
  class_name: "Lớp AI01",
};

export const syncSummary: SyncSummary = {
  last_synced: "31/07/2026 09:12",
  indexed_documents: 428,
  indexed_chunks: 2196,
  status: "stale",
};

const officialDeadline: RetrievalResult = {
  id: "K4-TH-AI01-DL-014",
  title: "Thông báo: link nộp lab và deadline tuần 03",
  excerpt:
    "Lab tuần 03 nộp qua form chính thức trước 23:59 ngày 02/08. Bài nộp cần kèm repository, README và ảnh kết quả chạy.",
  score: 0.92,
  authority: "official",
  source_kind: "announcement",
  chunk_kind: "announcement",
  scope: defaultScope,
};

const guardrailThread: RetrievalResult = {
  id: "K4-LT-AI01-THR-088",
  title: "Thread chia sẻ: prompt guardrail cho RAG answer",
  excerpt:
    "Guardrail nên tách thành ba lớp: scope dữ liệu, điều kiện từ chối, và citation verification trước khi trả lời.",
  score: 0.89,
  authority: "community",
  source_kind: "sharing_thread",
  chunk_kind: "thread_post",
  scope: {
    course: "Khóa 4",
    category: "Lý thuyết",
    forum_channel_name: "Lý thuyết",
    class_name: "Lớp AI01",
  },
};

const summaryThread: RetrievalResult = {
  id: "K4-TH-AI02-SUM-030",
  title: "Thread tổng kết: crawl snapshot Discord cho RAG",
  excerpt:
    "Snapshot nên lưu channel, forum post, comment, external URL và timestamp sync để engine biết dữ liệu có còn fresh không.",
  score: 0.86,
  authority: "community",
  source_kind: "sharing_thread",
  chunk_kind: "thread_summary",
  scope: {
    course: "Khóa 4",
    category: "Thực hành",
    forum_channel_name: "Thực hành",
    class_name: "Lớp AI02",
  },
};

const oldExamRumor: RetrievalResult = {
  id: "K3-LT-AI03-REP-102",
  title: "Bình luận hỏi về lịch kiểm tra cuối khóa",
  excerpt:
    "Một học viên hỏi lịch kiểm tra cuối khóa, nhưng thread không có phản hồi chính thức hoặc link thông báo xác nhận.",
  score: 0.44,
  authority: "community",
  source_kind: "sharing_thread",
  chunk_kind: "thread_reply",
  scope: {
    course: "Khóa 3",
    category: "Lý thuyết",
    forum_channel_name: "Lý thuyết",
    class_name: "Lớp AI03",
  },
};

export const mockResponses: FreshIndexResponse[] = [
  {
    id: "answer-official-link",
    query: "Link nộp lab ở đâu?",
    title: "Link nộp lab",
    timestamp: "09:24",
    decision: "ANSWER",
    answer:
      "Link nộp lab nằm trong thông báo chính thức của Khóa 4, mục Thực hành, Lớp AI01. Deadline đi kèm là 23:59 ngày 02/08, nên thông tin này đủ căn cứ để dùng.",
    reason_code: "SUFFICIENT_OFFICIAL_EVIDENCE",
    citations: [
      {
        title: officialDeadline.title,
        authority: "official",
        source_kind: "announcement",
        discord_deep_link: "https://discord.com/channels/example/K4-TH-AI01-DL-014",
        external_urls: ["https://forms.example/lab-week-03"],
      },
    ],
    results: [officialDeadline, guardrailThread],
    metrics: {
      input_tokens: 820,
      output_tokens: 112,
      estimated_cost_usd: 0.0042,
      retrieval_latency_ms: 180,
      generation_latency_ms: 1200,
      total_latency_ms: 1510,
      sync_status: "stale",
    },
    citation_verification: "passed",
  },
  {
    id: "answer-sharing-thread",
    query: "Có bài nào nói về prompt guardrail không?",
    title: "Prompt guardrail",
    timestamp: "09:18",
    decision: "ANSWER",
    answer:
      "Có một thread chia sẻ trong mục Lý thuyết nói trực tiếp về prompt guardrail cho RAG answer. Nội dung chính là tách guardrail thành scope dữ liệu, điều kiện từ chối và citation verification.",
    reason_code: "SUFFICIENT_COMMUNITY_EVIDENCE",
    citations: [
      {
        title: guardrailThread.title,
        authority: "community",
        source_kind: "sharing_thread",
        discord_deep_link: "https://discord.com/channels/example/K4-LT-AI01-THR-088",
        external_urls: ["https://github.com/example/rag-guardrail-notes"],
      },
    ],
    results: [guardrailThread, summaryThread],
    metrics: {
      input_tokens: 944,
      output_tokens: 138,
      estimated_cost_usd: 0.0048,
      retrieval_latency_ms: 164,
      generation_latency_ms: 980,
      total_latency_ms: 1288,
      sync_status: "fresh",
    },
    citation_verification: "passed",
  },
  {
    id: "clarify-scope",
    query: "Tóm tắt thread này",
    title: "Thiếu phạm vi thread",
    timestamp: "09:08",
    decision: "CLARIFY",
    answer: "Bạn đang hỏi cho khóa, mục và lớp nào? Nếu có tên thread hoặc link Discord, hãy thêm vào câu hỏi.",
    reason_code: "MISSING_SCOPE",
    citations: [],
    results: [summaryThread],
    metrics: {
      input_tokens: 392,
      output_tokens: 36,
      estimated_cost_usd: 0.0011,
      retrieval_latency_ms: 42,
      generation_latency_ms: 0,
      total_latency_ms: 140,
      sync_status: "fresh",
    },
    citation_verification: "not_required",
  },
  {
    id: "abstain-exam",
    query: "Deadline gần nhất là gì?",
    title: "Deadline gần nhất",
    timestamp: "08:56",
    decision: "ABSTAIN",
    answer:
      "Chưa có nguồn official đủ tin cậy trong phạm vi hiện tại để xác nhận deadline gần nhất. Bạn có thể đổi scope sang đúng khóa/lớp hoặc sync lại corpus rồi hỏi lại.",
    reason_code: "OFFICIAL_SOURCE_MISSING",
    citations: [],
    results: [oldExamRumor, summaryThread],
    fallback_results: [oldExamRumor],
    metrics: {
      input_tokens: 760,
      output_tokens: 58,
      estimated_cost_usd: 0.0025,
      retrieval_latency_ms: 188,
      generation_latency_ms: 0,
      total_latency_ms: 366,
      sync_status: "stale",
    },
    citation_verification: "failed",
  },
];

export const quickPrompts = [
  "Link nộp lab ở đâu?",
  "Có bài nào nói về prompt guardrail không?",
  "Tóm tắt thread này",
  "Deadline gần nhất là gì?",
];

export const findMockResponse = (query: string): FreshIndexResponse => {
  const normalized = query.trim().toLowerCase();
  return (
    mockResponses.find((item) => item.query.toLowerCase() === normalized) ||
    mockResponses.find((item) => normalized.includes("deadline") || normalized.includes("link")) ||
    mockResponses[2]
  );
};
