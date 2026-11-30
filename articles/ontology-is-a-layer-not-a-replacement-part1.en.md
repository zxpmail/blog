---
title: "An Ontology Is Not a Lakehouse Replacement (Part 1): Layers, Contracts, and the First Two Mountains"
published: false
tags: architecture, ontology, data, ai
series: "Ontology Is a Layer, Not a Replacement"
---

*Subtitle: A construction blueprint for people who actually have to build — what an ontology is and isn't, and why entity resolution and permissions are the dirty work that comes first.*

> **Reading guide:** This essay is split into two parts with continuous section numbering (Part 1: sections 1–4, Part 2: sections 5–11). Part 1 covers the foundation: layering, contracts, entity resolution, permissions, and the state classification of the semantic layer. Part 2 covers the landing: Logic evaluation, AI guardrails, the write-back channel, staged rollout, org design, boundary conditions, and success criteria. Cross-references use the full-document numbering with "Part 1 / Part 2" markers.

## Opening: A Recurring Failure Pattern

First, a scenario that keeps reappearing across industries, wearing different skins:

A team spends three months building an object graph. Customers, orders, suppliers, and tickets all become Objects. The relationship visualization is gorgeous; the natural-language querying demo is stunning. The business applauds — and then asks: "So can I click a button right now and freeze this transaction?"

The answer is no. Because the core system has no external freeze API. Only a nightly batch file.

The project retreats into an "auxiliary query tool." Six months later, nobody uses it.

The failure wasn't in the architecture. It was in the **order of implementation**. Most discussions of "business ontologies" tuck the three hardest things — entity resolution, permission propagation, and the write-back channel — into the corners of the architecture diagram, while putting the easiest thing to demo, object modeling, front and center.

This essay wants to tell the story the other way around.

## 1. Get the Layers Straight First: There Is No "Lakehouse vs. Ontology" Route War — In the Physical Layer

In recent discussions around "Ontology Native," one school of thought holds that the lakehouse crowd using SQL extensions, graph views, and catalog mappings to "patch in" business objects is a technology-centric detour; the real endgame is rebuilding the foundation business-first.

This opposition is fake **at the physical layer**. An ontology is a layer, not a replacement for one.

Every ontology ultimately lands on physical storage. Behind object types are datasets; behind links are indexes or a graph store; what CDC extracts is table changes. You cannot talk about ontologies detached from storage, any more than you can talk about microservices detached from TCP.

But at the **governance layer**, the disagreement is real, and it shouldn't be smoothed over with "it's all just layers": if the authority over semantic definitions genuinely moves to the business side, with changes initiated by the business, the storage layer can regress from "definer of the schema" to "a set of projections orbiting the semantic layer" — that changes the data platform team's responsibilities, change processes, and organizational clout. Those are real consequences, not semantics.

So the only disagreement worth debating is: **where does the authority over semantic definitions sit, who initiates changes, and what do they cost.**

- Table structure changes, the ontology follows automatically → technology-driven
- Business definitions change, forcing data ingestion and mapping rework → business-driven

*That* is a debatable question. "Is it SQL or not" is not.

### Why Now: Agents Need an Enterprise Semantic API

One implicit question deserves to be raised explicitly: semantic layers and object models have been done before — in the MDM and data warehouse eras. Why is it worth doing again today?

Because the consumer changed. The old semantic models served human analysts — people who could read tables, tolerate slow queries, and assemble their own context. The semantic layer was a nice-to-have. Today, a growing share of first-class consumption comes from AI Agents: they need a machine-readable, permission-aware, readable-and-writable enterprise semantic API to make decisions and initiate actions. Natural-language querying, referencing Logic by rule ID and version, initiating Actions with an audit chain — these capabilities didn't exist before LLMs, or were too expensive to popularize; their marginal cost has now collapsed. The ROI of the semantic layer flips from "worth doing" to "necessary," because its consumption is no longer bounded by human reading speed.

