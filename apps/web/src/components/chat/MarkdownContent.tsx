"use client";

import React, { useState } from "react";

type Props = {
  content: string;
  streaming?: boolean;
};

type Block =
  | { type: "code"; lang: string; code: string }
  | { type: "heading"; level: number; text: string }
  | { type: "table"; headers: string[]; rows: string[][] }
  | { type: "ul"; items: string[] }
  | { type: "ol"; items: string[] }
  | { type: "quote"; lines: string[] }
  | { type: "hr" }
  | { type: "paragraph"; lines: string[] };

function isTableSeparator(line: string): boolean {
  return /^\s*\|?(\s*:?-{3,}:?\s*\|)+\s*:?-{3,}:?\s*\|?\s*$/.test(line);
}

function splitTableRow(line: string): string[] {
  let trimmed = line.trim();
  if (trimmed.startsWith("|")) trimmed = trimmed.slice(1);
  if (trimmed.endsWith("|")) trimmed = trimmed.slice(0, -1);
  return trimmed.split("|").map((c) => c.trim());
}

function parseBlocks(src: string): Block[] {
  const lines = src.replace(/\r\n/g, "\n").split("\n");
  const blocks: Block[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    // Blank line
    if (!line.trim()) {
      i++;
      continue;
    }

    // Fenced code block (gracefully handles unclosed fence while streaming)
    const fenceMatch = line.match(/^```([a-zA-Z0-9_+-]*)\s*$/);
    if (fenceMatch) {
      const lang = fenceMatch[1] || "text";
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !/^```\s*$/.test(lines[i])) {
        codeLines.push(lines[i]);
        i++;
      }
      if (i < lines.length && /^```\s*$/.test(lines[i])) {
        i++;
      }
      blocks.push({ type: "code", lang, code: codeLines.join("\n") });
      continue;
    }

    // Horizontal rule
    if (/^\s*([-*_])\1{2,}\s*$/.test(line)) {
      blocks.push({ type: "hr" });
      i++;
      continue;
    }

    // Heading
    const hMatch = line.match(/^(#{1,4})\s+(.+)$/);
    if (hMatch) {
      blocks.push({ type: "heading", level: hMatch[1].length, text: hMatch[2].trim() });
      i++;
      continue;
    }

    // Table
    if (line.includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1])) {
      const headers = splitTableRow(line);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim() && lines[i].includes("|")) {
        rows.push(splitTableRow(lines[i]));
        i++;
      }
      blocks.push({ type: "table", headers, rows });
      continue;
    }

    // Blockquote
    if (/^\s*>\s?/.test(line)) {
      const qLines: string[] = [];
      while (i < lines.length && /^\s*>\s?/.test(lines[i])) {
        qLines.push(lines[i].replace(/^\s*>\s?/, ""));
        i++;
      }
      blocks.push({ type: "quote", lines: qLines });
      continue;
    }

    // Unordered list (supports loose lists with blank lines between items)
    if (/^\s*[-*+]\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length) {
        if (/^\s*[-*+]\s+/.test(lines[i])) {
          items.push(lines[i].replace(/^\s*[-*+]\s+/, ""));
          i++;
        } else if (!lines[i].trim() && i + 1 < lines.length && /^\s*[-*+]\s+/.test(lines[i + 1])) {
          i++;
        } else {
          break;
        }
      }
      blocks.push({ type: "ul", items });
      continue;
    }

    // Ordered list (supports loose lists with blank lines between items)
    if (/^\s*\d+[.)]\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length) {
        if (/^\s*\d+[.)]\s+/.test(lines[i])) {
          items.push(lines[i].replace(/^\s*\d+[.)]\s+/, ""));
          i++;
        } else if (!lines[i].trim() && i + 1 < lines.length && /^\s*\d+[.)]\s+/.test(lines[i + 1])) {
          i++;
        } else {
          break;
        }
      }
      blocks.push({ type: "ol", items });
      continue;
    }

    // Paragraph
    const pLines: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !/^```/.test(lines[i]) &&
      !/^(#{1,4})\s+/.test(lines[i]) &&
      !/^\s*[-*+]\s+/.test(lines[i]) &&
      !/^\s*\d+[.)]\s+/.test(lines[i]) &&
      !/^\s*>\s?/.test(lines[i]) &&
      !/^\s*([-*_])\1{2,}\s*$/.test(lines[i])
    ) {
      if (lines[i].includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1])) {
        break;
      }
      pLines.push(lines[i]);
      i++;
    }
    if (pLines.length > 0) {
      blocks.push({ type: "paragraph", lines: pLines });
    }
  }

  return blocks;
}

