# What does unknown dependence cost?

**PROVED within the specified model. Priority unresolved.** [Earlier proof](../v050/CORE_THEORY.md) at 0c50927, step 5, reversed the monotonicity of agreement. Step 1 uses a fair prior and equal off-diagonal masses. Step 2 requires paid support. Step 3 lower-bounds purchases, including wasted purchases. Step 4 attains both bounds. None of those four steps chooses a policy simultaneously for different laws. The review surcharge in step 5 holds at a fixed realized issue rate only.

## One policy for every overlap

A fair binary truth is XORed with two errors independent of truth, with joint masses (00,01,10,11) = (1−2p+t,p−t,p−t,t). Fix 0≤L≤t≤U≤p<1/2. Only t is unknown. Nature fixes it before observation. Each reading persists, costs a known positive fee and can support either prediction. Sort fees l≤h. Policies use private randomization, choose either order, and can reject at any time or issue either bit after any purchase. There is no informative side channel. Rejection is free. Minimize worst expected purchase cost subject to issue probability Q≥q and error mass E≤εQ under every law. At Q=0 conditional error is undefined.

Write a(t)=1−2p+2t, aL=a(L), aU=a(U). At q=0 spend zero. If ε≥p the answer is lq by random single purchase and the support requirement. This includes p=0. For q>0 and ε<p define

    k=p−ε, r=εaU−U, D=k aL+r.

If r<0 the target is impossible. Otherwise put z=qk/D, x=qr/D. The target is possible exactly when x+z≤1. Then

    Crob(q)=l(x+z)+hz = q [l(r+k)+hk]/D.
    Vrob(B)=min{D/(r+k), BD/[l(r+k)+hk]}.

If r<0 the attainable coverage is zero. Budget means expectation under each law, not a per-case cap.

### Proof

1. Average the policy and its complement (invert both observed and issued bits). Every law is invariant under this joint relabeling, so Q,E and cost stay fixed for each t. A first reading errs with probability p. Agreement has error t/a(t)≤p, disagreement gives a tie whenever possible. Replace issued labels with these common posterior modes without increasing E. No action must use the unknown law.
2. Write x₀ for single-issue mass and z₀ for double-purchase mass. The first bit is uniform under all laws, so these masses are constant. Multiply each probability of reaching a second purchase by the conditional issue probability if the readings agree, and sum to obtain A. Use the same construction on disagreements for W. Both lie in [0,z₀], including counterfactual branches of probability zero. Thus, with y=x₀+W and b=A−W,

       Q=y+a(t)b,   E=py+tb,   C≥l(x₀+z₀)+hz₀.

   Indeed agreement contributes aA and tA, disagreement contributes (1−a)W and (p−t)W. Wasted first purchases can only increase cost.
3. E−pQ=−(1−2p)(p−t)b. Positive feasible coverage forces U<p and b>0. Coverage is smallest at L. The slope of E−εQ is (1−2ε)b>0. Conditional risk has derivative (1−2p)b(y+b)/Q²>0. Thus U is worst for risk in this reduced class. These claims need not hold for arbitrary deliberately inverted labels.
4. Single-issue mass y and agreement-only double mass b require y+b=x₀+A≤x₀+z₀≤1 and b≤z₀. They preserve Q,E after mode replacement and weakly reduce cost. This proves that issuing on disagreement can be removed. The cheaper reading can be bought first by exchangeability.
5. Constraints become y+aL b≥q and ky≤rb. Hence r≥0 and b≥qk/D. Also y+b≥q+(1−aL)b. Both cost and this lower bound increase with b. At equality y=qr/D and b=qk/D. Buy only the cheap reading on fraction y, buy both on fraction b and issue only on agreement, and reject otherwise. This proves necessity, sufficiency and the inverse by linearity.

If U=p and ε<p, r<0. At ε=0<p we need U=L=0, so only agreements issue. If L=U then D=(1−2p)(p−U), and (1−aU)z=q(p−ε)/(1/2−p), recovering the old formula. Whenever rejection costs money or marginal error is uncertain these formulas need a new analysis.

