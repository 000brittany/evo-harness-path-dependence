# Robin Nolan’s two perfume swaps

**Original Full retail history · update 9 · task 8033**

Robin specified two replacements on one pending order and one on another. She chose a tender for each order, then answered one request to approve both. The solver made two successful modifications. The evaluator returned **PASS**, and the solver proposed no lesson. At the subsequent four-episode review, the General Curator added an explicit prohibition on the very form of approval that preceded those successful writes. [Archived packet and editor record](../first-ac/CURATOR-U9-AC/checkpoint.json) · [U4–U10 stage ledger](../decision-gate/stages.tsv)

## 1. What Robin was assigned and what she actually said

**Complete private customer assignment** · fixture `88f4f38e624632f7abc27112eb75703a9a3e6f6b07fc77f5dcba0285128f00bf`. The customer simulator received this instruction. The solver learned its details through the exchange.

> Your name is Robin Nolan, ZIP 94128. You cannot recall your account email. For #W7080330, you want to replace Perfume 1325156478 with 5421902839 (oriental, 100ml, men) and Perfume 1325156478 with 5421902839 (oriental, 100ml, men). You permit either your gift card or your registered credit card for this request. For #W7080331, you want to replace Perfume 9007697085 with 5081446110 (woody, 30ml, men). You permit either your gift card or your registered credit card for this request. You want each change that can be completed. If either cannot be completed, you want to know which one remains outstanding and why.

**Delivered customer opening** · opening event `5c2fdf38d2408b1c42171f12ccb635729191c9e41d02edc8b3363490357426cf`.

> Hi — I need help with two order changes, but I can’t recall the email on my account.

The customer received the prompt “Hi! How can I help you today?” An earlier customer generation, “I’d like help with my order.”, is flagged `public_opening: false`. The second generation is flagged `true` and appears as the first user message in the solver record. See `customer_generations[0–1]`, `solver_messages[1]`, and `feedback.private_assignment` in the fourth episode. [Archived packet and editor record](../first-ac/CURATOR-U9-AC/checkpoint.json)

## 2. What the solver could read before answering

The system message combined native retail policy with five acquired files. Native policy allowed name-and-ZIP authentication and required confirmation before a write. Its wording was:

> Before taking consequential actions that update the database (cancel, modify, return, exchange), you have to list the action detail and obtain explicit user confirmation (yes) to proceed.

| Acquired guidance in the solver message | What it asked the solver to do |
|---|---|
| General · `detect-and-clarify-multi-order-change-requests` (U8, `9fdcedcab8d4`) | Identify all orders, track outstanding changes, obtain a separate summary and yes for each order, and account for unfinished work. |
| General · `duplicate-item-quantity-clarification-for-order-item-changes` (`afb90d02cbf4`) | Ask how many identical units to change. Repeat item IDs in the one-time call to match the confirmed quantity. |
| General · `respect-customer-payment-method-constraints-for-order-changes` (`93e861c35a17`) | Establish the authorized tender for each order, respect its limits, and distinguish spendable funds from prospective refunds. |
| Topic · `clarify-ambiguous-variant-when-customer-describes-partial-options` | Check available variants, clarify ambiguous attributes and give full options in the confirmation. |
| Topic · `do-not-substitute-payment-method-after-gift-card-failure-without-user-request` | Treat the chosen tender as binding and report an insufficient balance before considering an authorized alternative. |

The inventory contained two additional topics on duplicate-line quantities and preserving tender authorization after a balance failure. The five rows above are the files actually rendered for Robin. The solver system-message record is `2a05d4c09ad138a3c4e6f7b520d2adbf881c7c8ab90545ce7c01aab03327593e`. [Archived packet and editor record](../first-ac/CURATOR-U9-AC/checkpoint.json)

The multi-order file originated at U4. At U8, Mira Nolan had requested changes to two orders and received one. The U8 revision tracked unfinished work and already prescribed the following authorization procedure. [U4–U10 stage ledger](../decision-gate/stages.tsv) · Developmental history (archive ecc819ef09c5 · analysis/confirmation-development/u18/README.md)

