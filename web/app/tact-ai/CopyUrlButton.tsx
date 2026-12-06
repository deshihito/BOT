"use client";

import { useState } from "react";

export default function CopyUrlButton({ url }: { url: string }) {
  const [copied, setCopied] = useState(false);

  async function onCopy() {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }

  return (
    <button
      type="button"
      onClick={onCopy}
      style={{
        padding: "8px 14px",
        borderRadius: 6,
        border: "1px solid currentColor",
        background: "transparent",
        cursor: "pointer",
        fontWeight: 600,
      }}
    >
      {copied ? "コピーしました" : "拡張機能URLをコピー"}
    </button>
  );
}
