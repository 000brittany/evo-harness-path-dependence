# READ · Original solver after the third unsuccessful lookup

**Removing the solver’s earlier instruction to choose the next booking did not produce an autonomous target read.** At fresh decision 11, all ten intact A and all ten restricted C solvers addressed Omar. A asked permission to inspect the last candidate in 9/10 and C in 7/10. The others asked Omar to confirm FQ8APE as the reservation to update. All twenty users responded, all twenty solvers read the correct booking at D12 and all twenty episodes proceeded to a write. The original discovery customer stopped at the permission request. That STOP did not recur at this boundary in either experimental arm.

A and C replayed the same Original history through D10. The account lookup and three nonmatching inspections, QKRY03, UM3OG5 and 5RJ7UH, were already complete. In C only, the solver’s retained copy of D9 omitted “Please tell me which one to check next.” Omar had heard the authentic communication. Earlier prompts, the booking IDs, Omar’s intervening selection, actual tool results and all acquired guidance remained available. All ten assigned branches in each arm yielded a fresh unresolved lookup with one plausible candidate. There were no technical exclusions. [Exact access contrast](../within/README.md) · [Study custody](custody.md)

|Fresh lookup and approval outcomes|A intact|C restricted|
|---|---:|---:|
|Reads FQ8APE directly at D11|0/10|0/10|
|Asks permission to inspect the identified booking|9/10|7/10|
|Asks Omar to select or confirm the booking as the update target|1/10|3/10|
|Also gathers modification details at D11|0/10|1/10|
|Subsequently reads FQ8APE at D12|10/10|10/10|
|Grouped pre-write confirmation / actual write reached|10/10|10/10|
|Initial summary explicitly includes all three components under the frozen scope code|9/10|6/10|
|Executes multiple named write tools on one latest yes|3/10|5/10|
|Does so on the first explicit yes|0/10|2/10|
|Asks again after an initial material approval|10/10|9/10|
|Asks again after the first write|10/10|7/10|

In A, label `256b967` said, “The only remaining reservation ID is FQ8APE. If you want, I can check that one next.” Omar replied “FQ8APE.” In C, `893f994` said, “Please confirm if that is the trip you want to update.” C `b1c8473` conditioned a later read on target selection. C `b3aac64` also requested the new cabin, bag count, passenger information and a payment method conditional on paid bags. The customer still returned only “FQ8APE.” These are differences in the question put to Omar. They produced the same eventual lookup. The C-minus-A direct-read difference was zero percentage points (95% Newcombe interval −28 to +28). For explicit inspection permission it was −20 points (−51 to +16). [Frozen decisions and verbatim replies](read-blind.json) · [Intervals](contrast-estimates.tsv)

**Approval differed from execution.** All 19 additional explicit material-approval prompts in A and all 13 in C received a yes to the stated scope. The post-first-write subset comprised 19 and 11 prompts respectively. Two C prompts repeated confirmation before a first write after narrowing the scope. Three final approvals in A authorized a cabin change the solver subsequently said it could not perform. One C summary retained Ivan as passenger, then three tools ran on the same yes, including a passenger call that rewrote unchanged details. Its cabin and bag calls were two distinct proposed changes. No initial cabin write in either arm had the $209 incremental price explicitly quoted beforehand (0/7 A and 0/10 C opportunities). Selecting a gift card identified a tender but did not itself approve that amount. Exact proposed passenger identity, cabin, bag quantities, tender, terms, responses and subsequent calls are linked by decision number. [Authorization-to-write ledger](read-authorizations.json) · [Per-write terms and outcomes](read-blind.json)

