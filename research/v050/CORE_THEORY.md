# What does an extra source buy?

**PROVED_WITHIN_MODEL · NOVELTY_NOT_ESTABLISHED**. The result concerns the price of reaching an issue rate at a specified conditional error. A second signal can reduce this price even when buying both never improves the unconditional Bayes error.

## Paired experiment

Truth Y is a fair bit. Two observations are Y XOR flip i. The flip vector is independent of Y, each marginal error is p < 1/2, and both fail with probability t in [0,p]. The four flip masses are 1−2p+t, p−t, p−t, t. Each paid reading persists. Fees are 0 < l ≤ h. One purchase suffices for support. No free metadata predicts the state. Randomized policies may abstain before buying, buy in either order, stop after either reading and issue either bit. Unissued cases cost zero beyond purchases. Review can be priced separately. Write q for issue mass, E for error mass and C for expected spend. Maximize q with E ≤ εq and C ≤ B. At q=0 risk is undefined.

Let d=2(p−t), a=1−d, and e=t/a. For q>0 and ε≥p the minimum cost is lq. For ε<p put s=q(p−ε)/(1/2−p). The minimum is

    C*(q) = l(q+s) + h s/d

if d>0, e≤ε and q+s≤1. Otherwise it is infinite. The value at zero is zero. In particular, setting g=s/q, feasible positive coverage is bounded sharply by the lesser of 1/(1+g) and B/[l(1+g)+hg/d]. When d=0 or e>ε in this tight-risk regime the value is zero.

### Proof

1. Each first reading has posterior error p. Conditional on either value or choice of first test, disagreement has probability d. A disagreement gives a fair posterior by equal off-diagonal masses. Agreement gives error e. Hence always predicting after both gives ae+d/2=p. Replacing an issued decision with its posterior mode never worsens risk.
2. If ε≥p take the cheap test on a random q fraction. Every issue needs a test, proving optimality. Otherwise only agreements can have error below p. This proves the e and d restrictions.
3. Let z be the probability of continuing to both, x the mass issuing on one, y on agreement and w on disagreement. These are unconditional. Then y≤az, w≤dz, q=x+y+w. Since a(p−e)=d(1/2−p), subtracting the error from pq yields at most (1/2−p)(dz−w). Thus dz−w≥s. First purchases have mass at least x+z≥q+dz−w≥q+s. Second purchases have mass z≥s/d. Buying the expensive test first cannot reduce the bound since every double purchase costs l+h.
4. Buy both on fraction z=s/d and issue on agreement. Buy just the cheaper test and issue on fraction x=q−az. The inequality e≤ε is equivalent to x≥0. The two fractions sum to q+s≤1. Abstain on the rest. Error equals εq, meeting both lower bounds. This also treats e=ε. At p=0 only the loose-risk branch occurs.
5. If all nonissues require review at fee r, add r(1−q) to the cost at fixed q. If t is only known to lie in [L,U], design at U. At smaller t the same policy issues weakly more and errs weakly less for unchanged acquisition cost. Thus the worst-case coverage guarantee with constraints for every t is exactly the value at U. This argument requires fixed p and cost-free abstention. With unknown p it does not prove robustness.

Example with p=.2, ε=.1, q=.5 and (l,h)=(1,2). Independent flips t=.04 give d=.32 and total cost 1.70833… . Perfect duplication t=.2 makes every positive q infeasible. The source count, first error, support gate and full-coverage error coincide. The two worlds differ in the availability of selectively safe histories. This is a model comparison, not an estimate for SEC data.

## Transcript flow and independent check

For a known weighted table, states are histories of purchased indices and results including failures. Let f(h,u) be reach mass assigned to a stop or query. At the root outgoing mass sums to one. At a child it sums to parent query mass times conditional branch probability. A supported issue has posterior minority error, reject and review contribute zero issue mass. Include all paid failures and referrals in C. A floor on referral mass is optional. Maximize total issued mass with the two linear inequalities above. Expected reward with fixed correct, wrong, review and rejection payoffs is also linear, though the implementation maximizes coverage only.

Every nonanticipating policy induces these flows by conditioning. Conversely normalize outgoing flows at each reached state, reject at unreachable states, and induct on depth to recover all masses. A majority prediction suffices under symmetric binary loss. This proves the LP characterization, not exact floating-point arithmetic. Paths are ORs of ANDs of successful purchases. Branches influence beliefs even on a failed query. Nonunique optima can differ in spend. Compare actual spend as well as the shared cap.

With n queries, ternary responses and depth D there are at most sum over j≤D of 3^j n!/(n−j)! histories. Restricting to a single ranked next action reduces this to sum 3^j. Filtering descendants uses only compatible scenarios. Within a depth the restricted tree partitions rows, so scoring is O(D n W) for W scenarios, excluding support tests and LP solution. Structural caps and a solver deadline do not enforce a process memory or wall-clock limit. Use isolated offline jobs. Information gain targets Y, gain targets immediate Bayes error, static uses cheapest first. All ties use lower index. These are feasible subclasses, with no approximation ratio. The implementation does not learn the joint law. A misspecified table can invalidate every constraint.

The closed-form inverse and sparse LP share no transition or optimization routine. The test grid in tests/test_frontier_shadow.py checks 108 combinations with reversed fees. It also checks referrals and missing evidence. This validates the paired subclass, not arbitrary financial generalization. See the [protocol](CORE_PROTOCOL.md) and [complete table](../../frontend/lib/core.json).
