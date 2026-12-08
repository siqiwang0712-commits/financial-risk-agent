# Security Policy

## Reporting a vulnerability

Please report suspected vulnerabilities privately through GitHub's security-advisory
interface for this repository. Do not include credentials, private filings, or other
sensitive data in a public issue. Include the affected version, reproduction steps, and
impact when possible.

## Scope

FinRisk is a research prototype, not a production-validated or regulatory-certified
system. Security controls and tests cover documented tenant, credential, file-input,
and API trust boundaries, but they do not constitute an external security audit or a
compliance claim. Deployers remain responsible for infrastructure hardening, secrets,
network controls, monitoring, backups, and independent review.

## v0.6 personal accounts

Use HTTPS and a dedicated PostgreSQL role. Django authenticates passwords and sessions. The service scopes jobs and watchlists to the session owner. Keep the recovery code private. Rotate compromised credentials and review access logs without recording request bodies. Test cross-account reads, deletion and cancellation after any storage or authentication change.

## v0.5 security boundaries

Public analysis uses same-origin HTTPS, request-scoped credentials and fixed provider endpoints. Keep keys out of issue reports and revoke exposed credentials. See the [online guide](docs/ONLINE.md) for retention and cancellation limits.

Credential-bearing LLM requests reject redirects, including same-origin redirects;
configure the final HTTPS endpoint (loopback HTTP remains available for local providers).
Filing text and document names are untrusted data in the user role. Prompt delimiting
and schema validation reduce exposure; they do not eliminate prompt injection or prove
the truth of model explanations. Deterministic provenance and Assurance remain required.

Every final decision requires valid Assurance semantics. A historical v0.3 bundle may
pass its historical integrity check, but cannot satisfy the v0.4 certificate verifier.
Certificate hashes detect changes; they are content hashes, **not signatures or proof
of issuer authenticity**. Policy-bound publication and authenticated, tenant-scoped
storage are required. Verification without a supplied trusted policy checks integrity,
not whether that policy is approved for a new deployment. Persisted certificate evidence
identities and coverage must match the actual recorded paths. Empty material source
paths cannot count as verified (EV-01), exact duplicate material paths cannot inflate
coverage or dependencies (EV-02), and verified-path counts require source IDs (EV-03).
Strict Assurance semantic checks reject contradictory states even after rehashing.

Direct non-PDF API request bodies have a measured 50 MiB default ceiling
(`FINRISK_MAX_REQUEST_BYTES`), a 30-second body-read budget, and two concurrent body
admission slots per API process. PDF admission retains its separate file/framing limits
and authentication before multipart parsing. Deployers still need connection limits,
aggregate resource quotas, and a trusted reverse proxy; these bounds are not protection
against every denial-of-service strategy.

Document workers publish complete results atomically in private temporary directories,
with a 128 MiB result limit and TERM/KILL reclamation on timeout or cancellation.
Their Python-object IPC is trusted local execution, not an upload deserializer or a
security sandbox. Native-parser compromise, hostile same-user processes, and compromised
hosts require separate OS/container isolation. Time budgets must be positive and finite.

Optional build trust configuration uses the `finrisk_ca_bundle` BuildKit secret mount.
It adds the organization's trusted CA bundle for dependency installation without disabling
TLS checks or retaining that bundle in the runtime image. Do not pass application
credentials as build arguments. Historical v0.4.1 identities and empirical artifacts
remain unchanged. Archived v0.4.2 identities provide no current
publication or E5 freeze evidence. See [security audit](docs/SECURITY_HARDENING_v0.4.2.md).
