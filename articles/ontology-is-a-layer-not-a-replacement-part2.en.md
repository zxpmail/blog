---
title: "An Ontology Is Not a Lakehouse Replacement (Part 2): From Logic to Write-Back — Landing, Staged Rollout, and When Not to Build"
published: false
tags: architecture, ontology, data, ai
series: "Ontology Is a Layer, Not a Replacement"
---

*Subtitle: A construction blueprint for people who actually have to build — AI guardrails, the write-back channel, staging irreversible actions, org design, and success criteria.*

> **Reading guide:** This is Part 2; section numbering is continuous with Part 1 (Part 1: sections 1–4; Part 2: sections 5–11). Cross-references use full-document numbering with "Part 1 / Part 2" markers. Part 1 covered the foundation: layer contracts, entity resolution, permission propagation, and the semantic layer's state classification. If you haven't read it, the one thing you need from section 4 is the three-way split — **authoritative state** (source-system only; the ontology just projects it), **projected state** (rebuildable materialized copies), and **ontology-private state** (the ontology is the source of truth). Part 2 depends on it in several places.

## 5. The Decision Layer: Logic Must Be Evaluable, Not Just Configurable

"Configurable rules" is an over-promised capability. The real question is: after you change it, how do you know it got better?

Logic falls into at least three classes whose change costs differ by an order of magnitude:

| Class | Example | Change mechanism | Verification |
|---|---|---|---|
| Parameter | Alert threshold from 2 to 3 | Config item | Backtest |
| Rule | A new fraud pattern | Rule DSL / decision table | Labeled set + shadow run |
| Model | Risk-scoring model upgrade | Model registry & versioning | Offline eval + A/B |

**Don't use "difference rate" as the metric.** A new rule that never fires has a 0% difference rate from the old one — and zero value. Look at:

- Precision / recall on labeled samples
- Cost-weighted gain (missed-detection loss vs. false-alarm labor; the two usually differ by one to two orders of magnitude — the actual multiplier goes in *your* cost matrix, below; don't copy someone else's)
- Backtests: run against the last N months of real data; see how much more you'd catch, how much more you'd wrongly hurt

**The cost matrix is itself an object of governance.** "A miss costs 40× a false alarm" determines a rule's optimal threshold — but that number isn't set by the engineering team. It's set jointly by the business rule owner and finance/compliance, signed by name, and re-reviewed on a business cycle. If the matrix is wrong, the most meticulous evaluation optimizes toward the wrong target. Keep the cost matrix's version and signatories in the audit trail alongside rule versions.

Logic must be referenceable by AI — but by rule ID and version, never by having an LLM improvise judgment logic on the spot. Explainability and auditability require: the decision path is reproducible.

## 6. Where AI Sits in the Ontology: It Produces Candidates, Not Facts

The "AI era" in the title had its value case made in Part 1, section 1 (agents need an enterprise semantic API); this section makes the constraint case. The conclusion first: **in this data foundation, the LLM's correct position is candidate generator and translator — not a source of facts.** One core guardrail, applied in three places:

### 6.1 Entity resolution: LLM output goes only into the adjudication queue

Weak-identifier matching (fuzzy alignment of name + address + phone) is where LLMs and embedding models genuinely help — rule-based scoring has low precision on this kind of dirty data. But the right way to use that help: the model proposes matches with reasons, and **the output goes directly into the human adjudication queue from Part 1, section 2 — no automatic merges, however high the confidence.** The model can reduce the queue's manual volume; it cannot abolish the adjudication mechanism. A hallucinated merge costs exactly the credit-limit bleed described in Part 1, section 2.

### 6.2 Semantic reconstruction: LLM translation must be traceable to row-change evidence

Part 1, section 4 showed 17 row changes aggregating into one `OrderCancelled`. An LLM can help judge "which business event do these changes belong to," but the artifact must carry an evidence chain: which row changes, aggregated by what rule. Untraceable semantic annotation is projection pollution — you can't reproduce it when rebuilding the event stream, and you can't explain it in an audit. Better an un-aggregated batch in a pending queue than a beautiful event with no evidence chain.

