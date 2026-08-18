const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export async function postChatMessage(sessionId: string, content: string) {
  const res = await fetch(`${API_BASE}/api/v1/chat/sessions/${sessionId}/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content }),
  });
  if (!res.ok) {
    throw new Error(`API ${res.status}: ${await res.text()}`);
  }
  return res.json();
}

export async function getHealth() {
  const res = await fetch(`${API_BASE}/api/v1/health`);
  return res.json();
}
