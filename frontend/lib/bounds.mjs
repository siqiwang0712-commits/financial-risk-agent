// Invert P_p(Bin(m,p) <= x) on a bounded domain using log-sum-exp.
export function bound(m, x, alpha) {
  if (
    !Number.isInteger(m) ||
    !Number.isInteger(x) ||
    m < 0 ||
    m > 10000 ||
    x < 0 ||
    x > m ||
    !(alpha > 0 && alpha < 1)
  )
    throw new RangeError("Invalid binomial inputs");
  if (!m) return null;
  if (x === m) return 1;
  if (!x) return -Math.expm1(Math.log(alpha) / m);
  let l = 0,
    h = 1;
  for (let k = 0; k < 55; k++) {
    const p = (l + h) / 2;
    if (p === l || p === h) break;
    let t = m * Math.log1p(-p),
      s = t;
    for (let j = 1; j <= x; j++) {
      t += Math.log((m - j + 1) / j) + Math.log(p) - Math.log1p(-p);
      s = Math.max(s, t) + Math.log1p(Math.exp(-Math.abs(s - t)));
    }
    if (s > Math.log(alpha)) l = p;
    else h = p;
  }
  return h;
}
