"use client";

import Link from "next/link";
import { Button, Layout, Typography } from "antd";

const { Header, Content } = Layout;

export default function HomePage() {
  return (
    <Layout style={{ minHeight: "100vh", background: "transparent" }}>
      <Header
        style={{
          background: "rgba(15,20,25,0.85)",
          borderBottom: "1px solid rgba(255,255,255,0.08)",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
        }}
      >
        <Typography.Title level={4} style={{ color: "#e7ecf1", margin: 0 }}>
          EnterpriseOps AI
        </Typography.Title>
        <div style={{ display: "flex", gap: 12 }}>
          <Link href="/chat">
            <Button type="primary">对话中心</Button>
          </Link>
          <Link href="/admin">
            <Button>管理台</Button>
          </Link>
        </div>
      </Header>
      <Content style={{ padding: "64px 24px", maxWidth: 880, margin: "0 auto" }}>
        <Typography.Title style={{ color: "#e7ecf1" }}>智能运维 Agent</Typography.Title>
        <Typography.Paragraph style={{ color: "rgba(231,236,241,0.75)", fontSize: 16 }}>
          自然语言驱动诊断、证据可追溯、变更可审批。当前为 monorepo 骨架阶段，业务能力按 Phase
          逐步接入。
        </Typography.Paragraph>
      </Content>
    </Layout>
  );
}
