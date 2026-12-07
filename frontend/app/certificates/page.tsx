import { readFile } from "node:fs/promises";
import Link from "next/link";
import coreData from "../../lib/core.json";
const { cases } = coreData;
import { pageInfo, source } from "../../lib/project";
import { PageIntro } from "../../components/PageIntro";
import { RecordActions } from "../../components/RecordActions";
export const metadata = pageInfo(
  "/certificates",
  "Inspect the recorded policy, evidence paths, reasons and replay inputs for three historical decisions.",
);
export default async function Page({ searchParams }: { searchParams: Promise<{ case?: string }> }) {
  const key = (await searchParams).case;
  const item = cases.find((c) => c.id === key) ?? cases[0];
  // Only identifiers in the bundled manifest can select a file.
  const raw = await readFile(process.cwd() + "/lib/records/" + item.id + ".json", "utf8");
  const record = JSON.parse(raw),
    c = record.certificate;
  if (
    c.certificate_hash !== item.certificate ||
    c.final_decision !== item.full ||
    record.source.accession !== item.accession
  )
    throw Error("Case manifest mismatch");
  const a = c.assurance;
  return (
    <div className="wrap content">
      <PageIntro label="Certificate explorer · Saved runs" title="Decision records">
        The three cached cases ended in abstention. Inspect the evidence available to the policy and
        the checks it could not complete.
      </PageIntro>
      <nav className="selector" aria-label="Saved cases">
        {cases.map((r) => (
          <Link
            key={r.id}
            href={"/certificates?case=" + r.id}
            aria-current={item.id === r.id ? "page" : undefined}
          >
            {r.id.toUpperCase().replace("-", " · ")}
          </Link>
        ))}
      </nav>
      {key && key !== item.id && <p role="alert">Unknown case. Showing the first saved record.</p>}
      <div className="audit">
        <div>
          <h2>
            {c.entity_id} · {c.final_decision}
          </h2>
          <dl className="ledger">
            {[
              ["Proposal", c.proposed_decision],
              ["Evidence support", a.evidence_assurance.state],
              ["Assurance", a.assurance_status],
              ["Calibration", c.calibration_status],
              ["Policy", c.policy_version],
              ["Certificate", c.certificate_version],
            ].map(([name, value]) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
          <h3>Reason codes</h3>
          <ul>
            {item.reasons.map((r) => (
              <li key={r}>
                <code>{r}</code>
              </li>
            ))}
          </ul>
          <Link href={"/filings?accession=" + item.accession}>Inspect the source filing →</Link>
        </div>
        <div className="paper">
          <h2>Identity and provenance</h2>
          <p>
            <a href={item.url}>{item.accession}</a> · CIK {record.source.cik}
          </p>
          <p>
            The record contains {c.evidence_paths.length} evidence{" "}
            {c.evidence_paths.length === 1 ? "path" : "paths"}. The run used cached facts without
            supporting passages. The certificate lists no separate language model.
          </p>
          <details open>
            <summary>Certificate digest</summary>
            <code>{c.certificate_hash}</code>
          </details>
          <details>
            <summary>Policy, scoring and input digests</summary>
            <dl className="ledger">
              {Object.entries({
                policy: c.policy_hash,
                scoring: c.component_versions.scoring,
                rules: c.component_versions.rules,
                input: c.input_hash,
                output: c.output_hash,
                source: record.source.source_hash,
              }).map(([key, v]) => (
                <div key={key}>
                  <dt>{key}</dt>
                  <dd>
                    <code>{String(v)}</code>
                  </dd>
                </div>
              ))}
            </dl>
          </details>
          <p className="note">
            A digest binds content. It cannot authenticate the filing issuer or qualify the policy
            for a different population.
          </p>
        </div>
      </div>
      <section>
        <h2>Replay the saved assessment</h2>
        <p>
          After <Link href="/developers">installing the research package</Link>, run the verifier
          from the repository root. It checks all three records. Opening this page does not run the
          verifier.
        </p>
        <pre>python -m research.v050.check</pre>
        <RecordActions key={item.id} raw={raw} name={item.id} />
        <details>
          <summary>Full case JSON, including the certificate</summary>
          <pre className="raw" tabIndex={0}>
            {raw}
          </pre>
        </details>
        <a href={source + "research/v050/cases/" + item.id + ".json"}>View the original file</a>
      </section>
    </div>
  );
}
