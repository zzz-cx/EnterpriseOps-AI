const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

export type ChatCitation = {
  chunk_id: string;
  document_id: string;
  title: string;
  source: string;
  uri: string;
  heading?: string | null;
  score: number;
  snippet: string;
};

export type TraceStepPayload = {
  node?: string;
  detail?: string;
  [k: string]: unknown;
};

export type ChatReply = {
  session_id: string;
  trace_id: string;
  content: string;
  model: string;
  status: string;
  approval_id?: string | null;
  citations?: ChatCitation[];
  node_trace?: TraceStepPayload[];
};

export async function createChatSession(
  title?: string,
  context?: { cluster?: string; namespace?: string },
) {
  const res = await fetch(`${API_BASE}/api/v1/chat/sessions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title, context }),
  });
  if (!res.ok) {
    throw new Error(`API ${res.status}: ${await res.text()}`);
  }
  return res.json() as Promise<{ session_id: string }>;
}

export async function postChatMessage(
  sessionId: string,
  content: string,
  context?: { cluster?: string; namespace?: string },
) {
  const res = await fetch(`${API_BASE}/api/v1/chat/sessions/${sessionId}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content, context }),
  });
  if (!res.ok) {
    throw new Error(`API ${res.status}: ${await res.text()}`);
  }
  return res.json() as Promise<ChatReply>;
}

export type StreamCallbacks = {
  onMeta?: (meta: { session_id: string; trace_id: string }) => void;
  onNode?: (step: TraceStepPayload, fullTrace: TraceStepPayload[]) => void;
  onToken?: (delta: string) => void;
};

export async function postChatMessageStream(
  sessionId: string,
  content: string,
  context: { cluster?: string; namespace?: string } | undefined,
  callbacks: StreamCallbacks,
): Promise<ChatReply> {
  const res = await fetch(`${API_BASE}/api/v1/chat/sessions/${sessionId}/messages/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify({ content, context }),
  });
  if (!res.ok || !res.body) {
    throw new Error(`API ${res.status}: ${await res.text()}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let finalReply: ChatReply | null = null;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let sepIdx = buffer.indexOf("\n\n");
    while (sepIdx !== -1) {
      const rawEvent = buffer.slice(0, sepIdx);
      buffer = buffer.slice(sepIdx + 2);
      sepIdx = buffer.indexOf("\n\n");

      let eventName = "message";
      const dataLines: string[] = [];
      for (const line of rawEvent.split(/\r?\n/)) {
        if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataLines.push(line.slice(5).trimStart());
        }
      }
      if (dataLines.length === 0) continue;
      const parsed = JSON.parse(dataLines.join("\n"));

      if (eventName === "meta") {
        callbacks.onMeta?.(parsed);
      } else if (eventName === "node") {
        callbacks.onNode?.(parsed.step ?? {}, parsed.node_trace ?? []);
      } else if (eventName === "token") {
        if (parsed.delta) callbacks.onToken?.(String(parsed.delta));
      } else if (eventName === "done") {
        finalReply = parsed as ChatReply;
      } else if (eventName === "error") {
        throw new Error(parsed.detail || "stream error");
      }
    }
  }

  if (!finalReply) {
    throw new Error("stream ended without final response");
  }
  return finalReply;
}

export async function getHealth() {
  const res = await fetch(`${API_BASE}/api/v1/health`);
  return res.json();
}

export function apiBaseUrl() {
  return API_BASE;
}
