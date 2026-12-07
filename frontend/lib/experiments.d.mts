import { paired } from "./paired.mjs";
type Plan = ReturnType<typeof paired>;
export const presets: Record<string, number[]>;
export function decode(input: string | null): number[];
export function experiment(v: number[]): {
  known: Plan;
  robust: Plan;
  extra: number | null;
  premium: number | null;
};
