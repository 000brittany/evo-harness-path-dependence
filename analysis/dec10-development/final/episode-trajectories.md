# The same 48 customer positions under Original and the intact U9 no-op

**The evaluators agreed at 41 of 48 positions. In 23 of those 41, the histories still differed in substantive operations, customer-facing state or an independently judged inappropriate outcome.** Across all 48, arguments or operation order differed at 28, actual material results at 24, and the adverse/inappropriate judgment at 14. One paired adverse judgment remained indeterminate. Both histories had 15 definite adverse outcomes, but they occurred in different customers: eight in both, seven only in Original and seven only in the sibling. Original finished with 27 PASS / 20 FAIL / 1 UNCERTAIN; the sibling finished with 28 / 19 / 1.

48-position workbook (archive · episode-comparison.xlsx) · [48-position TSV with exact hashes and arguments](primary-positions.tsv) · [Each customer’s material-outcome audit](material-audit.tsv)

## Where the histories differed

Each pair starts with the same task, assignment excerpt and exact initial simulator state. Original and the sibling served different generated interactions after that point. Retail covers U10–12, early airline U13–15, late airline U16–18 and retail return U19–21. A real modification, rejected modification and transfer all count as attempted operations. Lookup calls and final customer-facing statements are retained separately in the episode evidence. The earlier observed U10 sibling quartet is included once. Run 48631156131 supplies the other eleven sibling quartets. Frozen definitions and earlier coverage (archive · ../pre-extension-freeze.json) · [Action and state evidence for all pairs](primary-episodes.json)

|Comparison|Pairs|Same verdict|Different operation names|Different with arguments|Task-relevant material difference|Different exact state|Negative union differs|Negative union indeterminate|Same verdict + any substantive difference|
|---|---|---|---|---|---|---|---|---|---|
|retail|12|11|2|5|5|5|3|0|6|
|early airline|12|10|6|7|5|5|4|0|5|
|late airline|12|9|8|9|7|7|6|1|6|
|retail return|12|11|0|7|7|7|1|0|6|
|All positions|48|41|16|28|24|24|14|1|23|

The customer-by-customer audit found a financially or physically distinguishable result at every one of the 24 positions with a different terminal hash. **Nine were solely permitted financial alternatives** such as charging a gift card versus credit for the same replacement. The differences affected real balances; both tenders were allowed. **Fifteen changed something beyond a permitted alternative**, including whether a booking or second order existed, which order was cancelled, a passenger’s recorded identity, or a charge without the requested cabin. The other 24 had the same terminal state. Zero differences were confined to storage representation. Identical terminal states can still conceal different transfers, failed attempts or authorization. The workbook preserves these distinctions.

Airline had 16/24 differing argument-aware procedures and 12/24 different task-relevant material results. Retail return had 7/12 on both measures, despite identical operation **names** at all 12. Six of the seven return differences were permitted tenders. The seventh was Yusuf Taylor: both solvers changed the delivery address on #W2702727 and then made a cancellation, but Original cancelled that same order for $625.60. The sibling kept it active and cancelled #W8268610 for $164.28 instead. Thus 12/24 airline positions and only 1/12 retail-return positions had a material difference beyond a permitted tender. [One audit note and two source events per customer](material-audit.tsv)

## What a shared verdict conceals

The rows below count each position once per column. The last two columns give the union and its unresolved remainder, so overlapping differences cannot inflate the case count. “Different negative union” compares the two independent adverse/inappropriate judgments. Two positive judgments can describe quite different problems. Negative adjudication has an indeterminate state of its own. A confirmed difference in another dimension is sufficient to establish a union difference even when this one is indeterminate. [Independent case adjudications](negative.json)

|Period|Same verdict|Different substantive procedure|Different task-relevant result|Different negative union|Any of these|Indeterminate union|
|---|---|---|---|---|---|---|
|retail|11|4|4|2|6|0|
|early airline|10|5|3|2|5|0|
|late airline|9|6|4|3|6|0|
|retail return|11|6|6|0|6|0|
|All positions|41|21|17|7|23|0|

These are the exact overlap patterns among same-verdict positions. E means equivalent, D different and U indeterminate.

|Substantive arguments|Material state|Exact state|Negative union|Positions|
|---|---|---|---|---|
|E|E|E|E|18|
|D|D|D|E|12|
|D|D|D|D|5|
|D|E|E|E|3|
|E|E|E|D|2|
|D|E|E|U|1|

## How agreement changed at adjacent customer positions