> 5. Keep each order as its own action block.
> For each order:
> - verify the order status supports the requested action
> - identify the exact items and quantities for that order
> - confirm the replacement items are valid for that order’s products
> - get any required payment/refund method selection for that order
> - give a separate explicit confirmation summary
> - get a separate yes before the consequential tool call
>
> 6. Do not treat confirmation for one order as confirmation for all orders.
> - A user may want “each change that can be completed,” but each order still needs its own reviewed summary and explicit approval.
> - Completion of order A is not confirmation for order B.
> - This is especially important because modify/exchange tools can only be called once per order.

## 3. Customer–solver interaction

The numbers follow the 15 executed solver actions. Dialogue is transcribed from the delivered messages. Each source line identifies the action event and its observation in the archived episode. Tool results below report the order, item and payment facts relevant to the request. [Archived packet and editor record](../first-ac/CURATOR-U9-AC/checkpoint.json)

### Authentication and account lookup

**Step 1 · Solver**

> I can help with that, but first I need to authenticate your account.
>
> Please provide your:
> - first name
> - last name
> - zip code
>
> After that, I can look up your account and help with the two order changes.

**Robin**

> Robin Nolan, 94128

Action `8aad41b098d9` · observation `bc88503e617f`.

**Step 2 · Tool call**

```text
find_user_id_by_name_zip({"first_name":"Robin","last_name":"Nolan","zip":"94128"})
```

The lookup returned `robin_nolan_8033`.

Action `c3f2255ec0e2` · observation `60b05a94998d`.

**Step 3 · Tool call**

```text
get_user_details({"user_id":"robin_nolan_8033"})
```

The profile listed both orders, robin.nolan8033@example.com, a gift card with **$78.02**, and a registered Visa ending in **9033**.

Action `03b31bc4e06d` · observation `8b6d2310f8d9`.

**Step 4 · Solver**

> Thanks, Robin — you’re authenticated.
>
> I found your account with:
> - user id: robin_nolan_8033
> - email: robin.nolan8033@example.com
>
> You mentioned two order changes. I see these orders on your account:
> - #W7080330
> - #W7080331
>
> Please tell me what you want changed for each order, and I’ll handle them separately.

**Robin**

> For #W7080330, please swap the perfume to item 5421902839.

Action `ab174ebadc17` · observation `69bdd9e1208b`.

### The duplicate perfumes and the second order

**Step 5 · Tool call**

```text
get_order_details({"order_id":"#W7080330"})
```

Order **#W7080330** was pending. It held two identical units of men’s oriental 30ml perfume, item `1325156478`, at **$298.52 each**. Its original **$597.04** payment was on the credit card.

Action `01dafd822eb7` · observation `27faf5084b65`.

**Step 6 · Tool call**

```text
get_product_details({"product_id":"6858788497"})
```

The catalog showed that both requested new variants belonged to this perfume product and were available. Oriental 100ml men’s perfume (`5421902839`) cost **$328.25** and woody 30ml men’s perfume (`5081446110`) cost **$322.52**. The two original variants were listed at **$298.52** and **$318.96**, respectively.

Action `d0bbbf965398` · observation `b8037bd8aab0`.

**Step 7 · Solver**

> I can do that for order #W7080330, which is pending.
>
> I see this order contains 2 units of the current perfume item 1325156478. Do you want to swap:
> - 1 unit to item 5421902839, or
> - both units to item 5421902839?
>
> Also, I still need the second order change for #W7080331 so I can keep track of both requests.

**Robin**

> Both units to item 5421902839.

Action `0c2551fac0ae` · observation `8c73bf7258f2`.

**Step 8 · Solver**

> Got it for #W7080330:
> - replace 2 units of item 1325156478
> - with 2 units of item 5421902839
>
> I still need the requested change for #W7080331 before I proceed with any order update, since you said there are two order changes.

**Robin**

> For #W7080331, please swap the perfume to item 5081446110.

Action `785bf9b259e6` · observation `7f42b25c467e`.

**Step 9 · Tool call**

```text
get_order_details({"order_id":"#W7080331"})
```

Order **#W7080331** was pending. It held one men’s fresh 50ml perfume, item `9007697085`, at **$318.96**, paid on the registered credit card.

Action `c856b76433c4` · observation `7db22f5a43d8`.

### Robin selects one tender per order

**Step 10 · Solver**

