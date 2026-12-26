"use client";

import { StyleProvider, createCache, extractStyle } from "@ant-design/cssinjs";
import { useServerInsertedHTML } from "next/navigation";
import { App, ConfigProvider, theme, unstableSetRender } from "antd";
import zhCN from "antd/locale/zh_CN";
import React from "react";
import { createRoot, type Root } from "react-dom/client";

type RenderContainer = (Element | DocumentFragment) & { _reactRoot?: Root };

// Official Ant Design v5 + React 19 render adapter (silences [antd: compatible] & fixes portals)
if (typeof window !== "undefined") {
  unstableSetRender((node, container) => {
    const el = container as RenderContainer;
    el._reactRoot ||= createRoot(container);
    const root = el._reactRoot;
    root.render(node);
    return async () => {
      await new Promise((resolve) => setTimeout(resolve, 0));
      root.unmount();
    };
  });
}

export default function AntdRegistry({ children }: { children: React.ReactNode }) {
  const [cache] = React.useState(() => createCache());

  useServerInsertedHTML(() => (
    <style id="antd" dangerouslySetInnerHTML={{ __html: extractStyle(cache, true) }} />
  ));

  return (
    <StyleProvider cache={cache}>
      <ConfigProvider
        locale={zhCN}
        theme={{
          algorithm: theme.darkAlgorithm,
          token: {
            colorPrimary: "#e8a54b",
            colorBgBase: "#141210",
            colorBgContainer: "#1c1916",
            colorBgElevated: "#211e1a",
            colorBgMask: "rgba(0, 0, 0, 0.68)",
            colorBorder: "rgba(255,248,240,0.12)",
            colorText: "#f3eee7",
            borderRadius: 10,
            fontFamily:
              '"IBM Plex Sans", "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif',
          },
        }}
      >
        <App>{children}</App>
      </ConfigProvider>
    </StyleProvider>
  );
}
