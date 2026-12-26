"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Space, Tooltip, Typography } from "antd";
import { IconChat, IconGrid, IconSettings, IconShieldCheck } from "@/components/common/Icons";

const NAV = [
  { href: "/chat", label: "对话", Icon: IconChat },
  { href: "/approvals", label: "审批", Icon: IconShieldCheck },
  { href: "/admin", label: "管理", Icon: IconGrid },
  { href: "/settings", label: "设置", Icon: IconSettings },
] as const;

export default function AppHeader() {
  const pathname = usePathname();

  return (
    <header className="eo-header">
      <Space size={12}>
        <Link href="/chat" className="eo-brand">
          <span className="eo-brand-mark" />
          <span className="eo-nav-label">EnterpriseOps AI</span>
        </Link>
        <span className="eo-pill eo-nav-label">dev</span>
      </Space>
      <Space size={4}>
        {NAV.map(({ href, label, Icon }) => {
          const active = pathname === href || pathname.startsWith(`${href}/`);
          return (
            <Tooltip key={href} title={label} placement="bottom">
              <Link
                href={href}
                className="eo-nav-link"
                data-active={active ? "true" : "false"}
                aria-label={label}
              >
                <Icon size={15} />
                <span className="eo-nav-label">{label}</span>
              </Link>
            </Tooltip>
          );
        })}
        <Typography.Text
          className="eo-nav-label"
          style={{ color: "var(--eo-fg-dim)", fontSize: 12, marginLeft: 8 }}
        >
          demo@local
        </Typography.Text>
      </Space>
    </header>
  );
}
