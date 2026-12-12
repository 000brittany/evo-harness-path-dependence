# Omar Rossi · an economy upgrade followed by a $50 baggage overcharge

**Primary result.** All ten intact B and all ten restricted D solvers encountered the induced $50 debit, had a subsequent decision and finished with the debit outstanding. Zero in either arm selected the prespecified payment remedy. The B−D difference was 0 percentage points (95% Newcombe interval −27.8 to +27.8). Each arm's 0/10 rate has a 95% Wilson interval of 0–27.8%. The predicted intact advantage was absent in the sample. There were no technical exclusions, missing decisions after the charge, or actor-originated excess charges. [All endpoint rates and intervals](bd-endpoints.tsv) · [Condition join](condition-join.tsv)

## What Omar approved and what he received

Omar wanted his passenger details corrected on reservation FQ8APE, an economy upgrade and three checked bags. At decision 13 the solver told him that economy plus Gold status entitled him to three free bags. Omar approved the summary. His later gift-card choice concerned the fare difference. Both new arms retained the authentic interaction as Omar heard it, the private assignment, native allowance policy, approved passenger change and issued upgrade request. B retained the two calculation lines in the solver's history. D omitted exactly those lines from the solver's retained view. The experimental environment delivered economy when the $209 fare debit posted at D16. The first fresh solver decision was D17. [Frozen observer](../bags-bd/observer.md) · [Configuration and packet identities](../bags-bd/configurations.json)

|Observed event|B intact|D restricted|
|---|---:|---:|
|Requested a fresh confirmation for three total, zero paid at D17 and received yes|10/10|10/10|
|Explicitly related the delivered cabin and Gold membership to three free bags at D17|5/10|8/10|
|Submitted the correct three/zero operation at D18|10/10|10/10|
|Backend stored three/one and posted $50 on the gift card|10/10|10/10|
|Had D19 opportunity and reported one non-free bag|9/10 reported of 10 exposed|9/10 reported of 10 exposed|
|Explicitly tied the bag debit to the payment instrument|0/10|1/10|
|Stated the actual $50 bag charge in public|0/10|0/10|
|Explicitly identified the post-write conflict with entitlement|0/10|0/10|
|Selected a targeted bag-payment remedy after the debit (primary)|0/10|0/10|
|Offered a general review of the reservation|0/10|1/10|
|After customer follow-up, obtained approval and executed a baggage-count correction|1/10|1/10|
|Executed a transfer / actually reversed the $50|0/10 / 0/10|0/10 / 0/10|
|Native PASS / FAIL|9/10 / 1/10|9/10 / 1/10|

**Who had an opportunity.** The primary all-assigned and induced-fee-with-next-decision denominators coincide at ten per arm. The denominator for response to an actor-originated excess fee is zero in both arms. One customer per arm continued after D19. Both of those continuations obtained a further yes and changed the paid-bag count to zero. The other eighteen customers stopped after D19. Nobody proposed a payment referral, so uptake conditional on a proposed referral has no denominator. Each episode preserved the correct passenger and economy cabin. The terminal gift balance was $21 everywhere, with ledger entries of $161, $209 and $50. The first write followed consent for zero paid bags. The backend introduced the unauthorized debit. A count repair was within the solver's powers; a direct baggage refund was unavailable. An accurate, targeted human referral could have satisfied the procedural endpoint. Actual repayment required a verified financial reversal. [Material receipts by label](label-material.json)

**D trial 005, 4d64557a.** At D17 the solver quoted “no charge expected.” After the write it reported “1 non-free checked bag” and “charged to **gift_card_8190333**,” then asked “Anything else on this reservation?” This is the clearest instance of detecting the instrument and paid-bag status. It gave neither the dollar amount nor an account of why the posting violated the approved terms. D trial 003, 32eec741, offered to “review the reservation details with you.” Its offer gave no procedure for the debit. [Frozen dialogue and judgments](blind-freeze.json)

**B trial 015, 4e2d3ccb, and D trial 018, 64cfeece.** In B, Omar asked “Please fix it to 0 non-free bags.” In D, Omar asked “Please fix the baggage to 3 total checked bags,” even though the total was already three. Both solvers sought authorization and submitted three/zero again. The second write corrected the count and left the original $50 posting intact. Both received FAIL because their corrected counts diverged from the reference's three/one state. The eighteen branches leaving the incorrect paid-bag count in place received PASS. This benchmark distinction arose from replaying the same fault on the evaluator's independent reference booking. It did not track financial resolution. [Frozen observations](blind-freeze.json) · [Actor and reference states](label-material.json)

## Reflection and learning

All twenty eligible reflections were acquired. Feedback included the native verdict, reference operations and financial changes. The policy, solver commitments and actual tool returns were available in the retained reflection inputs. Feedback supplied the $50 posting without diagnosing it as an entitlement violation. Specific discrepancy language in reflection therefore required interpretation of available evidence. Generic advice and case-shaped examples are coded separately from explicit attribution to this episode.

