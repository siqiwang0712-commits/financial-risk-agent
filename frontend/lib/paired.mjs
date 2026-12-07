// Percent inputs, unrounded internally. Only valid in the fair-bit model.
export function paired(p, l, u, e, q, low, high, budget) {
  if (![p,l,u,e,q,low,high,budget].every(Number.isFinite) ||
      !(0<=l && l<=u && u<=p && p<50 && e>=0 && e<=100 && q>=0 && q<=100 && low>0 && high>0 && budget>=0))
    throw new RangeError("Invalid paired inputs");
  const a=100-2*p+2*l, b=100-2*p+2*u;
  const tight=e<p;
  const impossible=tight && 100*u>e*b;
  const z=tight && !impossible ? 100*(p-e)/((p-e)*a+e*b-100*u) : 0;
  const x=Math.max(0,1-a*z/100);
  const price=Math.min(low,high)*(x+z)+Math.max(low,high)*z;
  const ceiling=impossible?0:1/(x+z);
  const feasible=q/100<=ceiling+1e-12;
  return {ceiling, price, max:Math.min(ceiling,budget/price),
    cost:feasible ? price*q/100:null, x:feasible?x*q/100:0,z:feasible?z*q/100:0};
}
