export type Job = {
  id: number;
  company: string;
  created: string;
  stage: string;
  rating: string;
  score: number | null;
};
export type Account = {
  username: string;
  jobs: Job[];
  watchlist: string[];
  recovery?: string;
  files?: Record<string, string>;
};
export async function account(
  op: string,
  data: Record<string, unknown> = {},
): Promise<Account> {
  const res = await fetch("/api/account", {
    method: "POST",
    redirect: "error",
    credentials: "same-origin",
    cache: "no-store",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ ...data, op }),
  });
  if (res.status === 401) throw new Error("Sign in to continue.");
  if (res.status === 503)
    throw new Error(
      "Account storage is unavailable. You can still read the public reports.",
    );
  const result = await res.json();
  if (!res.ok) throw new Error(result.error || "Request failed.");
  return result;
}
