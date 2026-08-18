"use client";

import { Card, Layout, Typography } from "antd";

const { Content } = Layout;

export default function AdminPage() {
  return (
    <Layout style={{ minHeight: "100vh", background: "transparent" }}>
      <Content style={{ padding: 24, maxWidth: 960, margin: "0 auto", width: "100%" }}>
        <Typography.Title level={3} style={{ color: "#e7ecf1" }}>
          管理台
        </Typography.Title>
        <Card>
          Prompt / Tool / 审批 / 审计 管理入口将在后续 Phase 接入。当前仅为路由占位。
        </Card>
      </Content>
    </Layout>
  );
}
