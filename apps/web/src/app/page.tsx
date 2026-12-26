"use client";

import Link from "next/link";
import { Button, Space, Typography } from "antd";
import AppShell from "@/components/layout/AppShell";

export default function HomePage() {
  return (
    <AppShell>
      <div style={{ padding: "72px 24px", maxWidth: 720, margin: "0 auto" }}>
        <Typography.Title style={{ color: "var(--eo-fg)", marginBottom: 8 }}>
          EnterpriseOps AI
        </Typography.Title>
        <Typography.Paragraph style={{ color: "var(--eo-fg-muted)", fontSize: 16 }}>
          Claude Code 风格工作台：左侧会话与运维工具，中间 Agent 对话，右侧 Trace / Context。
        </Typography.Paragraph>
        <Space size="middle" style={{ marginTop: 24 }}>
          <Link href="/chat">
            <Button type="primary" size="large">
              进入工作台
            </Button>
          </Link>
          <Link href="/approvals">
            <Button size="large">审批待办</Button>
          </Link>
          <Link href="/admin">
            <Button size="large">管理台</Button>
          </Link>
        </Space>
      </div>
    </AppShell>
  );
}