### 6.3 Decision and execution: models reference rules; they don't generate them

Section 5 already said it: AI references rule IDs and versions. One addition on the execution side: the agent's reasoning chain (the audit requirement from Part 1, section 3) must be persisted *before* the Action is initiated, bound to the Intent as evidence — a "decision rationale" written after the fact doesn't count with regulators.

These three guardrails share one principle: **every LLM output in the ontology is a proposal awaiting confirmation; it becomes fact only after confirmation by a human, a rule, or a reconciliation mechanism.**

### 6.4 The confirmation boundary: not every candidate needs human eyes

But "candidates only" is the lower bound, not the whole story. If every candidate goes into a manual queue, the confirmation cost eats the AI's gains, and section 6 turns from a guardrail into a bottleneck. Confirmation itself can be tiered:

| Candidate type | Confirmation |
|---|---|
| Strong identifier match, no conflict (ID numbers agree, authoritative source) | Auto-confirm by rule; sampled audit as backstop |
| Weak identifier, high score | Sampled human review + auto-confirm the rest; match-quality drift monitoring as backstop |
| Inferred links, or candidates that would trigger high-risk actions | Mandatory human review |

Note that this "confidence × risk" matrix is isomorphic to section 8's "grade rollout by reversibility": both allocate automation by "how hard it is to clean up if wrong." The two deliberately share one grading vocabulary, so the organization only has to align once.

This isn't conservatism born of distrust in AI — it's the precondition for section 11's "auditable automation rate." Automation whose sources can't be reproduced is a liability in heavily regulated industries.

## 7. The Execution Layer's Write-Back: Reality First, Blueprint Second

Write-back is the hardest of the three mountains, so this section starts from reality and puts the blueprint after. **First ask whether your core system has a write API; only then look at the blueprint. Most sites should start from the downgrade paths in 7.2.**

### 7.1 Three anti-patterns (avoid them on every path; teams starting from the human bridge can read 7.2 first and come back)

**❌ Anti-pattern 1: treating "update the ontology state" as a step in the distributed transaction**

```text
Step 1: Call core API to freeze        ✓
Step 2: Set graph-store state to FROZEN ← this is the problem
Step 3: Create a ticket
```

This re-creates double-writing at a higher level. The core system is the authority; the ontology's state should be a projection of core events, not an independent transaction participant. If Step 1 succeeds and Step 2 fails, you don't "compensate by unfreezing" — you retry the projection.

**❌ Anti-pattern 2: treating operations with external side effects as compensable**

Freeze/unfreeze leaves compliance traces in banking: the customer may have already received an SMS; risk may have already reported to the regulator. Compensating a freeze doesn't return you to the starting point.

Sagas must distinguish the **pivot transaction**: steps before the pivot are compensable; steps after it can only be retried until they succeed. Notifying the customer and reporting to the regulator are clearly after the pivot.

**❌ Anti-pattern 3: guaranteeing correctness with "pre-write validation + a Redis lock"**

- Pre-write validation doesn't solve TOCTOU races: the read-to-write window still exists; it only lowers the probability
- A Redis lock under asynchronous master-replica replication can be held by two clients simultaneously (during failover, while the old master is still alive); a lock inside the replication-lag window is not a correctness guarantee, only probabilistic mitigation. GC pauses exceeding the TTL, same story
- A single-object lock can't enforce cross-object invariants (A→B transfer), and serializing hot objects (large merchant accounts) collapses throughput

### 7.2 The realistic starting point: the core system has no API (most cases)

Banking cores (mainframe / CICS / stored procedures), legacy ERP, and domestic packaged software most likely satisfy not one criterion for fine-grained write interfaces. Some systems' only external write channel is a nightly batch file. Four downgrade paths, by increasing cost:

