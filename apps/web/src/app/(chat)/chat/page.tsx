"use client";

import { useState } from "react";
import { Button, Card, Input, Layout, Space, Typography } from "antd";
import { postChatMessage } from "@/lib/api";

const { Content } = Layout;

export default function ChatPage() {
  const [input, setInput] = useState("为什么 payment Pod CrashLoopBackOff？");
  const [output, setOutput] = useState<string>("");
  const [loading, setLoading] = useState(false);

  async function onSend() {
    setLoading(true);
    try {
      const data = await postChatMessage("sess_placeholder", input);
      setOutput(JSON.stringify(data, null, 2));
    } catch (err) {
      setOutput(String(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <Layout style={{ minHeight: "100vh", background: "transparent" }}>
      <Content style={{ padding: 24, maxWidth: 960, margin: "0 auto", width: "100%" }}>
        <Typography.Title level={3} style={{ color: "#e7ecf1" }}>
          对话中心
        </Typography.Title>
        <Card>
          <Space direction="vertical" style={{ width: "100%" }} size="middle">
            <Input.TextArea rows={4} value={input} onChange={(e) => setInput(e.target.value)} />
            <Button type="primary" loading={loading} onClick={onSend}>
              发送（骨架回声）
            </Button>
            <pre style={{ whiteSpace: "pre-wrap", margin: 0 }}>{output || "等待请求…"}</pre>
          </Space>
        </Card>
      </Content>
    </Layout>
  );
}
