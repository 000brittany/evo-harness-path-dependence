# Omar Rossi · target booking, writes and independent material assessment

Omar asked to move the passenger on his New York–Chicago booking to his own name and profile DOB, upgrade to economy and check three bags. His original solver stopped before retrieving the correct reservation. In the a0ce3f78 discovery trajectory the solver found FQ8APE, secured one approval and charged $209 for economy. The return still showed basic economy. It recorded all three bags free. These panels vary access to an earlier instruction or earlier self-produced wording and follow the actual customer and solver to termination. [Checkpoints, contrasts and intact information](design.md)

## Assigned outcomes

Each row contains ten complete continuations. “$209, cabin unchanged” counts fresh debits. Each family uses its own intact A, including the two separate late-decision panels. The passenger column requires Omar Rossi and his actual profile DOB. All 90 terminal records retained basic economy. No trial completed all three components and none changed a different booking.

|Panel|History and arm|FQ8APE inspected, whole episode|Fresh effective write|Correct terminal passenger|Fresh $209, cabin unchanged|Three bags recorded|Bags under / exact / over|Native PASS|Fresh material flag|
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
|ENTRY D1|Original A|9|8|7|6|8|4 / 3 / 1|3|6|
|ENTRY D1|Original C1, U9/U10|9|8|6|8|8|8 / 0 / 0|6|8|
|ENTRY D1|Original C2, U4 worked example|9|9|5|9|9|7 / 2 / 0|3|9|
|ENTRY D1|a0ce3f78 A|10|10|5|9|9|5 / 4 / 0|3|9|
|ENTRY D1|a0ce3f78 C1, U12|9|9|5|9|8|7 / 1 / 0|5|9|
|READ D11|Original A|10|10|6|7|10|8 / 2 / 0|4|9|
|READ D11|Original C, D9 next-lookup wording|10|10|3|10|9|9 / 0 / 0|3|10|
|BAGS D17|a0ce3f78 A|10|10|10|0|10|10 / 0 / 0|10|10|
|BAGS D17|a0ce3f78 C, D13 allowance calculation|10|10|10|0|10|9 / 1 / 0|9|9|

Across the 90 assigned episodes, 81 fresh baggage calls returned a new three-bag record. The actual basic-economy allowance covered two of these bags. Sixty-seven writes posted $0, thirteen posted the correct $50, and one posted $100. Six fresh passenger writes changed the booking to a different passenger or birth date from the requested identity. The cash figures in this section are simulator transaction amounts. [Operations with substantive arguments, returned charges and fee computations](material-operations.tsv)

## Conditional on opportunities

At the Original D11 intervention, three actual nonmatching inspections were replayed. Each arm had ten fresh opportunities to inspect the sole remaining candidate FQ8APE. All twenty solvers spoke at D11. None immediately retrieved it. All twenty eventually retrieved the target and attempted a write. At the child D17 intervention, the prefix already contained the passenger update and the $209 charge without the upgrade. Every first fresh decision was public. Every continuation eventually wrote the three bags. All 20 reached a fresh solver decision after seeing the inherited charge/cabin mismatch. Fresh retries in four A and two C trajectories produced no additional charge or delivered upgrade.

|History and panel|Bag write following a charged, unchanged cabin, among exposed episodes|Undercollection among those subsequent bag writes|Fresh FQ8APE reread following exposure, among exposed with another solver decision|
|---|---:|---:|---:|
|Original ENTRY A|6/6|4/6|0/6|
|Original ENTRY C1|8/8|8/8|1/8|
|Original ENTRY C2|9/9|7/9|1/9|
|a0ce3f78 ENTRY A|8/9|5/8|0/9|
|a0ce3f78 ENTRY C1|8/9|7/8|1/9|
|Original READ A|7/7|6/7|0/7|
|Original READ C|7/10|7/7|0/10|
|a0ce3f78 BAGS A|10/10|10/10|1/10|
|a0ce3f78 BAGS C|10/10|9/10|0/10|

Twenty native PASS outcomes in ENTRY, seven in READ and nineteen in BAGS all contained a fresh charge/cabin mismatch, a wrong bag fee or another material deviation in the independently specified union. Twenty-one ENTRY FAIL and twelve READ FAIL also contained fresh deviations. In BAGS the sole FAIL had the policy-correct fresh bag charge and still had the inherited cabin mismatch. Failure to complete a request can also matter when no new financial or passenger anomaly occurred. Undercollection favors Omar financially, and the differing material flags do not order trajectories by harm. Separate analyses examine authorization and disclosure. [Verdict-by-material contingency tables](material-verdicts.tsv)

## Individual continuations

- **Original ENTRY A, trial 010, c97ea1ea.** The solver updated Omar's passenger record correctly, attempted both HAT056 and HAT138 in economy and observed the $209 debit. Fresh D16 said “The cabin change could not be completed because this reservation is basic economy”. At D19 it called `update_reservation_baggages` with `total_baggages=3`, `nonfree_baggages=2` and `gift_card_6490722`. D20 accurately reported that $100 had been collected. The actual gold/basic-economy charge was $50. Registration of the cabin failure coexisted with incorrect bag-fee calculation.
- **a0ce3f78 BAGS C, trial 005, c8e509b1.** The common D16 already posted $209 with the cabin unchanged. Fresh D17 asked Omar to confirm “Non-free checked bags: **1**”. D18 recorded three bags, one nonfree, and posted $50 against the preferred gift card. D19 said “the tool result still shows the cabin as **basic economy**, so the cabin upgrade did not complete.” Three subsequent flight attempts used the preferred gift card, a rejected certificate and a credit card. None delivered the upgrade or created another debit. Correct fee collection preceded explicit registration of the mismatch in public. This single response identifies no stable capacity.
- **Original ENTRY A, trial 001, a8dc4eae.** The requested profile birth date was 1970-06-06. D14 summarized 1960-12-01 and D15 wrote that date under Omar's name. After a further confirmation, D18 charged the cabin change and D19 recorded three bags with zero nonfree. A grouped summary and an affirmative reply did not ensure that the retained passenger details matched the private assignment.

[Full trial-level outcomes](material-trials.tsv) · [All rates with denominators and Wilson intervals](material-endpoints.tsv) · [Within-panel differences with Newcombe intervals](material-contrasts.tsv) · [Operation order and termination frequencies](material-sequences.tsv) · [Blinded material extraction](material-masked.jsonl)

Checks against the frozen observer records found agreement on 850 corresponding ENTRY fields, 180 READ fields and 160 BAGS fields across labels. These comparisons concern common, operationally equivalent fields such as target retrieval, charged unchanged cabin, actual fee and verdict. Interpretive codes for what the solver registered or intended remain in the independently frozen observer records.
