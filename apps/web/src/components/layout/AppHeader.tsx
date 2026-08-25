"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Badge, Button, Layout, Space, Tag, Typography } from "antd";

const { Header } = Layout;

const NAV = [
  { href: "/chat", label: "对话" },
  { href: "/approvals", label: "审批", badge: 0 },
  { href: "/admin", label: "管理" },
  { href: "/settings", label: "设置" },
] as const;

export default function AppHeader() {
  const pathname = usePathname();

  return (
    <Header
      style={{
        background: "rgba(15,20,25,0.92)",
        borderBottom: "1px solid rgba(255,255,255,0.08)",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        padding: "0 20px",
        height: 56,
        lineHeight: "56px",
        position: "sticky",
        top: 0,
        zIndex: 20,
      }}
    >
      <Space size="middle">
        <Link href="/" style={{ textDecoration: "none" }}>
          <Typography.Text strong style={{ color: "#e7ecf1", fontSize: 16 }}>
            EnterpriseOps AI
          </Typography.Text>
        </Link>
        <Tag color="blue">dev</Tag>
      </Space>
      <Space>
        {NAV.map((item) => {
          const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
          const btn = (
            <Button type={active ? "primary" : "text"} key={item.href}>
              {item.label}
            </Button>
          );
          return (
            <Link href={item.href} key={item.href}>
              {"badge" in item ? <Badge count={item.badge} size="small">{btn}</Badge> : btn}
            </Link>
          );
        })}
        <Typography.Text type="secondary" style={{ fontSize: 12 }}>
          demo@local
        </Typography.Text>
      </Space>
    </Header>
  );
}
