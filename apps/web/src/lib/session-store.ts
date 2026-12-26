import type { ChatMessage, ChatSession, UserSettings } from "@/types/chat";

const SESSIONS_KEY = "eops.chat.sessions.v1";
const SETTINGS_KEY = "eops.settings.v1";

function canUseStorage(): boolean {
  return typeof window !== "undefined" && !!window.localStorage;
}

function readSessions(): ChatSession[] {
  if (!canUseStorage()) return [];
  try {
    const raw = localStorage.getItem(SESSIONS_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as ChatSession[];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function writeSessions(sessions: ChatSession[]) {
  if (!canUseStorage()) return;
  localStorage.setItem(SESSIONS_KEY, JSON.stringify(sessions));
}

export function listSessions(): ChatSession[] {
  return readSessions().sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
}

export function getSession(id: string): ChatSession | undefined {
  return readSessions().find((s) => s.id === id);
}

export function upsertSession(session: ChatSession): void {
  const all = readSessions().filter((s) => s.id !== session.id);
  all.push(session);
  writeSessions(all);
}

export function deleteSession(id: string): void {
  writeSessions(readSessions().filter((s) => s.id !== id));
}

export function renameSession(id: string, title: string): void {
  const s = getSession(id);
  if (!s) return;
  upsertSession({ ...s, title: title.trim() || s.title, updatedAt: new Date().toISOString() });
}

export function appendMessages(id: string, messages: ChatMessage[], titleIfEmpty?: string): void {
  const s = getSession(id);
  if (!s) return;
  const nextTitle =
    s.messages.length === 0 && titleIfEmpty
      ? titleIfEmpty.slice(0, 40)
      : s.title;
  upsertSession({
    ...s,
    title: nextTitle,
    messages: [...s.messages, ...messages],
    updatedAt: new Date().toISOString(),
  });
}

export function bindRemoteSessionId(localId: string, remoteId: string): void {
  const s = getSession(localId);
  if (!s) return;
  upsertSession({
    ...s,
    remoteId,
    updatedAt: new Date().toISOString(),
  });
}

export function updateSessionContext(id: string, cluster: string, namespace: string): void {
  const s = getSession(id);
  if (!s) return;
  upsertSession({ ...s, cluster, namespace, updatedAt: new Date().toISOString() });
}

export function createLocalSession(partial?: Partial<ChatSession>): ChatSession {
  const settings = getSettings();
  const now = new Date().toISOString();
  const session: ChatSession = {
    id: partial?.id ?? `local_${crypto.randomUUID().replace(/-/g, "").slice(0, 16)}`,
    title: partial?.title ?? "新对话",
    cluster: partial?.cluster ?? settings.defaultCluster,
    namespace: partial?.namespace ?? settings.defaultNamespace,
    messages: partial?.messages ?? [],
    createdAt: now,
    updatedAt: now,
  };
  upsertSession(session);
  return session;
}

export function getSettings(): UserSettings {
  if (!canUseStorage()) {
    return { defaultCluster: "vm-131", defaultNamespace: "kube-system", language: "zh-CN" };
  }
  try {
    const raw = localStorage.getItem(SETTINGS_KEY);
    if (!raw) {
      return { defaultCluster: "vm-131", defaultNamespace: "kube-system", language: "zh-CN" };
    }
    return { ...JSON.parse(raw) } as UserSettings;
  } catch {
    return { defaultCluster: "vm-131", defaultNamespace: "kube-system", language: "zh-CN" };
  }
}

export function saveSettings(settings: UserSettings): void {
  if (!canUseStorage()) return;
  localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
}

export type SessionGroup = { label: string; sessions: ChatSession[] };

export function groupSessionsByDay(sessions: ChatSession[]): SessionGroup[] {
  const startOfToday = new Date();
  startOfToday.setHours(0, 0, 0, 0);
  const startOfYesterday = new Date(startOfToday);
  startOfYesterday.setDate(startOfYesterday.getDate() - 1);

  const groups: SessionGroup[] = [
    { label: "今天", sessions: [] },
    { label: "昨天", sessions: [] },
    { label: "更早", sessions: [] },
  ];

  for (const s of sessions) {
    const t = new Date(s.updatedAt).getTime();
    if (t >= startOfToday.getTime()) groups[0].sessions.push(s);
    else if (t >= startOfYesterday.getTime()) groups[1].sessions.push(s);
    else groups[2].sessions.push(s);
  }
  return groups.filter((g) => g.sessions.length > 0);
}