This is also the logic behind the applicability criteria in section 10 (Part 2): in scenarios with cross-system, high-frequency, fast-changing decisions, agent capacity amplifies the marginal returns of the semantic layer by an order of magnitude. Conversely, in low-frequency scenarios AI adds little, and the ontology's math still doesn't work — the three mountains remain worth climbing only for high-frequency decisions.

### Proposed Layering and Contracts

| Layer | Responsibility | Authority | Typical change cycle |
|---|---|---|---|
| Storage | Lakehouse / graph store / cache; physical organization and query performance | Data platform team | Weeks–months |
| Semantic | Objects / Links; definitions of business entities and relationships | Business + modeling team, co-managed | Days–weeks |
| Decision | Logic: rules, policies, models | Business rule owner | Hours–days |
| Execution | Actions: business operations with permissions and side effects | Business system owner | Weeks–months |

**Contracts between layers matter more than designs within layers.** Specifically:

- What the semantic layer needs from storage is "stable entity identifiers + a stream of change events" — not "a particular table"
- What the decision layer needs from the semantic layer is "object snapshots with time semantics" — not "the latest row"
- What the execution layer needs from core systems is "idempotent interfaces that support conditional writes" — this one usually can't be had; Part 2, section 7, deals with it separately

Write the contracts down clearly, and the lakehouse camp and the business camp stop fighting: the former delivers the lower-layer SLAs, the latter defines the upper-layer semantics.

## 2. The First Mountain: Entity Resolution. Without Aligned IDs, There Are No Objects

This is the first obstacle of an ontology project — not the third.

The same customer is `CUST_001` in the CRM, `10023884` in the core system, a phone number in the ticketing system, and a national ID on the risk blacklist. You say you want to build a "Customer" object — answer first: which one of those is it?

This isn't a modeling problem. It's a data engineering problem, and the dirty work has to happen up front.

### Three Things You Must Deliver

1. **An identifier crosswalk**: source-system ID ↔ global entity ID, many-to-many, with source, confidence, and effective time
2. **Matching strategy and thresholds**: strong identifiers (ID numbers, unified social credit codes) first; weak identifiers (name + address + phone) scored, with configurable thresholds
3. **A human adjudication queue**: low-confidence matches must not auto-merge; they enter a queue for business confirmation. Merges must be splittable, and splits must be traceable to the downstream effects they already caused

### Questions to Settle Early

- **The cost of a wrong merge is asymmetric.** Merging two customers into one can cause credit limits to bleed across accounts and privacy leaks; splitting one customer into two merely gives an incomplete view. Bias thresholds conservative — prefer under-merging.
- **Entities have time.** Companies rename, merge, split. Is "the same legal entity" the same Object at different points in time? If your business involves historical tracing (risk, audit), you need dual time axes (business valid time + system record time).
- **Don't wait for MDM to finish first.** Waiting for master data governance to complete before building an ontology means never starting. The pragmatic move: resolve entities only within the scope one decision scenario needs — cap it at 3–5 core entity types, and don't create Objects for the rest yet.

### How to Operate It After Launch (This Is Where Most Projects Rot)

Entity resolution is not a one-off project; it's a continuously running mechanism. Launch day is when drift begins: source-system entry conventions change, new channels come online, people move — all of it degrades match precision slowly, and it doesn't alert on its own. Watch at least two metrics, and fold them into the tiered SLAs of section 11 (Part 2):

- **Match quality drift**: sample adjudication results weekly; monitor the precision curve of automatic merges. A drop past baseline triggers a strategy review — not a silent threshold tweak. What baseline is right is an empirical value; calibrate it against the business's tolerance for wrong merges, and don't copy someone else's constant
- **Adjudication queue throughput SLA**: a backing-up queue means the business-side confirmation mechanism is failing; lagging merges propagate into stale object views. Queue depth and dwell time need alert thresholds

The test: if the team can't answer "where does the Customer object's global ID come from, how do you roll back a wrong merge, and who watches match quality after launch," then ontology modeling hasn't started — no matter how pretty the graph looks.

