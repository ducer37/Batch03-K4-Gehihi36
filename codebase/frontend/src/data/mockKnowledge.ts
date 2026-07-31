import type { EngineCase } from "../types";

const passedTrace = (decision: EngineCase["decision"], reasonCode = "OK") => [
  { name: "classify intent", status: "passed" as const, detail: "Intent đã đủ rõ để định tuyến." },
  { name: "route source", status: "passed" as const, detail: "Chọn đúng vùng nguồn cần kiểm chứng." },
  { name: "retrieve", status: "passed" as const, detail: "Tìm thấy các chunk liên quan trong snapshot Discord." },
  {
    name: "sufficiency gate",
    status: decision === "ABSTAIN" ? ("blocked" as const) : ("passed" as const),
    detail: decision === "ABSTAIN" ? "Chưa đủ căn cứ chính thức để trả lời chắc chắn." : "Nguồn đủ điều kiện để trả lời.",
  },
  {
    name: "generate answer",
    status: decision === "ABSTAIN" ? ("pending" as const) : ("passed" as const),
    detail: decision === "ABSTAIN" ? "Bỏ qua tạo câu trả lời khẳng định." : "Tạo câu trả lời có citation.",
  },
  {
    name: "citation verification",
    status: decision === "ABSTAIN" ? ("blocked" as const) : ("passed" as const),
    detail: reasonCode === "OK" ? "Citation khớp nguồn và quyền hạn." : reasonCode,
  },
];