const INLINE_RE =
  /(`[^`\n]+`|\*\*[^*\n]+\*\*|\*[^*\n]+\*|\[(\d+)\]|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\))/g;

function renderInline(text: string): React.ReactNode[] {
  const nodes: React.ReactNode[] = [];
  let last = 0;
  let key = 0;

  for (const match of text.matchAll(INLINE_RE)) {
    const idx = match.index ?? 0;
    if (idx > last) {
      nodes.push(text.slice(last, idx));
    }
    const token = match[0];
    if (token.startsWith("`")) {
      nodes.push(
        <code key={key++} className="eo-inline-code">
          {token.slice(1, -1)}
        </code>,
      );
    } else if (token.startsWith("**")) {
      nodes.push(
        <strong key={key++} className="eo-md-strong">
          {token.slice(2, -2)}
        </strong>,
      );
    } else if (token.startsWith("*")) {
      nodes.push(<em key={key++}>{token.slice(1, -1)}</em>);
    } else if (match[2]) {
      nodes.push(
        <span key={key++} className="eo-cite-badge" title={`知识库引用 [${match[2]}]`}>
          [{match[2]}]
        </span>,
      );
    } else if (match[3] && match[4]) {
      nodes.push(
        <a
          key={key++}
          href={match[4]}
          target="_blank"
          rel="noopener noreferrer"
          className="eo-md-link"
        >
          {match[3]}
        </a>,
      );
    }
    last = idx + token.length;
  }
  if (last < text.length) {
    nodes.push(text.slice(last));
  }
  return nodes;
}

function CodeBlock({ lang, code }: { lang: string; code: string }) {
  const [copied, setCopied] = useState(false);

  async function onCopy() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      // ignore clipboard restrictions
    }
  }

  return (
    <div className="eo-code-block">
      <div className="eo-code-head">
        <span className="eo-code-lang">{lang}</span>
        <button type="button" className="eo-code-copy" onClick={() => void onCopy()}>
          {copied ? "已复制" : "复制"}
        </button>
      </div>
      <pre className="eo-code-pre">
        <code>{code}</code>
      </pre>
    </div>
  );
}

export default function MarkdownContent({ content, streaming = false }: Props) {
  const blocks = parseBlocks(content);

  return (
    <div className="eo-md">
      {blocks.map((b, idx) => {
        const isLast = idx === blocks.length - 1;
        switch (b.type) {
          case "heading": {
            const Tag = (`h${Math.min(Math.max(b.level, 1), 4)}` as "h1" | "h2" | "h3" | "h4");
            return (
              <Tag key={idx} className={`eo-md-h eo-md-h${b.level}`}>
                {renderInline(b.text)}
                {streaming && isLast ? <span className="eo-stream-cursor" /> : null}
              </Tag>
            );
          }
          case "code":
            return <CodeBlock key={idx} lang={b.lang} code={b.code} />;
          case "hr":
            return <hr key={idx} className="eo-md-hr" />;
          case "quote":
            return (
              <blockquote key={idx} className="eo-md-quote">
                {b.lines.map((l, li) => (
                  <p key={li}>{renderInline(l)}</p>
                ))}
              </blockquote>
            );
          case "ul":
            return (
              <ul key={idx} className="eo-md-ul">
                {b.items.map((item, ii) => (
                  <li key={ii}>
                    {renderInline(item)}
                    {streaming && isLast && ii === b.items.length - 1 ? (
                      <span className="eo-stream-cursor" />
                    ) : null}
                  </li>
                ))}
              </ul>
            );
          case "ol":
            return (
              <ol key={idx} className="eo-md-ol">
                {b.items.map((item, ii) => (
                  <li key={ii}>
                    {renderInline(item)}
                    {streaming && isLast && ii === b.items.length - 1 ? (
                      <span className="eo-stream-cursor" />
                    ) : null}
                  </li>
                ))}
              </ol>
            );
          case "table":
            return (
              <div key={idx} className="eo-md-table-wrap">
                <table className="eo-md-table">
                  <thead>
                    <tr>
                      {b.headers.map((h, hi) => (
                        <th key={hi}>{renderInline(h)}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {b.rows.map((row, ri) => (
                      <tr key={ri}>
                        {row.map((cell, ci) => (
                          <td key={ci}>{renderInline(cell)}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            );
          case "paragraph":
            return (
              <p key={idx} className="eo-md-p">
                {b.lines.map((line, li) => (
                  <React.Fragment key={li}>
                    {li > 0 ? <br /> : null}
                    {renderInline(line)}
                  </React.Fragment>
                ))}
                {streaming && isLast ? <span className="eo-stream-cursor" /> : null}
              </p>
            );
        }
      })}
    </div>
  );
}