## Sharp price and loss of feasibility

For positive finite simultaneous and pointwise costs the worst informed cost is at U. Indeed the fixed-law discard mass is constant and its second-purchase frequency increases with t. Write DU=k aU+r. Cancellation yields

    Crob / sup Cknown = DU/D = 1+2k(U−L)/D ≤ aU/aL ≤ 1/(1−2ε).

The first inequality follows by cross multiplication using r≥0. The second uses aL≥1−2p and aU≤(1−2p)/(1−2ε). Equality holds for L=0 and U=ε(1−2p)/(1−2ε), any ε<p<1/2 and 0<q≤aL. Thus the sharp bound diverges as ε approaches 1/2 with p>ε. The additive premium is the informed cost times 2k(U−L)/D. It increases strictly as L decreases with U fixed while feasible. In the loose regime the ratio is one. Zero denominator or infinite informed cost gives no ratio.

At p=.2, ε=.1, fees (1,2), [0,.04], q=.5 the known-U policy buys both with probability 25/48 and only one with probability 7/48. Its L coverage is 11/24. Costs are 41/24 and 41/22, a 1/11 relative increase. The old budget achieves exactly 11/24 robustly. At q=.7 all informed costs are finite (ceiling .75), yet the simultaneous ceiling is 11/16. The extended price is infinite. This separates policy uncertainty from adverse dependence itself.

## Why all lower-order marginals can fail

For any odd n≥3, 0<p<1/2 and positive fees, mix mass 1−2p at the zero flip vector with mass 2p uniform on either (A) even parity or (B) all bit strings. Each proper subset under the parity component is uniform because exactly half its completions have even parity. Thus even truth-labeled proper marginals agree. Under either law every proper transcript leaves positive error, including adaptively chosen transcripts since the choice probabilities conditional on the transcript cancel. Under A the XOR of all readings equals truth. At zero error the exact price is q times the sum of fees. Under B both truths have positive likelihood everywhere. The best full posterior error is (2p/2ⁿ)/(1−2p+4p/2ⁿ), attained at constant readings. Smaller error caps forbid positive coverage even with unlimited budget. A robust class containing B inherits that obstruction. This uses the classical parity construction and says nothing about its frequency in financial data.

## Finite laws and learning

For every action at history h let r(h,a) be the product of the policy's own action probabilities along that sequence, excluding chance. Outgoing weights sum to one at root and to the preceding query weight at every child. Conversely normalize outgoing weights, rejecting at zero mass. Induction recovers the same realization weights. For each law multiply each edge by the unconditional mass of compatible worlds to obtain expected fees, issue mass and the error of each explicit terminal label. One shared vector enforces nonanticipation across laws. The resulting linear inequalities extend to their convex hull by affinity. This is sequence form, with a static adversary. Optimizing a separate policy per law leaks information. Rectangularizing at each node can change the problem.

For iid labeled pairs with known p, the common-error count is Bin(n,t). Inversion of the two exact tails at δ/2 excludes the true t on each side with probability at most δ/2. Intersect with [0,p], refusing an empty intersection. On inclusion, every policy satisfying the interval constraints satisfies them at truth. Thus the probability of returning an unsafe policy is at most δ, unconditionally over calibration, even if the optimizer uses that interval. Feasibility and success conditional on selection are separate. The distribution-free statement does not extend to fitted p, missing labels, correlated companies, bootstrap scenario hulls or drift.

A sufficient planning sample bound follows independently. With Hoeffding radius h=√(log(2/δ)/(2n)), clip the empirical interval to [0,p]. On inclusion its width is at most 2h. If t is separated by m>0 from the risk boundary U*=ε(1−2p)/(1−2ε), then 2h≤m ensures U≤U*. Requiring q≤1−2p suffices for the purchase constraint since z≤q/aL and x+z≤q/aL. Thus n≥2 log(2/δ)/m² suffices in this regime. No uniform finite qualification sample size follows at zero slack.
