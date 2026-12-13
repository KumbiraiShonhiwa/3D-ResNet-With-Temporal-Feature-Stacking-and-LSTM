# 14 — Project Plan

| | |
|---|---|
| **Document** | Project Plan |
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

Defines milestones, dependencies and delivery stages.

## 2. Approach

Sequenced so that **the riskiest unknown is resolved first**. The project's central uncertainty is not whether a web application can be built — it is whether the model still works when its LiDAR geometry is replaced with 2D box geometry and its boxes come from a detector rather than ground truth.

That question is answered in Phase 1, before any application code is written. If the answer is poor, the product's claims change, and it is far cheaper to learn that in week two than in week ten.

## 3. Phases

### Phase 0 — Documentation and decisions *(complete)*

| Deliverable | Status |
|---|---|
| 18 project documents | This set |
| `CLAUDE.md` and `.claude/context/` | Complete |
| Key decisions: pipeline, stack, deployment, access, detector | Agreed |
| Branch and repository hygiene | Complete |

**Exit:** documents reviewed and accepted; blocking open questions answered (see §6).

---

### Phase 1 — Model viability *(the gate)*

| # | Task | Depends on |
|---|---|---|
| 1.1 | Persist the projected 2D box and frame size in `build_crop_cache` | — |
| 1.2 | Rebuild the crop cache | 1.1 |
| 1.3 | Implement 17-channel 2D pseudo-geometry derivation | 1.2 |
| 1.4 | Add box-jitter augmentation | 1.3 |
| 1.5 | Re-run leave-one-video-out with the new geometry branch | 1.3 |
| 1.6 | Measure accuracy under simulated box noise | 1.4, 1.5 |
| 1.7 | Add `--mode production`; produce a versioned checkpoint | 1.5 |
| 1.8 | Publish measured results and update the technical report | 1.5, 1.6 |

**Exit gate.** Proceed only if MG1–MG3 in [`12-testing-qa-requirements.md`](12-testing-qa-requirements.md) pass: fold-mean macro F1 ≥ 0.698, pooled accuracy above 0.802, no class at zero recall.

**If the gate fails:** stop and reconsider. Options are a visual-only model, a reduced class set, or repositioning the product. Building an application on a model that has collapsed would be the most expensive possible mistake.

---

### Phase 2 — Inference pipeline

| # | Task | Depends on |
|---|---|---|
| 2.1 | Video probe and validation | — |
| 2.2 | Decode with 10 fps resampling | 2.1 |
| 2.3 | Detection stage with COCO class filtering | 2.2 |
| 2.4 | Person/bicycle deduplication | 2.3 |
| 2.5 | Tracker integration | 2.3 |
| 2.6 | Crop and feature construction | 2.5, 1.3 |
| 2.7 | **Preprocessing-parity test** | 2.6 |
| 2.8 | Classification with multi-window averaging | 2.6, 1.7 |
| 2.9 | Annotated video generation | 2.8 |
| 2.10 | End-to-end CLI run on a fixture clip | 2.1–2.9 |

**Exit:** a video file in, classified tracks and an annotated video out, from the command line, with parity test passing.

---

### Phase 3 — Application skeleton

Runs **in parallel with Phase 2** — it shares no dependency with the pipeline beyond the eventual task call.

| # | Task |
|---|---|
| 3.1 | FastAPI scaffold, settings, health endpoints |
| 3.2 | PostgreSQL schema and Alembic migrations |
| 3.3 | Registration, sign-in, token handling |
| 3.4 | Object storage service and presigned URLs |
| 3.5 | Job model and lifecycle transitions |
| 3.6 | Celery wiring, worker container, GPU access |
| 3.7 | Job endpoints |
| 3.8 | Ownership dependency and cross-user access tests |

**Exit:** a job can be created, uploaded, queued and executed by a stub task.

---

### Phase 4 — Integration

