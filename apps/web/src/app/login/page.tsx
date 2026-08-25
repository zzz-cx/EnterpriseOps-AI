"use client";

import PlaceholderPage from "@/components/common/PlaceholderPage";
import AppShell from "@/components/layout/AppShell";

export default function LoginPage() {
  return (
    <AppShell>
      <PlaceholderPage
        title="登录"
        route="/login"
        phase="P4（P1 可暂跳过）"
        purpose="完成身份认证后进入系统。P1 开发态可绕过；P4 接 OIDC/SSO。"
        notDoing="不在登录页配置集群或 Prompt。"
      />
    </AppShell>
  );
}
