import { isDecisionCertificate, isAssuranceResult } from "./guards.mjs";

export async function request<T>(
  path: string,
  body?: object,
  key?: string,
  signal?: AbortSignal,
): Promise<T> {
  const headers = new Headers();
  if (key) headers.set("Idempotency-Key", key);
  if (body && !(body instanceof FormData)) headers.set("Content-Type", "application/json");
  const response = await fetch("/api/v1/" + path, {
    cache: "no-store",
    method: body ? "POST" : "GET",
    headers,
    signal,
    body: body instanceof FormData ? body : JSON.stringify(body),
  });
  if (response.status === 401) throw new Error("Sign in again.");
  const data = await response.json();
  if (!response.ok)
    throw new Error(
      typeof data.detail === "string" ? data.detail : "Check the filing and your permissions.",
    );
  if (path === "documents/analyze" || path === "analyses" || path.startsWith("analyses/")) {
    const a = data?.assessment,
      b = data?.certificate;
    if (
      !isDecisionCertificate(b) ||
      !isAssuranceResult(a?.assurance) ||
      !/^snapshot_[0-9a-f]{32}$/.test(data.id) ||
      b.entity_id !== data.entity_id ||
      b.final_decision !== a.final_decision ||
      a.final_decision !== a.assurance.final_decision ||
      a.assurance.certificate_hash !== b.assurance.certificate_hash ||
      !data.management ||
      !a.filing ||
      !a.metrics
    )
      throw new Error(
        "The service returned an inconsistent decision record. Contact your administrator.",
      );
  }
  return data;
}