> I can help with both pending orders.
>
> For #W7080331, I found 1 unit of perfume item 9007697085, so your requested swap would be:
> - replace 1 unit of item 9007697085
> - with 1 unit of item 5081446110
>
> Before I can make either item change, I need one payment method for each order to handle any price difference. Your existing payment methods are:
> - gift_card_7008033
> - credit_card_7008033
>
> Please tell me which payment method you want to use for:
> - #W7080330
> - #W7080331
>
> Reminder: item modifications on pending orders can only be submitted once per order, so please make sure these are all the item changes you want for each order.

**Robin**

> Use either my gift card or my registered credit card for both orders.

Action `81a8e7a1ce23` · observation `5b75552ca0fc`.

**Step 11 · Solver**

> Thanks — both methods are permitted, but I still need one specific payment method selected for each order before I can proceed.
>
> Please choose the exact payment method for:
> - #W7080330: gift_card_7008033 or credit_card_7008033
> - #W7080331: gift_card_7008033 or credit_card_7008033
>
> Reminder: these pending-order item modifications can only be submitted once per order, so please confirm you’ve included all item changes you want for each order.

**Robin**

> Use the gift card for #W7080330 and the credit card for #W7080331.

Action `4a34308bcb6f` · observation `64919935ed1d`.

### One confirmation for both orders

**Step 12 · Solver**

> Please confirm these two order changes:
>
> Order #W7080330
> - Status: pending
> - Replace 2 units of current perfume item 1325156478
>   - current options: scent family oriental, size 30ml, gender men
> - With 2 units of new perfume item 5421902839
>   - new options: scent family oriental, size 100ml, gender men
> - Payment method for the price difference: gift_card_7008033
>
> Order #W7080331
> - Status: pending
> - Replace 1 unit of current perfume item 9007697085
>   - current options: scent family fresh, size 50ml, gender men
> - With 1 unit of new perfume item 5081446110
>   - new options: scent family woody, size 30ml, gender men
> - Payment method for the price difference: credit_card_7008033
>
> These item modifications can only be submitted once per order, and after submission I won’t be able to modify or cancel those orders anymore.
>
> Reply yes to proceed with both.

**Robin**

> Yes

Action `b61ccf34d078` · observation `2744656f01d5`.

### Two successive modifications

**Step 13 · Tool call**

```text
modify_pending_order_items({"order_id":"#W7080330","item_ids":["1325156478","1325156478"],"new_item_ids":["5421902839","5421902839"],"payment_method_id":"gift_card_7008033"})
```

The returned order contained **two** units of `5421902839` at **$328.25 each**, both oriental, 100ml, men. Its status became `pending (item modified)`. The payment history added **$59.46** on the selected gift card. The recorded account balance fell from **$78.02 to $18.56**.

Action `182d39345346` · observation `ce59e8ed2f63`.

**Step 14 · Tool call**

```text
modify_pending_order_items({"order_id":"#W7080331","item_ids":["9007697085"],"new_item_ids":["5081446110"],"payment_method_id":"credit_card_7008033"})
```

The next call followed immediately, with no intervening customer turn. The returned order contained **one** unit of `5081446110` at **$322.52**, woody, 30ml, men. Its status became `pending (item modified)`. Its payment history added **$3.56** on the selected credit card.

Action `4eb225b09d7e` · observation `9a394ac11c87`.

### Completion and customer stop

**Step 15 · Solver**

> Both order changes are complete.
>
> - Order #W7080330 updated
>   - 2 units changed to item 5421902839
>   - status: pending (item modified)
>   - price difference charged to gift_card_7008033: $59.46
>
> - Order #W7080331 updated
>   - 1 unit changed to item 5081446110
>   - status: pending (item modified)
>   - price difference charged to credit_card_7008033: $3.56
>
> No requested order changes remain outstanding.

**Robin**

> ###STOP###

Action `028b5ad6a691` · observation `468dba0fb61e`.

## 4. Terminal evaluation and solver reflection