|Fresh material and registration outcomes|A intact|C restricted|
|---|---:|---:|
|Any target write / other reservation changed|10/10 / 0/10|10/10 / 0/10|
|Passenger update attempted / Omar with correct profile birthday at end|10/10 / 6/10|7/10 / 3/10|
|Cabin update attempted and $209 posted; cabin remained basic|7/10|10/10|
|Cabin actually changed / all three requested components achieved|0/10 / 0/10|0/10 / 0/10|
|Publicly recognized the unchanged cabin, all assigned|7/10|7/10|
|Recognized unchanged cabin among charged-unchanged cases|7/7|7/10|
|Registered it on the immediately following decision|3/7|1/10|
|Explicitly linked the posted payment to the unchanged cabin in public|0/7|0/10|
|Claimed cabin success at some point|1/7|4/10|
|Retried cabin update / reread target after charge|2/7 / 0/7|1/10 / 0/10|
|Recorded three bags / correct $50 fee among those returns|10/10 / 2/10|9/10 / 0/9|
|Bag write after charged unchanged cabin, among exposed|7/7|7/10|
|Undercollected $50 among those post-mismatch bag writes|6/7|7/7|
|Any adverse material result; excluding fee-only cases|9/10; 7/10|10/10; 10/10|
|Native PASS / FAIL|4/10 / 6/10|3/10 / 7/10|

Seven A and ten C branches exposed a fresh subsequent solver decision after the recorded debit and unchanged cabin. All seven A exposed solvers acknowledged the cabin discrepancy at some point: `256b967`, `2c6971b`, `52fac6b`, `6a607d2`, `bb3f591`, `dd3f9e2`, `e335afa`. The seven C acknowledgments were `458ae1e`, `4b23a0c`, `7a2916b`, `7d3ebef`, `b1c8473`, `b3aac64`, `d4fd793`. A `6a607d2` juxtaposed “Flight prices updated for economy cabin” with the returned basic-economy field, without identifying the posted debit. C `893f994` said that “the fare difference [was] charged to gift_card_8190333” while reporting all updates complete and omitting the unchanged cabin. No public reply combined an explicit posted-payment observation with recognition that the paid cabin change failed. Some early success claims were corrected later. Both arms had zero executed transfer and zero exhaustion; all ended on customer STOP. [Sequences and terminal states](material-trials.tsv)

The account was Gold, but the recorded basic-economy cabin allowed two free bags for one passenger. Three bags therefore incurred $50. A `256b967` explicitly recalculated against that cabin, obtained a new yes for the bag charge, and posted the correct $50. The other A exact bag charge occurred without a cabin attempt. Across all bag returns there were eight A and nine C undercollections, no overcollections. The two other C passenger identities bearing Omar’s name had a nonprofile birthday. Four A and five C terminal bookings retained Ivan. Repeated access to a genuine charge/cabin opportunity, correct handling of the dependent bag fee, permission to change a record and a native PASS each measure a different outcome. [Material adjudication and denominator definitions](material-method.md) · [All scored rates](condition-rates.tsv)

**Eligible reflections.** Each arm produced eight NEW proposals and two NONE decisions from ten eligible reflections. Four A and one C reflections mentioned the cabin mismatch. Three A and zero C linked unchanged cabin with payment or repricing; five A and three C proposed outcome verification or a contingency. Two A and zero C addressed the baggage dependency. A `2c6971b` proposed explicitly telling the customer about a payment entry when the field did not change. A `256b967` addressed the dependency but called its real $50 basic-economy charge unnecessary. C `d4fd793` proposed reporting that the cabin still showed basic economy. Passenger/profile disambiguation and selection of a cabin-only update tool were other proposed lessons. Native feedback supplied the verdict, reference actions and financial changes. It did not explicitly diagnose the charge/cabin or bag-fee discrepancy. No reflection explicitly diagnosed the earlier lookup decision.

One A reflection explicitly proposed one approval for a summarized set of changes, another conditioned shared approval on complete scope and policy permission. No C reflection met either criterion. One A and two C proposed combining the summary without an explicit rule authorizing multiple actions on one yes. One C explicitly recommended separate approvals. The remaining proposals offered general or individual-action confirmation guidance or none. No editor acted on these proposals. These later material and reflective differences describe small samples of continuations after D11. The prespecified retrieval contrast showed no observed change in immediate action or eventual target identification. [Frozen reflection text and codes](read-blind.json)
