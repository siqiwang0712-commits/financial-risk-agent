"use client";
import { Copy, download } from "./Actions";
export function RecordActions({ raw, name }: { raw: string; name: string }) {
  return (
    <div className="actions">
      <button onClick={() => download(raw, name + ".json", "application/json")}>
        Download case
      </button>
      <Copy text={raw} />
    </div>
  );
}
