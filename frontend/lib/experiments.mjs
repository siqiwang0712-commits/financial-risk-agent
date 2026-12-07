import { paired } from "./paired.mjs";
export const presets = {
  interval: [20, 0, 4, 10, 50, 1, 2, 1.8],
  independent: [20, 4, 4, 10, 50, 1, 2, 1.8],
  shared: [20, 8, 8, 10, 50, 1, 2, 2],
  duplicate: [20, 20, 20, 10, 50, 1, 2, 3],
  separation: [20, 0, 4, 10, 70, 1, 2, 3],
};
export function decode(input) {
  if (!input) return presets.interval;
  const v = input.split(",").map(Number);
  if (v.length !== 8 || input.split(",").some((x) => !x.trim()) || !v.every(Number.isFinite))
    return presets.interval;
  const [p, l, u, e, q, a, b, budget] = v;
  if (!(
    v.slice(0, 7).every(Number.isInteger) &&
    p >= 0 &&
    p < 50 &&
    0 <= l &&
    l <= u &&
    u <= p &&
    e >= 0 &&
    e <= 50 &&
    q >= 0 &&
    q <= 100 &&
    a >= 1 &&
    a <= 6 &&
    b >= 1 &&
    b <= 6 &&
    budget >= 0 &&
    budget <= 12 &&
    Math.abs(budget * 100 - Math.round(budget * 100)) < 1e-9
  ))
    return presets.interval;
  return v;
}
export function experiment(v) {
  const [p, l, u, e, q, a, b, budget] = v;
  const known = paired(p, u, u, e, q, a, b, budget),
    robust = paired(p, l, u, e, q, a, b, budget);
  const extra = known.cost === null || robust.cost === null ? null : robust.cost - known.cost;
  return {
    known,
    robust,
    extra,
    premium: extra === null || !known.cost ? null : extra / known.cost,
  };
}
