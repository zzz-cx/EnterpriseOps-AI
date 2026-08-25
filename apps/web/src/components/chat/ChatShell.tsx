"use client";

import { useCallback, useState } from "react";
import SessionSidebar from "@/components/chat/SessionSidebar";
import ChatWorkspace from "@/components/chat/ChatWorkspace";
import { Typography } from "antd";

type Props = {
  sessionId?: string;
};

export default function ChatShell({ sessionId }: Props) {
  const [refreshKey, setRefreshKey] = useState(0);
  const onChanged = useCallback(() => setRefreshKey((k) => k + 1), []);

  return (
    <div style={{ display: "flex", height: "calc(100vh - 56px)" }}>
      <SessionSidebar activeId={sessionId} refreshKey={refreshKey} onChanged={onChanged} />
      {sessionId ? (
        <ChatWorkspace sessionId={sessionId} refreshKey={refreshKey} onChanged={onChanged} />
      ) : (
        <div style={{ flex: 1, display: "grid", placeItems: "center", padding: 24 }}>
          <div style={{ textAlign: "center", maxWidth: 420 }}>
            <Typography.Title level={3} style={{ color: "#e7ecf1" }}>
              对话中心
            </Typography.Title>
            <Typography.Paragraph type="secondary">
              从左侧「新建对话」开始，或选择已有会话。多个会话互不串上下文。
            </Typography.Paragraph>
          </div>
        </div>
      )}
    </div>
  );
}
