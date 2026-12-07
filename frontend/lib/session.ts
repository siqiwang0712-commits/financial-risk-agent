import { createHash, createHmac, timingSafeEqual, randomBytes } from "node:crypto";
import type { NextRequest } from "next/server";

export const cookieName = "fr_session";
export const lifetime = 30 * 60;
export function privateOrigin() {
  const origin = process.env.FINRISK_WORKSPACE_ORIGIN;
  if (process.env.VERCEL || !origin || !process.env.FINRISK_MEMBERS) return;
  try {
    const url = new URL(origin);
    if (url.origin === origin && (url.protocol === "https:" || origin === "http://127.0.0.1:3000"))
      return url;
  } catch {
    return;
  }
}
export function sameOrigin(request: NextRequest) {
  const target = privateOrigin();
  const site = request.headers.get("sec-fetch-site");
  return (
    !!target &&
    target.host === request.headers.get("host") &&
    (!site || site === "same-origin" || site === "none") &&
    (request.method === "GET" || request.headers.get("origin") === target.origin)
  );
}
function credential(id: string) {
  if (!/^[a-f0-9]{64}$/.test(id)) return;
  try {
    const key = JSON.parse(process.env.FINRISK_MEMBERS || "{}")[id];
    if (typeof key === "string" && /^frk_[0-9a-f]{32}_[\w-]{43}$/.test(key)) return key;
  } catch {
    return;
  }
}
function sign(payload: string, key: string) {
  return createHmac("sha256", key)
    .update("finrisk-web-v1/" + payload)
    .digest("hex");
}
export function login(code: string) {
  if (!/^[\w-]{43}$/.test(code)) return;
  const id = createHash("sha256").update(code).digest("hex");
  const key = credential(id);
  if (!key) return;
  const data = [id, Date.now() + 1000 * lifetime, randomBytes(16).toString("hex")].join(".");
  return data + "." + sign(data, key);
}
export function session(request: NextRequest, path: string) {
  if (
    !sameOrigin(request) ||
    !/^(workspace|documents\/analyze|analyses(\/snapshot_[a-f0-9]{32}(\/(pdf|json|csv|certificate))?)?|enterprise\/risk-cases(\/case_[a-f0-9]{32}\/(comments|actions|transition|resolution-evidence|reopen))?)$/.test(
      path,
    )
  )
    return;
  const parts = request.cookies.get(cookieName)?.value.split(".");
  if (
    !parts ||
    parts.length !== 4 ||
    !/^\d{13}$/.test(parts[1]) ||
    Date.now() >= Number(parts[1]) ||
    !/^[a-f0-9]{64}$/.test(parts[3])
  )
    return;
  const key = credential(parts[0]);
  if (
    key &&
    timingSafeEqual(Buffer.from(parts[3]), Buffer.from(sign(parts.slice(0, 3).join("."), key)))
  )
    return key;
}
