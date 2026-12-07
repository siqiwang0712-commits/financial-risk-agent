import test from "node:test";
import assert from "node:assert/strict";
import { createHash, randomBytes } from "node:crypto";
import { readFileSync } from "node:fs";
import ts from "typescript";

const { outputText } = ts.transpileModule(
  readFileSync(new URL("../lib/session.ts", import.meta.url), "utf8"),
  { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } },
);
const { login, session, privateOrigin } = await import(
  "data:text/javascript;base64," + Buffer.from(outputText).toString("base64")
);
test("scoped sessions reject tampering, stale membership, origin changes and Vercel", () => {
  const code = randomBytes(32).toString("base64url"),
    key = "frk_" + randomBytes(16).toString("hex") + "_" + randomBytes(32).toString("base64url");
  const origin = "https://finance.example.org";
  delete process.env.VERCEL;
  process.env.FINRISK_WORKSPACE_ORIGIN = origin;
  process.env.FINRISK_MEMBERS = JSON.stringify({
    [createHash("sha256").update(code).digest("hex")]: key,
  });
  assert.equal(login("invalid"), undefined);
  const token = login(code);
  assert.ok(token && !token.includes(code) && !token.includes(key));
  const req = {
    method: "POST",
    headers: new Headers({ origin, host: "finance.example.org" }),
    cookies: { get: () => ({ value: token }) },
  };
  assert.equal(session(req, "analyses"), key);
  assert.equal(session(req, "enterprise/organizations"), undefined);
  assert.equal(session(req, "analyses/../workspace"), undefined);
  assert.equal(
    session({ ...req, cookies: { get: () => ({ value: token + ".bad" }) } }, "workspace"),
    undefined,
  );
  req.headers.set("origin", "https://evil.example.org");
  assert.equal(session(req, "analyses"), undefined);
  req.headers.set("origin", origin);
  process.env.VERCEL = "1";
  assert.equal(privateOrigin(), undefined);
  delete process.env.VERCEL;
  process.env.FINRISK_MEMBERS = "{}";
  assert.equal(session(req, "workspace"), undefined);
});
