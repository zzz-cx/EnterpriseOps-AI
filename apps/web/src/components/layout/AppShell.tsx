"use client";

import { Layout } from "antd";
import AppHeader from "@/components/layout/AppHeader";

const { Content } = Layout;

export default function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <Layout style={{ minHeight: "100vh", background: "transparent" }}>
      <AppHeader />
      <Content style={{ minHeight: "calc(100vh - 56px)" }}>{children}</Content>
    </Layout>
  );
}
