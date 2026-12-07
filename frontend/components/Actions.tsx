"use client";
import { useState } from "react";
export function Copy({ text, label = "Copy JSON" }: { text?: string; label?: string }) {
  const [status, set] = useState("");
  return (
    <span className="copy">
      <button
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(text ?? location.href);
            set("Copied");
          } catch {
            set("Clipboard unavailable. Select the text to copy it.");
          }
          setTimeout(() => set(""), 3500);
        }}
      >
        {label}
      </button>
      <small role="status">{status}</small>
    </span>
  );
}
export function download(content: string, name: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
