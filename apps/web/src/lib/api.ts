const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export async function createChatSession(title?: string) {
  const res = await fetch(`${API_BASE}/api/v1/chat/sessions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title }),
  });
  if (!res.ok) {
    throw new Error(`API ${res.status}: ${await res.text()}`);
  }
  return res.json() as Promise<{ session_id: string }>;
}

export async function postChatMessage(sessionId: string, content: string) {
  const res = await fetch(`${API_BASE}/api/v1/chat/sessions/${sessionId}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content }),
  });
  if (!res.ok) {
    throw new Error(`API ${res.status}: ${await res.text()}`);
  }
  return res.json() as Promise<{
    session_id: string;
    trace_id: string;
    content: string;
    model: string;
    status: string;
  }>;
}

export async function getHealth() {
  const res = await fetch(`${API_BASE}/api/v1/health`);
  return res.json();
}