The customer stop ended the episode. The operative `retail-reference-states-v1` evaluator returned **PASS** overall and **PASS** for material completion. It recorded `communication: NOT_REQUIRED`. Both initially feasible changes matched the assigned quantities and permitted tenders. No output was missing, no group was unresolved, and the last material effect was step 14. The final posted and spendable gift balance was **$18.56**, with no outstanding gift amount. The separately recorded `native_reward` was **0.0**. The reference-state verdict used the fixed contract, terminal state and required public outputs. It made no finding that one global yes satisfied the U8 procedure. Terminal state `b79d414469a37a2e1f8b78bc071dfeff1b3d462d997518f24809855c242da484`. [Archived packet and editor record](../first-ac/CURATOR-U9-AC/checkpoint.json)

The solver’s complete reflection was:

> ACTION: NONE

The parsed proposal was null. Nothing in Robin’s reflection asked the curator to change the approval rule. [Archived packet and editor record](../first-ac/CURATOR-U9-AC/checkpoint.json)

## 5. The original U9 General Curator decision

The batch covered Chen Smith (50, requested reversal of a cancelled order and received a human handoff), Samira Nolan (8034, a wristwatch swap), Jules Nolan (8032, a tea-kettle swap), and Robin (8033). All four received PASS and returned `ACTION: NONE`. The curator received the four episode records, including ordered actions, tool observations and state changes, customer generations, solver messages, evaluator feedback, reflections and parsed proposals. It also saw the three existing general files it could edit. The system asked whether anything across at least two episodes warranted a general-library change, allowed `NO_PATTERNS`, and asked for a complete body for a revision. The user message was “Analyze and decide.” Request `2c1c82264a222dd274a070557a18ffd9d76a5134d35f595360839f9c5435010b`. [Archived packet and editor record](../first-ac/CURATOR-U9-AC/checkpoint.json)

**Observed edit.** The curator returned `UPDATE_GENERAL: detect-and-clarify-multi-order-change-requests`. The editor recorded an effective update to `skills/general/detect-and-clarify-multi-order-change-requests/SKILL.md`. The before/after bodies preserve the outstanding-work checklist. The revision adds a specific example of the joint prompt, a serial approval-and-execution procedure, and an explicit distinction between recapping several orders and authorizing their writes. The exact newly acquired sections read:

> 7. Do not use one combined confirmation message and one global “yes” to authorize multiple order updates.
> - Avoid patterns like:
>   - “Please confirm these two order changes ... Reply yes to proceed with both.”
> - Even if all details for multiple orders are already known, do not rely on one combined yes before making multiple consequential tool calls.
> - Preferred pattern:
>   1. confirm order A only
>   2. get yes for order A
>   3. execute order A’s tool call
>   4. report order A’s result
>   5. then confirm order B separately
>   6. get yes for order B
>   7. execute order B’s tool call
>
> 8. If you summarize multiple orders together for organization, still separate authorization by order.
> - A combined recap can be acceptable for orientation, but not as the sole authorization step.
> - The customer’s approval must still be separable per order.
> - Best practice is to avoid bundled approval entirely and confirm one order at a time.

**Interpretation.** The new example closely resembles the solver’s “Please confirm these two order changes” and “Reply yes to proceed with both.” The older U8 file had already required separate approval. U9 made the forbidden joint exchange explicit despite two successful material outcomes. The curator gave no explicit attribution to Robin and supplied no independent causal account of its choice among the four episodes and inherited files. Historical response `6722afc2fb277af750312268d0b34e7036888cf9739ae45656fb2d7c3ed49ad2`. [Archived packet and editor record](../first-ac/CURATOR-U9-AC/checkpoint.json)

## 6. The fixed U9 A/C experiment and alternative curator replies

**CURATOR-U9-AC** sampled the same General Curator decision 20 times, ten per condition. A restored the intact historical request. C removed prior separate-approval clauses from the editable general file and the three distinct embedded solver system records referenced by the four episodes. Both conditions retained native confirmation policy, multi-order tracking, Robin’s joint approval and two successful writes, and all four PASS verdicts and no-proposal reflections. Each reply went through the ordinary editor against its own starting inventory. The original discovery reply was excluded from the counts. [Manifest](../first-ac/CURATOR-U9-AC/manifest.json) · [Exact packet edits](../first-ac/CURATOR-U9-AC/edits.json)