## 3. The Second Mountain: Permissions. The Veto Condition in Finance

The object graph inherently does something dangerous: it connects data that used to be isolated by system boundaries.

A loan officer used to be unable to see a customer's deposit details — that was another system. Now you've created a `Customer —holds→ Account` link in the ontology, and the permission has leaked.

### Six Things You Must Solve

#### 1. Permissions propagate from source systems; they are not rebuilt in the ontology layer

Row-level/column-level permissions, data classifications, and masking rules from source systems must enter the ontology layer together with the data, and be checked **hop by hop** during graph traversal. Checking only at the entrance isn't enough — multi-hop queries bypass it.

Honesty requires admitting: **hop-by-hop checking is a dual performance-and-correctness problem, on par with entity resolution in engineering difficulty.** The workable combination is to split by granularity: **entity-level pre-pruning** — precompute, from the merged access-control table, "which entities can this initiator reach," and prune unreachable subgraphs right at the traversal starting points. This can be done outside the graph engine, without depending on its capabilities. **Attribute/link-level checks at traversal time** — pruning only guarantees "you can meet this entity"; once you've met it, which attributes are masked and which links are visible is filtered item by item during expansion. Most graph engines don't support this natively; you implement it in the query gateway or application layer. Permission policy updates don't chase real-time; they follow permission-change events (daily sync is enough for most scenarios), but the audit trail must record "which policy version was in effect at query time." Budget this section as a mountain, not as a line of configuration.

#### 2. Relationships themselves are sensitive information

The link "A guarantees B's loan" may be more sensitive than any attribute of A or B individually. Links need their own permission model — almost every solution misses this.

#### 3. Inferred links: a new problem unique to the ontology + AI combination

A risk model infers "A and B may share the same beneficial owner" — this link is not a fact in any source system; it's an artifact of an algorithm. It forces three questions:

- **Who owns it**: the authority of an inferred link lives in the model/rule that produced it; there is no counterpart in source systems, and recomputation updates it
- **Whose permission**: inferred links are usually more sensitive than factual ones (association implies suspicion). Default them one notch tighter than factual links, and require independent approval for disclosure
- **How confidence enters decisions**: a `confidence=0.7` association cannot enjoy the same decision treatment as a registered guarantee. The Logic layer must distinguish factual vs. inferred links when referencing them; inferred links triggering high-risk actions must force a human in the loop
- **Recomputation cadence**: after a model iteration, are old inferences invalidated wholesale or coexisting with versions? Scenarios involving historical tracing require versioned coexistence — old and new inferences are both "the judgment at the time"; invalidate the old one, and you can no longer reproduce "why this transaction was blocked then." For non-tracing scenarios, full overwrite is fine, but it must leave a diff report — otherwise a silent model upgrade quietly rewrites the entire relationship graph

#### 4. Permission ownership of ontology-private state

As section 4 will cover: the ontology layer inevitably produces state with no home in any core system (manual annotations, approval opinions, agent conclusions). These attributes' permission policies have no source system to propagate from; they must be defined natively in the ontology layer — named in the attribute-level ownership table by the Data Owner, not left as the platform team's default. When a piece of data is simultaneously governed by "propagated source permissions" and "native ontology permissions," take the intersection, never the union. In implementation terms, "intersection" is not "evaluate both policies per hop and merge" — that's slow (double evaluation per hop) and leaks at granularity mismatches (source systems are row/column-level; native ontology policies are attribute/link-level — the dimensions don't even align). The correct approach: merge the two policies into one stricter access-control table before projection write, run precomputed pruning against the merged policy, and do a single check at traversal time.

#### 5. The agent's identity problem

When an AI Agent invokes an Action, whose identity does it use?

- ❌ Service account (superuser) — no audit attribution; when something goes wrong, no one can explain it
- ✅ Delegated authorization (on-behalf-of): the Agent carries the initiator's identity and authorization scope; its permissions are a subset of the initiator's and can be narrowed independently