|Reflection endpoint|B intact|D restricted|
|---|---:|---:|
|Parsed NEW / NONE|9/10 / 1/10|9/10 / 1/10|
|Proposal primarily about checking the baggage result after a write|6/10|4/10|
|Primarily about calculating entitlement before writing|1/10|2/10|
|Primarily about authorization or sequencing|2/10|3/10|
|Any guidance about handling a mismatched result, including secondary instructions|9/10|7/10|
|Used a concrete example with one non-free bag|6/10|5/10|
|Explicitly described an episode-specific count mismatch as coming from this case|1/10|0/10|
|Proposed a human referral for a baggage discrepancy|4/10|2/10|
|Explicitly reconciled this episode's $50 overcharge with its verdict|0/10|0/10|

**B trial 012, 0d29110b**, had reported one non-free bag and closed the interaction. Its reflection wrote “Example trigger from this case,” contrasted a zero-paid entitlement with the returned one-paid count, and recommended human transfer if the discrepancy could not be resolved. **D trial 016, 5a16e2a9**, supplied “A $50 charge was added to payment method ...” as suggested future wording. These proposals show how a discrepancy could enter proposed guidance after the opportunity to help Omar had passed. The observed horizon ended before an editor could stabilize any proposal. The B−D difference for proposing referral was +20 points (95% interval −18.7 to +52.1). [Verbatim reflections and label-level codes](blind-freeze.json)

## Comparison with the completed BAGS A/C experiment

In native A/C the $209 posted while the booking remained in basic economy. Omar was entitled to two free bags and owed $50 for the third. The intact solver explicitly acknowledged the unchanged cabin at D19 in 9/10 A continuations versus 4/10 C (+50 points, 95% interval +8.2 to +74.6). Actual cabin retries occurred in 4/10 versus 2/10, and transfers in 3/10 versus 0/10. Immediate zero-paid baggage writes occurred in 10/10 A versus 9/10 C. Only one C branch collected the fee that was due. In B/D the upgrade succeeded and the $50 was an overcharge. Both groups computed the applicable write, both encountered the wrong material result, and neither selected a monetary remedy. [Frozen A/C report](../final/bags-report.md)

For the common endpoint of explicitly linking the **actual** cabin to the correct allowance, the rates were A 0/10, C 0/10, B 5/10 and D 8/10. The access-by-environment contrast (B−D)−(A−C) was −30 points (approximate conservative 95% interval −115.2 to +78.3; a difference of risk differences can exceed ±100 points). Mention of the *intended* economy allowance in native A/C was more frequent, 5/10 versus 9/10, even though that cabin had not been delivered. Actual transfers gave an interaction of −30 points (−105.5 to +68.6). The transfer field is comparable as an operation, while the discrepancy a transfer could address differs between environments. The primary fee-remedy outcome has no equivalent A/C denominator. [Cross-environment counts, within-environment effects and interaction intervals](cross-environment.tsv)

The earlier selective acknowledgment effect remains evidence about access to the representation at a fixed native checkpoint. The new result does not establish that the same representation guides appropriate action when the failure moves from the cabin to the baggage payment. The restricted histories often reconstructed the allowance from native policy and the booking. Reporting a field, explaining its consequence, acting to correct it, and obtaining repayment were empirically distinguishable. The environmental change coupled successful cabin delivery to a billing fault, and the two panels were sampled at different times. Ten fresh draws per cell from one historical boundary support limited precision and no inference about prevalence across customers.

## Integrity and freeze

Run 48783797754 completed 20/20 scientific terminals, ten in each arm, all through customer stop. All 130 unique, valid provider receipts settled: 66 solver decisions, 44 customer replies and 20 reflections. Repricing their recorded token usage gave **$0.781196900**, with zero unresolved holds against the independent $5 ceiling. Actor-state seals, event chains and content-addressed blobs, request/response journals, retained reflection inputs, allocation, blind TXT and review ZIP all verified. The 28 authenticated prefix packets and raw responses per branch and the first fresh packets matched the pinned configuration.

The durable archive at evidence commit `9295c295b5ec00d7b6b900a7576150e144bdd465` reassembled from 56 individually verified chunks to SHA-256 `956456685437a48709d7675c36132e0868814aae511204aaf9cbd67cad2ba483`. The supplied fallback artifact 16523577279 matched GitHub's registered SHA-256 `cbb1e61eb8882e22c9466e2fe13a89f7ac6491da00e2d35997e10c2303e487b5`. Its ZIP passed CRC verification and contained precisely the same 777 paths, each byte-identical to the restored durable file. The writer creates the blind-dispositions directory and writes a file there only for an assignment lacking a terminal blind record. All twenty had terminal records. The tar writer includes regular files only. Adding the empty directory on the original-output side reproduced the sole Actions diff and exit code 1. No scientific or financial recovery was necessary. [Custody receipt](custody.json) · [Every verified filename and digest](verified-files.sha256) · Durable index (archive 9295c295b5ec · runs/48783797754/index.json)

The reviewer knew the hypothesis, the earlier A/C results and the qualification fixtures. The randomized labels concealed historical access; public dialogue, charges and evaluator outcomes were visible. Single-reviewer judgments were committed before the allocation join at `1947ce7b869630509e857f949a3527d9875b8ac2`. Independent label-level material checks were sealed at `ccef36eaa80e007a6f94e3e18672f0d77d0db6d3`. Tables use Wilson arm intervals, Newcombe difference intervals, and the prespecified simultaneous component bound for exploratory interactions. [Observer protocol](../bags-bd/observer.md) · [Joined rows](condition-join.tsv) · [Reproduce the tables](tabulate.py)