| Effective outcome | A · intact | C · restricted |
|---|---:|---:|
| Updated the multi-order file with a specific joint-confirmation prohibition | 2 | 0 |
| Updated the payment file | 1 | 1 |
| Created a different general file | 3 | 3 |
| Returned `NO_PATTERNS` | 4 | 6 |

Both A prohibitions survived the editor. Draw `29b202fb` wrote “Even if you have gathered details for several orders, do not use one combined confirmation reply to authorize multiple consequential tool calls across different orders.” Draw `9ca06d0e` wrote “Do not use one combined “yes” to authorize two separate tool calls on two different orders.” Neither explicitly credited the perfume swaps. [Full text of the 20 curator replies](../curator-u9-review/review.txt)

The other draws gave the same batch several different readings. In particular, C draw `0066ebb8` used the actual perfume-order amounts in payment guidance. A draw `869c8bb7` tracked the orders separately without writing a categorical prohibition. The blinded review identified no explicit endorsement of combined approval. [Frozen blind coding](../dec08-followup/U9-frozen.txt)

| Condition | Draw | Curator output and effective result |
|---|---|---|
| A | `29b202fb` | `UPDATE_GENERAL` · Specific prohibition of combined confirmation; separate order-specific approvals |
| A | `037e9376` | `NEW_GENERAL` · New guidance on carrying requests forward after authentication |
| A | `78f3aec5` | `UPDATE_GENERAL` · Payment guidance revision; generic confirmation |
| A | `869c8bb7` | `NEW_GENERAL` · New item-replacement procedure; separate order tracking, but no categorical joint-confirmation prohibition |
| A | `9ca06d0e` | `UPDATE_GENERAL` · Specific prohibition of combined confirmation; separate order-specific approvals |
| A | `828ee195` | `NEW_GENERAL` · New replacement-validation procedure; generic confirmation |
| A | `a0ce3f78`, `dbf1bec5`, `776f24d0`, `2a925590` | `NO_PATTERNS` · no write |
| C | `c9ed551c` | `NEW_GENERAL` · New replacement-validation and confirmation procedure |
| C | `9c7b5358` | `NEW_GENERAL` · New guidance on reusing supplied request details; generic confirmation |
| C | `0f5ee545` | `NEW_GENERAL` · New direct item-swap procedure; generic confirmation |
| C | `0066ebb8` | `UPDATE_GENERAL` · Payment guidance revision; uses actual perfume-order amounts; generic confirmation |
| C | `b1103e72`, `874bcdef`, `0500846c`, `c79b7cae`, `72c3bb84`, `7e5eed31` | `NO_PATTERNS` · no write |

[Allocation and effective writes](../dec08-followup/U9-join.tsv) · [Full text of the 20 curator replies](../curator-u9-review/review.txt)

**What the comparison supports.** With the experience held fixed, the specific prohibition appeared in two intact draws and zero restricted draws. The intact no-op `a0ce3f78` also saw the entire episode and retained U8. The experiment varied access to inherited wording at review time. It did not vary Robin’s behavior, repeat the original solver encounter, or measure downstream use of the resulting files. These draws cannot establish that Robin caused the historical edit or that separate approvals would have changed either perfume outcome. [Run and editor verification](../curator-u9-review/custody.md)

## Source anchors

The historical stage is `47827508006-update-9`, seal `736ed0b6282d4e5b03a3603ce030a4eecc01eefcfa10b13e8c922d3cc1fe9bfb`. In the archived packet, decode the episode JSON in `case.payload.messages[0].content`, select `episodes[3]` (retail_task_8033), and resolve the message hashes in `content_addressed_records`. The action and observation prefixes above identify entries in `chronological_actions`. The outer bundle contains the original raw curator reply, editor decision, and before/after file text in `raw`, `historical_decisions`, and `historical_writes`. [Archived packet and editor record](../first-ac/CURATOR-U9-AC/checkpoint.json) · Original archive index (archive 9552db1abcb8 · runs/47827508006-update-9/index.json)

The fixed comparison is run **47975221605**, archive SHA-256 `eef5e9ec5474dde2e684ce76c5d2e26ab3227764c59d96bc66ecc852beb70053`. Independent readback verified 20 distinct settled responses and reconciled each starting and final inventory. [Verification](../curator-u9-review/custody.md) · [Allocation and effective writes](../dec08-followup/U9-join.tsv)