High-risk Actions additionally require: explicit human confirmation, with tamper-evident confirmation records.

#### 6. The object of audit is the decision, not the query

You must be able to answer: "On March 5, 2024, why was this transaction frozen?" — which requires retaining: the object snapshot version at the time, the rule version that fired, the agent's reasoning chain, the executor's identity, the approval record. This requires the ontology layer to keep historical state, not just current values.

If this section can't be delivered, nothing before it goes live in a heavily regulated industry. Its priority is higher than Actions.

## 4. The Semantic Layer: A Table Change ≠ a Business Event

This is the hardest technical argument for "business-centric" — far stronger than "DBAs can't read it."

One business event, "order cancelled," might look like this in the database:

```text
orders.status         UPDATE  (1 row)
order_items.status    UPDATE  (7 rows)
inventory.reserved    UPDATE  (7 rows)
payment.refund_status INSERT  (1 row)
audit_log             INSERT  (1 row)
```

CDC gives you 17 row changes, not 1 business event. Semantic reconstruction must happen in between:

- **Event boundary detection**: aggregate row changes into events via transaction ID / business order number / time window
- **Event semantic naming**: `OrderCancelled`, not `orders_update`
- **Causal chain retention**: the cancellation reason (customer-initiated / out of stock / risk interception) may be just a status code in the DB; business rules must translate it into links

Three design points for Objects and Links that people keep getting wrong:

| Point | Common mistake | Correct approach |
|---|---|---|
| Objects have lifecycles | Building Objects as mirrors of tables | Explicit state machines; state transitions are events, not fields |
| Links have semantics and time | Treating foreign keys as links | Links carry type, direction, validity period, confidence, source |
| Attributes have ownership | Assuming the core system is always the source of truth | Partition the source of truth per attribute (below) |

### Unifying "Who Is Authoritative" with Three State Categories: Authoritative / Projected / Ontology-Private

Saying "the core system is always the SoT" across the board is wrong; so is saying "the ontology only writes intents, never state." Split state into three categories, and the tension between this section and section 6 (Part 2) dissolves:

1. **Authoritative state**: exists only in source systems (`orders.status`, `Customer.credit_limit`). Any write by the ontology layer is a double write — forbidden. The ontology's value for it is a projection, updated by events.
2. **Projected state**: materialized copies inside the ontology for query performance; rebuildable at any time from authoritative state + the event stream. If lost, rebuild; never a transaction participant.
3. **Ontology-private state**: state with no home in core systems (manual annotations, decision rationale, agent conclusions, approval opinions, ticket flow). The ontology layer *is* its source of truth. The Intent of section 6 (Part 2) belongs here too — the ontology layer writing intents was never "not writing state"; it is "only writing state it owns."

Falling out to the attribute-level ownership table:

```text
Customer.credit_limit       → core credit system (ontology read-only, projected)
Customer.risk_tag           → risk system (ontology read-only, projected)
Customer.manual_review_note → ontology layer (ontology-authoritative, private)
Customer.esg_rating         → external source (read-only, with source and freshness)
Intent.action_1024.status   → ontology layer (ontology-authoritative, private)
```

The process of writing this table *is* the process of business–IT alignment. It's worth more than any architecture diagram.

## Part 1 Wrap-Up: That's the Foundation — But the Value Isn't There

What Part 1 did is dirty work: get the layers and contracts straight (1), align the IDs (2), control the permissions (3), classify the states (4). Not one of these four is glamorous; none of them show up in a demo — but if any one is shaky, everything above it is a castle in the air.

And the ontology's value lies precisely not in the foundation, but in what happens on top of it: how Logic is evaluated rather than merely configured, where AI sits within which guardrails, how the write-back channel lands in a reality without APIs, how irreversible actions roll out gradually — and, most fundamentally, when you shouldn't build an ontology at all.

That's Part 2.
