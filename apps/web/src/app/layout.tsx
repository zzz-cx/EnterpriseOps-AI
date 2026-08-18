import type { Metadata } from "next";
import AntdRegistry from "@/lib/antd-registry";
import "@/styles/globals.css";

export const metadata: Metadata = {
  title: "EnterpriseOps AI",
  description: "企业级智能运维 Agent 平台",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body>
        <AntdRegistry>{children}</AntdRegistry>
      </body>
    </html>
  );
}
