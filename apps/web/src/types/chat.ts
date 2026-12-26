export type ChatRole = "user" | "assistant";

export type ChatMessage = {
  id: string;
  role: ChatRole;
  content: string;
  traceId?: string;
  model?: string;
  createdAt: string;
};

export type ChatSession = {
  id: string;
  /** Backend session id once created; local_* id stays in the URL. */
  remoteId?: string;
  title: string;
  cluster: string;
  namespace: string;
  messages: ChatMessage[];
  createdAt: string;
  updatedAt: string;
};

export type UserSettings = {
  defaultCluster: string;
  defaultNamespace: string;
  language: "zh-CN" | "en";
};
