// The final NDJSON frame can span many chunks. Join it once, after the newline.
export async function readAnnual(stream, onStage) {
  if (!stream) throw new Error("Missing response body");
  const reader = stream.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let parts = [];
  let size = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) throw new Error("Incomplete review");
      size += value.byteLength;
      if (size > 4_100_000) throw new Error("Review exceeds stream limit");
      const lines = decoder.decode(value, { stream: true }).split("\n");
      const last = lines.pop();
      for (const line of lines) {
        parts.push(line);
        const frame = JSON.parse(parts.join(""));
        parts = [];
        if (typeof frame.error === "string") return { error: frame.error };
        if (typeof frame.stage === "string") {
          onStage(frame.stage);
          continue;
        }
        const { files } = frame;
        for (const name of ["csv", "json", "certificate"]) {
          if (typeof files?.[name] !== "string" || !files[name])
            throw new Error("Missing download");
        }
        const parse = (s) =>
          JSON.parse(
            new TextDecoder("utf-8", { fatal: true }).decode(bytes(s)),
          );
        const report = parse(files.json);
        const certificate = parse(files.certificate);
        if (
          !report.id ||
          report.id !== certificate.bundle_id ||
          !certificate.certificate_hash ||
          report.certificate?.certificate_hash !==
            certificate.certificate_hash ||
          (files.pdf !== undefined && !files.pdf.startsWith("JVBERi0"))
        )
          throw new Error("Mismatched report");
        return { report, files, saved: frame.saved };
      }
      if (last) parts.push(last);
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

export function bytes(s) {
  const binary = atob(s);
  const out = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; ++i) out[i] = binary.charCodeAt(i);
  return out;
}
