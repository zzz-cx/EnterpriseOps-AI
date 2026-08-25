"use client";

import { use } from "react";
import ChatShell from "@/components/chat/ChatShell";

export default function ChatSessionPage({
  params,
}: {
  params: Promise<{ sessionId: string }>;
}) {
  const { sessionId } = use(params);
  return <ChatShell sessionId={sessionId} />;
}