export const mockCases: EngineCase[] = [
  {
    id: "case-deadline",
    query: "Deadline nộp AI Spec là khi nào?",
    title: "Deadline nộp AI Spec",
    timestamp: "09:18",
    decision: "ANSWER",
    answer:
      "Deadline nộp AI Spec là 23:59 ngày 1. Nguồn được dùng là thông báo chính thức trong kênh Thông báo, nên có thể dùng để xác nhận deadline.",
    citations: [
      {
        id: "C1",
        label: "D001",
        sourceId: "D001-A1",
        quote: "Deadline nộp AI Spec là 23:59 ngày 1.",
      },
    ],
    sources: [
      {
        id: "D001-A1",
        title: "Thông báo deadline nộp AI Spec hackathon",
        authority: "Official",
        chunkKind: "announcement",
        score: 0.94,
        excerpt:
          "Deadline nộp AI Spec là 23:59 ngày 1. Spec cần có user job, evidence, lát cắt một câu, automation, risk scenarios, golden set và quality bar.",
        discordUrl: "https://discord.com/channels/example/D001",
        externalUrls: ["https://classroom.example/ai-spec"],
        used: true,
      },
      {
        id: "D002-T1",
        title: "Thread chia sẻ: kinh nghiệm viết prompt có guardrail",
        authority: "Community",
        chunkKind: "thread_post",
        score: 0.41,
        excerpt: "Một prompt tốt nên nói rõ phạm vi, tiêu chí từ chối, cách citation và cách hỏi lại khi input mơ hồ.",
        discordUrl: "https://discord.com/channels/example/D002",
        used: false,
        warnForDeadline: true,
      },
    ],
    trace: passedTrace("ANSWER"),
    telemetry: {
      intent: "find_deadline",
      requiredAuthority: "official",
      preferredAuthority: "official",
      decision: "ANSWER",
      reasonCode: "OK",
      selectedChunkIds: ["D001-A1"],
    },
    metrics: {
      tokenInput: 1184,
      tokenOutput: 92,
      estimatedCost: "$0.0019",
      latencyTotal: "1.28s",
      retrievalLatency: "82ms",
      llmLatency: "940ms",
      citationStatus: "verified",
      modelName: "gpt-4.1-mini",
      embeddingMode: "local hashing",
    },
  },
  {
    id: "case-guardrail",
    query: "Có thread nào chia sẻ về prompt guardrail không?",
    title: "Thread prompt guardrail",
    timestamp: "09:05",
    decision: "ANSWER",
    answer:
      "Có. Thread “kinh nghiệm viết prompt có guardrail” trong mục Chia sẻ nói về phạm vi, tiêu chí từ chối, citation và cách hỏi lại khi input mơ hồ. Một bình luận cũng gợi ý tách prompt classify và prompt answer để dễ eval hơn.",
    citations: [
      {
        id: "C1",
        label: "D002",
        sourceId: "D002-T1",
        quote: "phạm vi, tiêu chí từ chối, cách citation và cách hỏi lại",
      },
      {
        id: "C2",
        label: "D002-C01",
        sourceId: "D002-R1",
        quote: "tách prompt classify và prompt answer",
      },
    ],
    sources: [
      {
        id: "D002-T1",
        title: "Thread chia sẻ: kinh nghiệm viết prompt có guardrail",
        authority: "Community",
        chunkKind: "thread_post",
        score: 0.91,
        excerpt: "Một prompt tốt nên nói rõ phạm vi, tiêu chí từ chối, cách citation và cách hỏi lại khi input mơ hồ.",
        discordUrl: "https://discord.com/channels/example/D002",
        used: true,
      },
      {
        id: "D002-R1",
        title: "Bình luận trong thread prompt guardrail",
        authority: "Community",
        chunkKind: "thread_reply",
        score: 0.84,
        excerpt: "Nên tách prompt classify và prompt answer để dễ eval hơn.",
        discordUrl: "https://discord.com/channels/example/D002/D002-C01",
        used: true,
      },
    ],
    trace: passedTrace("ANSWER"),
    telemetry: {
      intent: "find_sharing_thread",
      requiredAuthority: "none",
      preferredAuthority: "community",
      decision: "ANSWER",
      reasonCode: "OK",
      selectedChunkIds: ["D002-T1", "D002-R1"],
    },
    metrics: {
      tokenInput: 1326,
      tokenOutput: 118,
      estimatedCost: "$0.0024",
      latencyTotal: "1.46s",
      retrievalLatency: "96ms",
      llmLatency: "1.02s",
      citationStatus: "verified",
      modelName: "gpt-4.1-mini",
      embeddingMode: "multilingual-e5-base",
    },
  },
  {
    id: "case-clarify",
    query: "Cái bài agent hôm trước đâu?",
    title: "Bài agent hôm trước",
    timestamp: "08:54",
    decision: "CLARIFY",
    answer: "Bạn muốn tìm thread Chia sẻ, link bài học, hay deadline/thông báo chính thức?",
    citations: [],
    sources: [],
    trace: [
      { name: "classify intent", status: "passed", detail: "Query có chủ đề nhưng thiếu loại nguồn cần tìm." },
      { name: "route source", status: "blocked", detail: "Cần người dùng làm rõ: Chia sẻ, link bài học hay Thông báo." },
      { name: "retrieve", status: "pending", detail: "Chưa truy xuất khi chưa rõ hướng tìm." },
      { name: "sufficiency gate", status: "pending", detail: "Đợi query cụ thể hơn." },
      { name: "generate answer", status: "passed", detail: "Sinh một câu hỏi làm rõ ngắn." },
      { name: "citation verification", status: "pending", detail: "Không cần kiểm citation cho clarify." },
    ],
    telemetry: {
      intent: "ambiguous",
      requiredAuthority: "unknown",
      preferredAuthority: "unknown",
      decision: "CLARIFY",
      reasonCode: "AMBIGUOUS_QUERY",
      selectedChunkIds: [],
    },
    metrics: {
      tokenInput: 414,
      tokenOutput: 24,
      estimatedCost: "$0.0006",
      latencyTotal: "440ms",
      retrievalLatency: "0ms",
      llmLatency: "210ms",
      citationStatus: "not required",
      modelName: "template-response",
      embeddingMode: "local hashing",
    },
  },
  {
    id: "case-abstain",
    query: "Lịch thi cuối khóa ngày nào?",
    title: "Lịch thi cuối khóa",
    timestamp: "08:42",
    decision: "ABSTAIN",
    answer:
      "Mình chưa tìm thấy nguồn chính thức đủ chắc để xác nhận. Bạn có thể kiểm tra các nguồn gần nhất bên dưới.",
    citations: [],
    sources: [
      {
        id: "D003-T1",
        title: "Thread chia sẻ: automation và augmentation trong sản phẩm AI",
        authority: "Community",
        chunkKind: "thread_post",
        score: 0.38,
        excerpt: "Nếu sai thì đắt, nên để AI ở mức augment hoặc conditional. Nếu sai rẻ và user tự sửa được, có thể automate.",
        discordUrl: "https://discord.com/channels/example/D003",
        used: false,
        warnForDeadline: true,
      },
      {
        id: "D001-A1",
        title: "Thông báo deadline nộp AI Spec hackathon",
        authority: "Official",
        chunkKind: "announcement",
        score: 0.33,
        excerpt: "Thông báo này nói về deadline AI Spec, không xác nhận lịch thi cuối khóa.",
        discordUrl: "https://discord.com/channels/example/D001",
        used: false,
      },
    ],
    trace: passedTrace("ABSTAIN", "INSUFFICIENT_EVIDENCE"),
    telemetry: {
      intent: "find_deadline",
      requiredAuthority: "official",
      preferredAuthority: "official",
      decision: "ABSTAIN",
      reasonCode: "INSUFFICIENT_EVIDENCE",
      selectedChunkIds: [],
    },
    metrics: {
      tokenInput: 905,
      tokenOutput: 41,
      estimatedCost: "$0.0012",
      latencyTotal: "970ms",
      retrievalLatency: "74ms",
      llmLatency: "0ms",
      citationStatus: "blocked",
      modelName: "policy-gate",
      embeddingMode: "local hashing",
    },
  },
];

export const findMockCase = (query: string): EngineCase => {
  const normalized = query.trim().toLowerCase();
  return (
    mockCases.find((item) => item.query.toLowerCase() === normalized) ||
    mockCases.find((item) => normalized.includes("deadline") || normalized.includes("hạn")) ||
    mockCases[2]
  );
};
