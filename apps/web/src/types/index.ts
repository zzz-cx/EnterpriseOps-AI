export type ChatMessage = {
  role: "user" | "assistant" | "system";
  content: string;
};

export type TraceNode = {
  name: string;
  status: "pending" | "running" | "ok" | "error";
  latency_ms?: number;
};
