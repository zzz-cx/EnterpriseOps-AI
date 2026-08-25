"use client";

import Link from "next/link";
import { Button, Space, Typography } from "antd";
import AppShell from "@/components/layout/AppShell";

export default function HomePage() {
  return (
    <AppShell>
      <div style={{ padding: "72px 24px", maxWidth: 720, margin: "0 auto" }}>
        <Typography.Title style={{ color: "#e7ecf1", marginBottom: 8 }}>
          EnterpriseOps AI
        </Typography.Title>
        <Typography.Paragraph style={{ color: "rgba(231,236,241,0.75)", fontSize: 16 }}>
          面向云原生运维的自然语言 Agent：证据可追溯，变更可审批。
        </Typography.Paragraph>
        <Space size="middle" style={{ marginTop: 24 }}>
          <Link href="/chat">
            <Button type="primary" size="large">
              进入对话中心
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
