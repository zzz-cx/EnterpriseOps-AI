"use client";

import AppHeader from "@/components/layout/AppHeader";

export default function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="eo-app">
      <AppHeader />
      {children}
    </div>
  );
}
