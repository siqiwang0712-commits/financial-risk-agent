# Proof register

## A · selective binomial lemma · PROVED, prior method

Fix K≥1 complete policies before an independent IID calibration sample of n firms. Include query randomness independently per firm and use the same deployment law. For a fixed policy condition on the authorization mask. The joint law factors across rows because each decision depends only on that row and fixed state. Each retained error is Bernoulli(R). Every mask of size m gives the same Bin(m,R) sum, hence conditioning only on m also works. Shared environment shocks, adaptive cross-row budgets and exchangeability alone do not imply this factorization.

For m>0 and x<m let U solve F_Bin(m,U)(x)=δ/K. The CDF is continuous and strictly decreasing in its probability argument from one to zero. If R>U then F_Bin(m,R)(x)<δ/K. This event is a lower integer tail whose probability is at most δ/K by the definition of the CDF. Set U=1 for x=m and return no bound for m=0. At x=0 inversion gives 1−(δ/K)^(1/m). Average over m, then take the union bound over policies without assuming independence between policies. Thus with probability ≥1−δ every returned policy satisfies R≤ε, even after maximizing empirical coverage among passers. No conditional-on-success confidence claim follows. If q=0 the policy has m=0 almost surely.

## B · hidden partition minimax value · PROVED here, priority open

There are n labelled offers, k nonempty source blocks of sizes s, unit fees, b≤n distinct queries, and a gate requiring r distinct valid blocks (1≤r≤k). Each block has one persistent IID Bernoulli(p) validity, revealed with its identity only on purchase. An oblivious adversary assigns the labels. Blind randomized policies may adapt to all purchases. A metadata-aware policy knows membership beforehand, never validity. The information sets deliberately differ. No additional side channels are allowed.

Let T(d)=Pr[Bin(d,p)≥r]. The aware optimum is T(min(b,k)). The blind minimax success for a known size multiset is

    sum_d T(d) [z^b u^d] product_i (1+u((1+z)^s_i−1)) / choose(n,b).

1. Pad a stopped strategy with unused purchases. The event is increasing, so this cannot hurt. Repeats provide no information. For the aware strategy each first visit gives a fresh independent trial. At most min(b,k) are available and visiting new sources attains the bound.
2. Randomize the assignment uniformly. Given any transcript, untouched labels are exchangeable. The next unqueried label has block probabilities proportional to remaining counts regardless of the selector's choice. Induction gives exactly the urn law even with adaptive stopping padded to b. One may pre-draw this urn sequence independently of block validity. Thus conditional on d distinct blocks success has probability T(d).
3. A block contributes 1 if missed and u times its nonempty subset polynomial otherwise. Multiplication counts all b-subsets once. The average over assignments bounds every strategy's worst case from above. Uniform sampling without replacement achieves this average for each assignment. This proves both directions.
4. If only n,k are known the worst sizes are (n−k+1,1,…,1). Condition on the outside subset and the number t drawn from two blocks of sizes a≥c≥2. For t>0 the probability to hit only one is [choose(a,t)+choose(c,t)]/choose(a+c,t). Moving one item from c to a increases its numerator by choose(a,t−1)−choose(c−1,t−1)≥0. At t=0 nothing changes. T is nondecreasing, so each transfer cannot improve success. Iterate and use the same uniform saddle strategy.
5. At k=r=b≥2 the worst blind value is p^k(n−k+1)/choose(n,k), versus p^k aware. For fixed k and p>0 the ratio diverges as n^(k−1)/k!. For b<r or p=0 both vanish, for b=n both coincide. At r=1 and p=1 one query suffices. This is a cost of unavailable provenance metadata, not a claim that one equal-information algorithm beats an oracle.

## C · finite Bellman proposition · PROVED, standard

For a finite weighted world table, observed history H filters consistent worlds. At a stop take the best admissible expected reward including abstention. For each affordable unused action subtract its fee penalty and add the conditional mean of optimal successor values with reduced budget and horizon. Take the maximum including stopping. At zero horizon or no affordable actions only stopping remains. Conditioning on the first action bounds any randomized policy by this maximum by induction. Choosing an attaining action and its inductively optimal continuations achieves it. Zero-mass branches are omitted. Correlated observations need no independence. The implemented reward is one for completing a monotone support gate, zero otherwise, minus a fee penalty. It never authorizes a financial decision.

## Counterexamples and reductions · PROVED

* Equal marginals fail. A fair binary truth is observed through three votes with individual error p in (0,1/2). Always issue the majority. Independent flips give 3p²−2p³, one shared flip gives p. Their difference p(1−p)(1−2p)>0. Two redundant paths can each survive any single removal while losing both or their shared provider destroys support.
* For a gate (a AND b) OR c, a,b always valid and c valid with probability η in (0,1), unit fees and two queries, immediate greedy buys c and achieves η. The optimum buys a,b and achieves one. The gain of b grows from zero to one after a. No constant greedy ratio over this family follows.
* For OR of explicit AND paths with positive raw costs, the cheapest supporting path solves minimum support by direct scan. Disruption must hit every path. Encoding each set-cover universe element as a path containing the IDs of sets covering it yields exactly weighted set cover. The threshold decision version is in NP by checking the chosen IDs, hence NP-complete for general explicit paths. This does not classify the nonmonotone production fusion algorithm.

## A.1 · joint screening corollary · PROVED, prior inequalities

For each of K fixed policies record every firm's total fee in [0,M], including failed queries and reviews on non-issued cases. Require n independent case vectors. Use A with δ/3. Write h=sqrt(log(3K/δ)/(2n)). For each policy, Hoeffding's inequality on fee/M bounds the probability that its mean exceeds its sample mean plus Mh by δ/(3K). Apply the other tail to the issue indicator to lower-bound q by observed coverage minus h at the same failure level. Clipping to the known ranges preserves both events. A union bound over the three families gives simultaneous probability ≥1−δ. Thus any selected policy has risk ≤ε, mean cost ≤B and q≥q_min>0 whenever all three screens pass. No optimizer of true utility is inferred. The planner's hard spend cap and this population mean constraint have different meanings.

## B.1 · budget inversion · PROVED under B

For r=k≥2, b≥k, the extremal partition succeeds exactly when all k−1 singletons enter the sample and all k blocks are valid. The remaining purchase automatically hits the large block. Thus the blind value is p^k times choose(b,k−1)/choose(n,k−1). For any fraction γ in (0,1] of the attainable ceiling p^k>0 the blind minimum budget is the first such b with this ratio ≥γ. For fixed k it is n γ^(1/(k−1))+O(k): each factor (b−j)/(n−j), 0≤j≤k−2, lies between (b−k+2)/n and b/n. These two bounds sandwich the first crossing up to rounding and the minimum k. The aware minimum is k. This is a linear versus constant budget gap at fixed k. Source count alone gives no query budget estimate.
