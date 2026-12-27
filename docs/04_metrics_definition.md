# Metrics definition

For each reviewed job, let P contain distinct normalized predictions including unmapped tokens and G contain distinct human-approved required and preferred skills.

- Correct (TP) = size of P intersect G.
- Wrong (FP) = size of P minus G.
- Missing (FN) = size of G minus P.
- Precision = TP / (TP + FP).
- Recall = TP / (TP + FN).
- F1 = 2TP / (2TP + FP + FN).
- Exact match = 1 if P equals G, otherwise 0; report exact matches and the fraction of reviewed jobs that match.
- Missing required and missing preferred are separate counts from FN.

Aggregate over all reviewed jobs using summed TP, FP and FN (micro averaging). A metric whose denominator is zero is N/A. Two empty sets are exact matches. For example, if a job requires Python and prefers Excel while predictions contain Python and Leadership, TP=1, FP=1, FN=1, precision=recall=F1=0.5 and missed preferred=1.

