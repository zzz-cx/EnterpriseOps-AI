"use client";

import { use } from "react";
import PlaceholderPage from "@/components/common/PlaceholderPage";
import AppShell from "@/components/layout/AppShell";

export default function SharePage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = use(params);
  return (
    <AppShell>
      <PlaceholderPage
        title="只读分享"
        route={`/share/${token}`}
        phase="P2"
        purpose="外链只读查看某次会话/报告（权限校验），不可继续调用写 Tool。"
      />
    </AppShell>
  );
}
