# 16 — Change Request Process

| | |
|---|---|
| **Document** | Change Request Process |
| **Project** | Roadscene Analyser *(working title)* |
| **Version** | 0.1 — Draft |
| **Date** | 2026-12-13 |
| **Owner** | Kumbirai Shonhiwa |
| **Status** | Draft for review |

### Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-13 | K. Shonhiwa | Initial draft |

---

## 1. Purpose

Defines how changes to scope are proposed, assessed, decided and recorded — so that scope moves deliberately rather than by accumulation.

## 2. What counts as a change

A change request is required for anything that:

- Adds an item to [`04-scope-document.md`](04-scope-document.md) §2, or removes one from §3
- Alters a **Must** requirement in [`02`](02-business-requirements.md) or [`03`](03-product-requirements.md)
- Alters an acceptance criterion in [`13`](13-acceptance-criteria.md)
- Changes the stack, architecture or a key technology decision
- Changes a deliverable, milestone or price in [`15`](15-statement-of-work.md)
- Introduces a dependency with a restrictive licence

### Not a change request

- Implementation detail within an agreed requirement
- Bug fixes
- Answering a recorded open question **in a way consistent with the documents** — these are logged in the relevant document's changelog, not raised as changes
- Clarifying wording that does not alter meaning

### The judgement call

If answering an open question changes what gets built or how long it takes, it is a change request regardless of its label. The test is effect, not form.

## 3. Roles

| Role | Responsibility |
|---|---|
| Requester | Anyone — raises the request |
| Assessor | Supplier — assesses impact on scope, effort, risk and other documents |
| Approver | Client decision-maker *(TBD — OQ-02-A)*; the project owner where not a commercial engagement |

## 4. Process

```
raise ──▶ log ──▶ assess ──▶ decide ──┬─▶ approved ──▶ implement ──▶ close
                                      ├─▶ rejected ──▶ close
                                      └─▶ deferred ──▶ backlog
```

| Step | Action | Owner |
|---|---|---|
| 1. Raise | Complete the form in §6 | Requester |
| 2. Log | Record in the register (§7) with a `CR-nnn` number and status `Raised` | Supplier |
| 3. Assess | Impact on scope, effort, cost, risk, timeline and affected documents; recommend | Supplier |
| 4. Decide | Approve, reject or defer, with a reason | Approver |
| 5. Implement | Update affected documents **and** their `.claude/context/` files, then build | Supplier |
| 6. Close | Mark closed; record the version in which it landed | Supplier |

Work on an approved change does not begin until step 5's document updates are made. The documents are the specification; building first and documenting later is how the two diverge.

## 5. Assessment criteria

| Dimension | Question |
|---|---|
| Scope | What is added or removed? |
| Effort | Which phase absorbs it, and how much? |
| Cost | Does it change price or running cost? |
| Timeline | Does it move a milestone? Is it on the critical path? |
| Risk | What new risk does it introduce or remove? |
| Technical | Does it conflict with an architectural decision? |
| Model | Does it require a retrain, new data, or a new class? |
| Licensing | Does it introduce a restrictive dependency? |
| Documents | Which documents and context files must change? |

### 5.1 Changes with outsized cost

Three categories are routinely underestimated. Assessment must treat them as major until proven otherwise:

| Change | Why it is expensive |
|---|---|
| **Adding a class** | Requires labelled tracklets, a retrain, re-evaluation and new UI copy. The current training set has 7 Trucks and 9 Cyclists — a sixth class would start from a worse position than either |
| **Real-time or streaming** | Structurally incompatible with a bidirectional model classifying a completed window. It is a different architecture, not a setting |
| **Swapping the detector to YOLO** | AGPL-3.0 network copyleft would oblige source disclosure for a hosted service. A licensing decision, not a technical one |

## 6. Change request form

```
CR Number:        CR-nnn
Date raised:
Raised by:
Title:

Description
  What change is requested?

Justification
  Why is it needed? What happens if it is not made?

--- Assessment (Supplier) ---
Scope impact:
Effort estimate:
Cost impact:
Timeline impact:
Risk impact:
Model impact:        retrain required? new data? new class?
Licensing impact:
Documents affected:
Context files affected:
Alternatives considered:
Recommendation:      approve / reject / defer, with reason

--- Decision (Approver) ---
Decision:
Date:
Decided by:
Conditions:
```

## 7. Change register

| CR | Date | Title | Status | Impact | Decided | Landed in |
|---|---|---|---|---|---|---|
| — | — | *No change requests raised* | — | — | — | — |

Status values: `Raised` · `Under assessment` · `Approved` · `Rejected` · `Deferred` · `Implemented` · `Closed`.

## 8. Emergency changes

A change needed to address a security vulnerability or a data-loss risk may be implemented immediately and documented retrospectively **within one working day**. This applies only to security and data integrity. It is not a route around the process for a change someone is in a hurry about.

## 9. Document versioning

Every approved change increments the version of each affected document and adds a changelog row naming the CR number. Context files are updated in the same commit, so the operating instructions never describe a product that was changed out from under them.

## 10. Relationship to open questions

Each document carries an open-questions table. Answering one is **not** a change request if the answer is consistent with what is already written. It becomes one if the answer alters scope, effort or an acceptance criterion.

Open questions are tracked in their own documents; the blocking ones are consolidated in [`14-project-plan.md`](14-project-plan.md) §6.

---

**Previous:** [`15-statement-of-work.md`](15-statement-of-work.md) · **Next:** [`17-deployment-plan.md`](17-deployment-plan.md)