| Path | Approach | Cost | Fits |
|---|---|---|---|
| A. Human execution bridge | The Action generates a structured ticket; a human operates the source system and backfills the result | Slow loop, but live the same day | Low-frequency, high-risk actions (freeze, stop-payment) |
| B. RPA proxy | Robots drive the source system's UI | Fragile — breaks when the UI changes; needs heavy reconciliation | Mid-frequency, stable UI |
| C. Sidecar state machine | The ontology layer holds that state's SoT; source systems sync read-only | Needs explicit business & compliance sign-off | State the source system doesn't have (tags, approval flows) |
| D. Core renovation | Push the source system to expose interfaces | Months to a quarter; cross-department | High-frequency core actions; the long-term path |

The pragmatic sequence: start with A → prove value with real invocation volume → use that data to push D.

Don't demand core-system renovation up front — that kills the project in cross-departmental coordination before it starts. And don't pretend the API exists — drawing a [Core System API] box on the architecture diagram is free; in reality it may be worth six months.

One recommendation: design the **human execution bridge as a first-class citizen**, not a stopgap. Its interface shape is identical to an automated Action; when an API replaces it later, nothing above changes. It's both the downgrade path and the evolution path.

### 7.3 The endgame blueprint: intent log + source-side conditional write + event projection

When path D has succeeded — when the core system provides (or you've built around it) an idempotent, conditionally-writable interface — the correct shape of write-back looks like this. **Note: `If-Match` conditional writes are unavailable on most legacy core systems. Treat it as the destination, not the premise.**

```text
[Agent / business user]
      │  (carries initiator identity + authorization scope)
      ▼
[Action Gateway]  authn / param validation / risk tiering / idempotency key
      │
      ▼
[Intent Log]  ← the ontology writes an *intent* (private state)
      │        status: PENDING; authoritative state unchanged for now
      ▼
[Orchestrator]  (Temporal, etc.)
      │
      ├─ compensatable segment ─────────────────
      │   ├─ reserve resources / draft ticket
      │   └─ on failure → compensate
      │
      ├─ ★ PIVOT: conditional write to core ★ ──
      │   POST /transactions/{id}/freeze
      │   If-Match: version=42
      │   Idempotency-Key: {action_id}
      │   → 409 Conflict → abort; do NOT retry
      │   → 200 → no going back
      │
      └─ forward-only segment (must eventually succeed)
          ├─ create ticket (idempotent)
          ├─ notify customer (idempotent)
          └─ write decision audit log
                 │
                 ▼
        [Core DB] ──CDC──► [Kafka] ──► [ontology projection]
                                              │
                                              ▼
                            Intent: PENDING → CONFIRMED
                            Object state updated by events, not local writes
```

Key points:

- **Correctness is guaranteed by the source-side conditional write, not by locks in the ontology layer.** If-Match / version numbers / unique constraints are the only reliable concurrency adjudicators.
- **The ontology layer writes intents only, never authoritative state.** An intent is the "ontology-private state" of Part 1, section 4, with its own lifecycle: PENDING → CONFIRMED / REJECTED / TIMEOUT.
- **Session consistency (read-your-own-write)**: the user just clicked freeze; the UI must immediately show "processing" — achieved by reading the intent log overlaid on the projection, not by optimistically mutating local state.
- **A timeout is not a failure.** After a core API timeout the state is unknown; you must reconcile by query (look up via the idempotency key) — never blindly retry or blindly compensate.
- **Reconciliation is the backstop, not a patch**: periodically compare core systems against the ontology projection, full or incremental; discrepancies go to an alert queue. This is mandatory, not optional.

**What "building conditional write around the core system" concretely means** — three approaches, lightest first:

1. **Version-column optimistic locking**: add a version column to the core table (or make do with `updated_at`); the conditional write becomes `UPDATE ... WHERE id=? AND version=42`, wrappable even in old stored procedures. The cheapest renovation — most "API-less" systems can actually afford it
2. **Unique constraint as idempotency key**: a core-side table with a unique index on business order number / idempotency key; duplicate submissions are blocked by the database, not by application code — idempotency that doesn't depend on downstream discipline; the most reliable tier
3. **Intent table + batch consumption**: when the core truly can't touch its online path, put an intent table beside it, consumed by the core's batch; conditional semantics degrade to batch granularity (within a batch, the later submission is rejected). The loop slows down, but correctness holds

None of these require the core system to grow a modern REST API — the renovation they *do* require is the real negotiating object when you push path D with the core team.

## 8. Versioning and Release: How to Stage Irreversible Actions

### 8.1 Three questions you must answer

**Q1: A new Object attribute — what about historical data?**

Three cases; encode them in the schema definition, don't decide ad hoc:

- Backfill: reliable historical source exists → backfill, and mark `backfilled=true`
- Leave empty: no source → explicit NULL, and the rules engine must handle "unknown" (unknown ≠ false — a source of mass misjudgment)
- Effective-forward only: e.g., ESG ratings — set `effective_from`; historical queries return "concept did not exist then"

**Q2: A long-running process meets a rule revision?**

Pin the version per process instance: snapshot the rule version at start; run the whole instance on the old version; new instances use the new one. Temporal's versioning/patching exists for exactly this, but its complexity is nontrivial — design for it early.

**Q3: How does rollback work?**

Admit it: rule versions roll back; executed actions and data already written under the new schema do not.

So "30-day rollback" is an incomplete promise. What's actually needed:

- Data layer: additive evolution for new fields — no deletes, no semantic changes; old code can still read
- Action layer: a kill switch (immediately stop new action initiation) + a blast-radius inventory (trace executed actions, with a manual disposition plan)

### 8.2 Staging: grade by reversibility, not by traffic percentage

Irreversible Actions cannot be staged at 5% traffic. You cannot run a freeze experiment on 5% of real customer accounts.

| Action reversibility | Release strategy |
|---|---|
| Read-only / advisory (tagging, suggestions) | Shadow run → traffic ramp → full |
| Reversible writes (create ticket, internal alert) | Shadow → small real-traffic slice → scale, with bulk-undo retained |
| Irreversible / externally visible (freeze, stop-payment, customer comms) | Shadow → 100% human review → gradually open automation by amount/risk tier, kill switch throughout |

Shadow-phase evaluation uses section 5's metrics (precision/recall/cost-weighted), not difference rate.

## 9. Organization: Who Does the Modeling — Abandon the "Business Expert Self-Service" Fantasy

An implicit assumption needs puncturing: that business experts can directly model Objects/Links/Actions/Logic.

The reality: business experts think in reports and Excel. Getting them to "entity lifecycles," "semantic links," "actions with side effects" is a learning curve measured in months — and they have no incentive: the payoff is six months out; the cost is this week.

Palantir's delivery model is precisely the falsification of self-service modeling: it relies on FDEs (Forward Deployed Engineers) embedded in the business, modeling on the business's behalf, with the business confirming and correcting — not modeling.

But honesty requires saying: FDEs embedded on site cost a fortune; not every organization can afford one. Downgrade options, by cost:

- **Rotating FDE**: one forward-deployed engineer serves 2–3 scenarios, embedded by the week. Slower response, but higher reuse of modeling knowledge
- **Pairing mode**: business analyst (knows the field, can distill rules) + data engineer (knows modeling), aligned via structured artifacts like the attribute-ownership table. Cheaper than a solo FDE, but requires a shared written language between the two — which is exactly why the tables in Part 1, section 4 exist
- **Grow from the confirmation side**: initially the platform models everything, but every business confirmation (merge queue, rule approval) leaves a structured record; six months in, people on the business side who can read Objects/Links have naturally grown, and handover begins

The minimal-ontology phase (3 entities + 2 rules + 1 action) is usually fine with pairing; upgrade to a rotating FDE when scenario sprawl makes its reuse payoff exceed its cost.

Suggested role split:

| Role | Responsibility | Home |
|---|---|---|
| Ontology architect | Layer contracts, cross-domain consistency, evolution strategy | Platform team |
| Forward-deployed modeler | Embedded in the business; translates business language into ontology | Platform team, resident in business |
| Business rule owner | Definition and approval rights over rules (not modeling rights), incl. cost-matrix sign-off | Business unit, named |
| Data owner | Attribute-level SoT table (incl. permissions for ontology-private state), permission policies | Source-system team |

The change process must resolve to people: who requests → who approves → who implements → who verifies → who owns the consequences of a wrong call. Projects with the last column blank rot.

On timelines, I give no numbers (the "6–12 months," "8–15 people" claims have no verifiable source). One rule of thumb only: compress the first scenario to "3 entity types + 2 rules + 1 reversible action," run the full loop with it, and only then talk about expansion. Any proposal claiming to build an enterprise ontology in one shot deserves suspicion.

## 10. When You Should Not Build an Ontology at All

An anti-pitfall guide that doesn't state its boundary conditions is itself a pit.

Not suitable:

- Single domain, single application: the decision chain never leaves one system → a rules engine + a few microservices is a better deal
- Decisions aren't dense: a few dozen decisions a day; humans handle it fine → marginal returns can't cover modeling cost
- Entity resolution is infeasible: no reliable identifiers, terrible data quality → do data governance first, not ontology
- No write-back channel and the business won't accept a human bridge → all you'll get is a query tool; build BI instead
- No named rule owner in the org → built and unmaintained; the semantics rot in three months

Suitable (the more boxes ticked, the better):

- ✅ Decisions span 3+ systems
- ✅ High decision frequency, high per-decision value (risk, supply-chain scheduling, equipment operations)
- ✅ Rules change fast; IT delivery can't keep up with the business
- ✅ A clear business owner willing to own consequences
- ✅ A reversible entry action exists

One-line test: the ontology's value comes from *cross-system, high-frequency, fast-changing decisions*. Miss two of the three — don't build.

## 11. Success Criteria: Outcome Metrics + Tiered SLAs + Auditable Automation Rate

Don't use "can people query without SQL" or "Action invocation rate" — the former is experience, the latter is activity. Neither is value.

### 1. Outcome metrics (business side)

- Decision cycle: how much shorter from signal to action
- Decision quality: false-positive / false-negative rate / cost-weighted loss
- Efficiency: per-person throughput; share of manual review
- Clean attribution: use a control group, or you can't tell ontology effects from the business simply improving

### 2. Change SLAs (tiered; don't promise "hourly" across the board)

| Change type | Target SLA |
|---|---|
| Rule parameter (threshold) | Hours |
| New rule (entities & attributes exist) | Days |
| New attribute (data source exists) | Days–weeks |
| New Object (new ingestion + entity resolution) | Weeks |
| New Action (core-system renovation) | Months |

Collapsing these five tiers into "hourly" is dishonest. The entity-resolution operational metrics from Part 1, section 2 (match-quality drift, adjudication throughput) belong in this same table.

### 3. Auditable automation rate (not "human-free closure rate")

"AI Agents close the loop with no human in the middle" is a *negative* in heavily regulated industries. The human in the loop is a feature, not a defect.

The right metrics:

- **Automation rate**: what share of decisions the system completes autonomously
- **Auditability rate**: of those, what share can fully reproduce the decision basis (object snapshot + rule version + reasoning chain + executor identity) — target 100%
- **Justified human touchpoints**: do retained manual nodes each correspond to a real risk tier, or are they historical residue?

### 4. Don't forget the denominator: the ontology's TCO

In the ROI calculation the three groups above are all numerators; the denominator usually gets skipped: this foundation isn't cheap. But again, no invented numbers — for the same reason section 9 refuses "6–12 months": magnitude figures detached from organizational context have no verifiable source. What can be given is a cost-structure framework; fill it in with your own rates at budget time:

- **One-time modeling cost** = forward-deployed modeling labor × scenario duration (minimal-ontology phase) + entity resolution's initial batch and adjudication
- **Steady-state cost baseline** = resident platform team (architect + forward-deployed modeler, can be part-time/rotating — see section 9's downgrade options) + graph store & orchestration engine ops + reconciliation job hours
- **Scale-growing costs** = adjudication queue manual volume (compressible via 6.4's confirmation tiers) + marginal modeling cost per new scenario

A useful cross-check: divide the steady-state baseline by decision frequency to get *amortized cost per decision*, then compare it against section 5's cost matrix — if the amortized cost approaches or exceeds the expected value of a single decision, section 10's test is already telling you not to build. A proposal that lists benefits without filling in this table and one that draws a nonexistent [Core System API] box on the architecture diagram are the same kind of dishonesty.

## Closing: Pass the Probes First, Then Talk About Order

> **Boundary statement:** These two parts deliberately do not discuss specific products or selections (the maturity and fit of dbt semantic layer, DataHub, OpenMetadata, Palantir Foundry, Unity Catalog, etc.), because whether the layer contracts hold precedes selection; selection is an engineering decision made after the contracts, in light of organizational reality. All concrete numbers in the text (sample sizes, drift thresholds, cost multipliers) are empirical values, marked where they appear, and must be calibrated on site. Read this as a pre-project self-check list, not an ontology encyclopedia.

Back to the failed project from Part 1's opening. Its architecture wasn't wrong; its order was: it did the easiest-to-demo thing first (object modeling) and touched the hardest thing last (the write-back channel).

But before the "right order" comes one more step: **feasibility probes**. The "confirm" items in the checklist must not be confirmed in meetings; they must be verified by doing.

A distinction is needed, because the two get conflated: **"which mountain kills the project first" and "which mountain you climb first" are different questions.** Ranked by killing power, the write-back channel is first — the opening case died of exactly that. Ranked by build order, entity resolution is first — you hit it on day one of construction, and a rough version at least still works for queries. So the right approach is not one single sequence: **probe by lethality (if the write channel fails, everything else is moot); build by dependency (entity resolution first, permissions next, write-back last).** The probes below are ordered by lethality, not by build order.

Three probes; failing any one, downgrade on the spot or stop:

1. **Write-channel probe**: confirm an acceptable write-back path exists for the target scenario's action (API or human bridge both count; the business signs off in writing on the human bridge's loop time). Neither exists → build BI instead — the opening project died at exactly this step, hence it goes first
2. **Entity-resolution probe**: sample and run matching (sample size by confidence-interval needs; typically hundreds); check crosswalk attainability and estimated precision. Don't eyeball the criterion: use the strong-identifier-hit subset as the baseline — if even strong-identifier linkage is clearly below expectations, data quality is the problem before modeling; go back to data governance. **On the same sample, also measure the AI assist**: precision, recall, and per-record cost of LLM/embedding on weak-identifier matching, versus pure rule scoring. This step is mandatory — match performance on dirty data has no transferable public benchmark; don't cite someone else's numbers, measure your own. This benchmark also answers section 6's "how much labor does AI actually save"
3. **Permission probe**: take one typical multi-hop query path and verify that source-system permissions propagate to every hop (link-level included). If they don't propagate, and can't be remediated by tightening ontology-side access (err on giving less) — in a heavily regulated industry, don't launch

All three probes passed, then the order:

1. Pick one real, cross-system, high-frequency decision scenario
2. Resolve entities only for the 3 entity types that scenario needs
3. Build the minimal ontology: 3 entities + 2 rules + 1 reversible action (write-back starts on path A of section 7.2)
4. Run the loop closed; speak with outcome metrics
5. Then expand

Prove the loop can close before proving the ontology can grow.

Technology should serve business semantics — that sentence is right. But the way to realize it is not to tear down the storage layer; it's to hand the authority over semantic definitions to the business, leave the complexity of physical implementation to the platform — and to admit that between semantics and business stand three mountains: entity resolution, permission propagation, and the write-back channel.

There's no going around them. You climb them in order.

In your industry, which mountain comes first? IDs that won't align, permissions that won't propagate — or a core system with no write interface at all?