| # | Task | Depends on |
|---|---|---|
| 4.1 | Replace the stub with the real pipeline | 2.10, 3.6 |
| 4.2 | Stage-level progress reporting | 4.1 |
| 4.3 | Result persistence | 4.1 |
| 4.4 | Results and video endpoints | 4.3 |
| 4.5 | Failure handling, retries, cleanup | 4.1 |
| 4.6 | Integration and pipeline tests | 4.1–4.5 |

**Exit:** upload via API, poll to completion, retrieve results.

---

### Phase 5 — Frontend

| # | Task |
|---|---|
| 5.1 | Vite + React + TypeScript scaffold, routing, API client |
| 5.2 | Auth screens and session handling |
| 5.3 | Upload with client-side validation and progress |
| 5.4 | Dashboard with polling |
| 5.5 | Job detail — running state |
| 5.6 | Results — player, table, summary, export |
| 5.7 | Confidence and uncertainty presentation |
| 5.8 | Responsive and accessibility pass |
| 5.9 | Frontend tests and Playwright E2E |

**Exit:** every user story in [`03-product-requirements.md`](03-product-requirements.md) demonstrable in a browser.

---

### Phase 6 — Hardening and deployment

| # | Task |
|---|---|
| 6.1 | Rate limiting and quotas |
| 6.2 | Security test suite (AC-7) |
| 6.3 | Retention and cleanup jobs |
| 6.4 | Structured logging and metrics |
| 6.5 | Production Compose, TLS, domain |
| 6.6 | Backup and verified restore |
| 6.7 | Deployment rehearsal and rollback test |
| 6.8 | Performance measurement against targets |

**Exit:** deployed, reachable over TLS, fixture clip completing in production.

---

### Phase 7 — Handover

| # | Task |
|---|---|
| 7.1 | Operations runbook |
| 7.2 | Deployment walkthrough with a third party |
| 7.3 | Credential and access transfer |
| 7.4 | Final documentation pass against built reality |
| 7.5 | Acceptance review against [`13-acceptance-criteria.md`](13-acceptance-criteria.md) |

---

## 4. Dependency map

```
Phase 0 ──▶ Phase 1 ──[GATE]──┬──▶ Phase 2 ──┐
                              │              ├──▶ Phase 4 ──▶ Phase 5 ──▶ Phase 6 ──▶ Phase 7
                              └──▶ Phase 3 ──┘
```

Phases 2 and 3 run concurrently. Everything else is strictly sequential.

## 5. Critical path and principal risks

| Risk | Phase | Response |
|---|---|---|
| Pseudo-geometry retrain degrades the model | 1 | Gate before any application work |
| Detector boxes prove much noisier than ground truth | 1, 2 | Jitter augmentation; measure the gap at 1.6 |
| Both models exceed 6 GB GPU memory | 2 | Measure early; load sequentially if needed |
| Preprocessing drift | 2 | Parity test at 2.7, before integration |
| Tracker selection proves unsuitable | 2 | Interface-based so it can be swapped |
| Single GPU throughput | 6 | Queue absorbs load; scale-out documented |

## 6. Blocking open questions

These must be answered before the phase named:

| # | Question | Blocks |
|---|---|---|
| OQ-03-A | Maximum duration, resolution, file size | Phase 2 |
| OQ-06-A | Tracker library | Phase 2 |
| OQ-04-A | Annotated video in v1? | Phase 2 scope |
| OQ-04-B | Complete the staged fine-tune first? | Phase 1 |
| OQ-11-A | Does a data-protection regime apply? | Phase 6 |
| OQ-09-B | Quota values | Phase 6 |

## 7. Estimation

Durations are **deliberately not stated** in this draft. They depend on OQ-02-A — whether this is a commercial engagement or a personal/academic project — and on the availability model, neither of which is settled. Sequencing, dependencies and gates are fixed; a schedule is added once those answers exist and is governed thereafter by [`16-change-request-process.md`](16-change-request-process.md).

---

**Previous:** [`13-acceptance-criteria.md`](13-acceptance-criteria.md) · **Next:** [`15-statement-of-work.md`](15-statement-of-work.md)
