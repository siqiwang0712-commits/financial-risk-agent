export function readAnnual<T>(
  stream: ReadableStream<Uint8Array> | null,
  onStage: (stage: string) => void,
): Promise<{ error: string } | { report: T; files: Record<string, string> }>;
export function bytes(s: string): Uint8Array<ArrayBuffer>;

export function ruleEvidence(items: string[]): string;
export type FilingFact = {
  item: string;
  concept: string;
  amount: number;
  unit: string;
  end: string;
  context: string | null;
  url: string;
};
type Values = Record<string, number | null>;
export type Question = {
  id: string;
  zh: string;
  next: [string, string];
  related: string[];
  keys: string[];
};
export type Directory = {
  companies: [string, string, string][];
  aliases: Record<string, string>;
};
export type Screen = {
  rule: string;
  metric: string;
  operator: "<" | ">";
  threshold: number;
  status: "alert" | "clear" | "open";
  basis: "exact" | "lower" | "upper" | "unresolved";
  value: number | null;
  missing: string[];
  bound_inputs?: string[];
  if_above?: string;
  crossing_usd?: number;
};
export function screenNumber(check: Screen, value: number | null): string;
export function liquidityStress(
  assets: number | null,
  liabilities: number | null,
  haircut: number,
): { ratio: number; balance: number; boundary: number | null } | null;
export type AnnualReport = {
  brief: {
    checks?: Screen[];
    priorities: Question[];
    others: Question[];
    notes: [string, string][];
    changes: [string, string][];
  };
  id: string;
  filing: {
    url: string;
    period: string;
    previous: { period: string } | null;
    form: string;
    accession: string;
    cik: string;
    available_periods?: string[];
    ticker?: string;
    snapshot?: string;
    text_unavailable?: boolean;
    model: string;
    narrative: string;
    requests: number;
    reported_tokens: number | null;
    facts: FilingFact[];
    conflicting_facts: string[];
    reconciled?: {
      item: string;
      period: string;
      amount: number;
      observations: [number, string, string][];
    }[];
    amendments: { url: string; filed: string }[];
    changed_comparatives: string[];
    derivations: string[];
  };
  inputs: {
    entity_type?: string;
    current: Values;
    previous: Values | null;
  };
  assessment: {
    company: string;
    proposed_decision: string;
    final_decision: string;
    context_status?: Record<"outlook" | "regulatory", string>;
    review_plan?: {
      route: "CONFLICT" | "RISK" | "EVIDENCE" | "POLICY" | "COMPLETE";
      conflicts: string[];
      high_priority: string[];
      reference?: string;
      tasks: { field: string; checks: string[] }[];
      acquisition: {
        field: string;
        status: string;
        concept: string;
        method?: string;
        label?: string;
        policy?: {
          version: string;
          estimates: Record<string, {n: number; verified: number; improved: number; cost_ms: number}>;
        };
      }[];
    };
    final_sensitivity?: {
      pairs?: {
        completed: number;
        not_evaluated: number;
        changes: number | null;
        joint_only: number | null;
        trials: {
          evidence_ids: string[];
          joint_only: boolean | null;
          final_decision?: string;
          final_decision_impact: boolean | null;
        }[];
      };
      baseline: string;
      completed: number;
      changes: number | null;
      not_evaluated: number;
      trials: {
        evidence_id: string;
        inputs: string[];
        periods: string[];
        admitted?: boolean;
        proposed_decision?: string;
        final_decision?: string;
        final_decision_impact: boolean | null;
        blockers?: string[];
      }[];
    };
    annual_screen?: {
      admitted: boolean;
      outlook?: {
        percentile: number;
        reference_n: number;
        observed: number;
        total: number;
        features: Values;
        contributions: Record<string, number>;
      } | null;
      regulatory?: {
        rssd: number;
        period: string;
        source: string;
        metrics: Record<
          string,
          {
            value: number;
            prior: number | null;
            n: number;
            median: number;
            rank: number;
          }
        >;
      } | null;
      peers: {
        sector?: string;
        as_of?: string;
        reason?: string;
        metrics: Record<
          string,
          {
            n: number;
            median: number;
            rank: number | null;
            bounds: [number, number] | null;
          }
        >;
      };
    };
    assurance: {
      assurance_status: string;
      reason_codes: string[];
      evidence_fragility?: {
        state: string;
        ablations: unknown[];
        decision_flip_count: number;
        largest_single_evidence_impact: number | null;
      };
    };
    triggered_rules: {
      rule_id: string;
      severity: string;
      source_refs: {
        source_text: string;
        document: string;
        page: number;
        period: string | null;
        verification_status: string;
      }[];
      score_delta: number;
      category: string;
      rationale: string;
      evidence: string[];
    }[];
    models: {
      name: string;
      output: number | null;
      formula: string;
      inputs: Values;
      interpretation: string;
      applicability: string;
    }[];
    metrics: Record<
      string,
      {
        value: number | null;
        formula: string;
        missing_reason: string | null;
        inputs: Values;
      }
    >;
  };
  certificate: {
    created_at: string;
    policy_version: string;
    certificate_hash: string;
    agent_trace: unknown;
  };
  management: { coverage: number; total: number; findings: string[] };
  overview: string[][];
  disclosures: {
    claim: string;
    evidence: { page: number; source_text: string };
  }[];
  excerpts: { topic: string; page: number; text: string }[];
};
export function comparisonSources(
  report: AnnualReport,
  key: string,
  compare: boolean,
): FilingFact[];

export function matches(
  index: Directory,
  query: string,
): Directory["companies"];
export function reportName(
  report: AnnualReport,
  kind: string,
  sample?: string,
): string;
export function basisKey(key: string): string;

export function ratioExample(
  metric: AnnualReport["assessment"]["metrics"][string],
): { numbers: string; millions: boolean; value: string } | null;
export function rowKey(k: string): string;