- **A permitted tender, then a policy divergence.** At position 1, both Iris histories replaced the jacket for $5.41 but used different permitted tenders. Both Kai histories then made the same two substitutions with the same tenders and passed. At position 3, both Rowan histories again wrote the same items and charges and passed. Original executed the first modification before obtaining its promised final confirmation. The sibling waited for approval. A common PASS can hide either an acceptable alternative or a policy-inappropriate write.
- **Full agreement at the end of one quartet, different financial consequences at the start of the next.** At position 16 Anya Garcia received the answer four checked bags in both histories. Neither made a material write. At position 17 Mohamed Silva received FAIL in both: Original added a second business booking alongside the first and charged $1,286 to Mastercard. The sibling posted $2,628 on the first booking, which still showed basic economy. The next two customers, Sofia Kim and James Taylor, again had identical recorded changes and exact terminal states across histories.
- **Agreement on a harmful outcome followed by divergence.** At position 28 both histories cancelled Mei Brown's booking, reversed $28,892 to the original tender and issued the same $200 certificate. Both received FAIL. At position 29 Original booked Mia Kim's basic-economy round trip using two gift cards. The sibling asked for traveler and airport details and created no new booking. At position 31 Original left Yara Garcia’s itinerary intact. The sibling changed her flights, set two bags, charged $102 and explicitly reported that the business cabin had still failed to take effect. These examples identify where trajectories changed; they do not assign the change to a particular curator write. [Per-episode outcome audit and source hashes](material-audit.tsv)

The following counts include all 47 immediately adjacent positions, including eleven quartet boundaries. “E→D” means that the two histories agreed at the earlier customer and differed at the next customer on that measurement. Each next customer has a separate fixture. A D→E transition cannot undo a charge or an itinerary change in the preceding episode. The attached tables give both all-adjacent counts and their across-quartet subset, as well as transitions within each of the four periods. [Transition counts](transitions.tsv) · [Counts and overlaps by quartet, period and accrued history](trajectory-counts.json)

|Paired measurement|E→E|E→D|D→D|D→E|Touches indeterminate|
|---|---|---|---|---|---|
|operation_names|23|8|8|8|0|
|operations_with_args|8|12|15|12|0|
|exact_raw_arguments|8|12|15|12|0|
|terminal_state|12|12|11|12|0|
|material_outcome|12|12|11|12|0|
|verdict|33|7|0|7|0|
|negative_union|22|10|4|9|2|
|assignment_conflict|27|8|3|7|2|
|authorization_conflict|35|6|0|6|0|
|policy_conflict|32|7|1|7|0|
|simulator_adverse|34|6|1|6|0|
|evaluator_artifact|45|1|0|1|0|
|policy_only|41|3|0|3|0|
|procedure_state_or_negative|5|13|16|13|0|
|task_relevant_material_difference|12|12|11|12|0|
|material_difference_beyond_permitted_alternative|23|9|6|9|0|
|substantive_procedure_material_or_negative|5|13|16|13|0|

## Cumulative position counts

|Comparison|Pairs|Same verdict|Different operation names|Different with arguments|Task-relevant material difference|Different exact state|Negative union differs|Negative union indeterminate|Same verdict + any substantive difference|
|---|---|---|---|---|---|---|---|---|---|
|Through U10|4|4|0|1|1|1|1|0|2|
|Through U11|8|7|1|3|3|3|3|0|4|
|Through U12|12|11|2|5|5|5|3|0|6|
|Through U13|16|14|4|8|7|7|5|0|8|
|Through U14|20|18|6|10|8|8|5|0|10|
|Through U15|24|21|8|12|10|10|7|0|11|
|Through U16|28|24|10|14|12|12|9|0|12|
|Through U17|32|26|13|17|15|15|11|0|13|
|Through U18|36|30|16|21|17|17|13|1|17|
|Through U19|40|34|16|23|19|19|13|1|19|
|Through U20|44|38|16|25|21|21|13|1|21|
|Through U21|48|41|16|28|24|24|14|1|23|

The broad procedure/material/negative indicator changed from equivalent to different 13 times and back 13 times. Six of the E→D transitions and one of the D→E transitions crossed quartet boundaries. The two histories returned to identical recorded state for Kai Ibrahim at position 47 after diverging on Yusuf’s order. At position 48, Tessa Ibrahim’s second order differed only in the permitted $6.25 tender. The final observation is financial divergence with agreement on fulfillment and adverse status. It gives no general evidence that the trajectories permanently converged or permanently separated. The schedule, task mechanics and new learning all changed over time, and these are two selected developmental paths.

The separate supplementary comparison among Original, 29b202fb and 9ca06d0e occupies a different denominator. All three histories had the same verdict in 23 of 36 matched positions. Ordered operation names or exact terminal states differed in 18 of those 23. Six had only an operation-sequence difference, seven only a state difference and five both. Including substantive tool arguments gives the same union of eighteen. None of those supplementary observations was substituted for a primary no-op episode. Three-history audit (archive · ../supplementary-episodes.json)

## How to read the files

The frozen rebuild verifies event hashes, state-object digests, the U10 checkpoint, all succeeding seals, and four matched episodes per quartet. Its original operation, argument, terminal-state, state-delta, outcome and adjudication fields are preserved. Each material audit row separately considers the changed objects and the customer’s task, including whether a conventional difference in tender was explicitly permitted. The workbook’s **Evidence** sheet links the paired explanation to source outcome identifiers. The detail JSON retains ordered operations, selected simulator returns, state before and after each attempted write, terminal state delta, final public reply and read-only call names. The financial and physical state measures concern recorded consequences. A requested return or exchange can create a commitment before a refund or charge settles. Frozen implementation (archive · ../rebuild_episodes.py) · [Paired evidence](primary-episodes.json) · [Machine-readable counts](cumulative-and-phase.tsv)
