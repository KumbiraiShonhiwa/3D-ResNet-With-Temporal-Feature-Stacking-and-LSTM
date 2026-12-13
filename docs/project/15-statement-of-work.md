# 15 — Statement of Work

| | |
|---|---|
| **Document** | Statement of Work (SOW) |
| **Project** | Roadscene Analyser *(working title)* |
| **Version** | 0.1 — Draft |
| **Date** | 2026-12-13 |
| **Owner** | Kumbirai Shonhiwa |
| **Status** | Draft — **template pending OQ-02-A** |

### Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-13 | K. Shonhiwa | Initial draft |

---

> **Note on this document.** A Statement of Work is a commercial instrument. Whether it binds anyone depends on OQ-02-A — is this a client engagement, or a personal and academic project? Until that is answered, the structure, deliverables and responsibilities below are complete and the commercial terms are marked as placeholders rather than invented. Inventing a day rate would be no more useful than inventing an accuracy figure.

---

## 1. Purpose

Defines commercial and contractual responsibilities: what is delivered, by whom, on what terms, and what each party must provide.

## 2. Parties

| Role | Party | Responsibility |
|---|---|---|
| Supplier | Kumbirai Shonhiwa | Design, build, test, deploy, hand over |
| Client | *(TBD — OQ-02-A)* | Requirements sign-off, environment access, acceptance |

## 3. Background

The Supplier holds a measured machine-learning pipeline that classifies tracked road objects into five classes, performing at 0.922 pooled accuracy and 0.847 ± 0.149 fold-mean macro F1 under leave-one-video-out cross-validation over 293 KITTI tracklets (`runs/cv_temporal_fpn_bilstm.json`).

This engagement builds a web application around it so that a user can upload video and obtain classified objects.

## 4. Deliverables

| # | Deliverable | Acceptance |
|---|---|---|
| D1 | Documentation set (18 documents) and context files | Reviewed and signed off |
| D2 | Detection and tracking stages | AC-4 |
| D3 | 2D pseudo-geometry feature pipeline | AC-5 |
| D4 | Retrained model with published measured results | AC-8 |
| D5 | Versioned production checkpoint | AC-5.5, AC-8.1 |
| D6 | Backend API | AC-1 to AC-3, AC-6, AC-7 |
| D7 | Asynchronous worker pipeline | AC-3, AC-5 |
| D8 | Database schema and migrations | AC-6.5, AC-9.5 |
| D9 | React web interface | AC-2, AC-6 |
| D10 | Containerised deployment | AC-9 |
| D11 | Automated test suite | [`12`](12-testing-qa-requirements.md) |
| D12 | Operations runbook and handover | [`18`](18-handover-requirements.md) |

Acceptance references are to [`13-acceptance-criteria.md`](13-acceptance-criteria.md).

## 5. Out of scope

As set out in [`04-scope-document.md`](04-scope-document.md) §3. In particular, and stated here because these are the exclusions most likely to be assumed otherwise:

- **Real-time or streaming inference** — structurally impossible with a bidirectional model
- **Distance, speed or 3D position** — no LiDAR at inference
- **Classes beyond the five** — requires labelled data and a retrain
- **New data collection or labelling** — the retrain uses the existing 293 tracklets
- **Accuracy guarantees on footage unlike the training data** — see §8
- **High availability, autoscaling or Kubernetes**
- **Third-party penetration testing or formal certification**

## 6. Supplier responsibilities

| # | Responsibility |
|---|---|
| S1 | Deliver D1–D12 to the stated acceptance criteria |
| S2 | Publish measured model performance, with every figure traceable to a file in `runs/` |
| S3 | Report material risks promptly, including a failed Phase 1 gate |
| S4 | Maintain the documentation set in step with what is built |
| S5 | Use only permissively licensed dependencies, or obtain written approval otherwise |
| S6 | Transfer all credentials, artefacts and knowledge at handover |

## 7. Client responsibilities

| # | Responsibility |
|---|---|
| C1 | Answer the blocking open questions in [`14-project-plan.md`](14-project-plan.md) §6 |
| C2 | Provide or fund the GPU host, domain and TLS certificate |
| C3 | Review deliverables within an agreed window |
| C4 | Provide representative test footage |
| C5 | Nominate a single decision-maker for scope and acceptance |
| C6 | Accept the model limitations recorded in §8 |

Delay in C1 or C3 moves the schedule.

## 8. Performance representations and limitations

**Stated explicitly because this is where a dispute would otherwise arise.**

The Supplier represents that the model's measured performance is as published and traceable to the recorded runs. The Supplier **does not** warrant:

| # | Limitation |
|---|---|
| L1 | Any particular accuracy on footage unlike the training data. The model was trained on nine daylight KITTI road sequences — 293 tracklets, of which 235 are Cars, 7 are Trucks and 9 are Cyclists |
| L2 | Accuracy for Truck or Cyclist. The training set contains 7 and 9 examples respectively; performance on these classes is not statistically established |
| L3 | That performance after the geometry change will match the 0.847 baseline. Replacing LiDAR geometry with 2D geometry removes metric 3D size and a reduction is expected |
| L4 | Detection of objects outside the five classes |
| L5 | Any accuracy figure on detector-supplied boxes until it is measured in Phase 1 |

**Phase 1 is an explicit gate.** If the retrained model fails the thresholds in [`12`](12-testing-qa-requirements.md) §5.2, the Supplier will stop, report, and propose options. Continuing to build on a failed model is not a deliverable.

## 9. Licensing and intellectual property

| # | Term |
|---|---|
| IP1 | Third-party components retain their own licences |
| IP2 | The detector is torchvision Faster R-CNN (**BSD-3**), chosen deliberately over YOLO (**AGPL-3.0**), whose network-use copyleft would oblige source disclosure for a hosted service. Substituting an AGPL component is a material change requiring written approval |
| IP3 | Model weights derive from Kinetics-400 pretrained `r3d_18`; its licence terms apply |
| IP4 | KITTI data is used under its own licence, which restricts commercial use — **the training data cannot simply be redistributed with a commercial product** |
| IP5 | Ownership of delivered code *(TBD — OQ-02-A)* |

**IP4 deserves attention.** The KITTI dataset carries non-commercial terms. The trained model and the application are deliverable, but the dataset itself is not redistributable, and commercial deployment should be reviewed against KITTI's licence before launch.

## 10. Commercial terms — *placeholders pending OQ-02-A*

| Item | Value |
|---|---|
| Engagement model | *TBD — fixed price / time and materials / not commercial* |
| Rate or price | *TBD* |
| Payment schedule | *TBD — suggested: on phase acceptance* |
| Expenses | *TBD — GPU hosting, domain, TLS* |
| Invoicing terms | *TBD* |

## 11. Change control

Scope changes follow [`16-change-request-process.md`](16-change-request-process.md). No change to deliverables, timeline or price takes effect without a written, approved change request.

## 12. Assumptions

| # | Assumption |
|---|---|
| AS1 | A GPU host is available for deployment |
| AS2 | The existing nine KITTI sequences remain the only training data |
| AS3 | Expected concurrency is low enough for a single GPU |
| AS4 | The Client accepts a web application; no native mobile app is required |
| AS5 | Users supply road or dashcam footage |

## 13. Acceptance and completion

The engagement is complete when the project acceptance conditions in [`13-acceptance-criteria.md`](13-acceptance-criteria.md) §4 are met and handover per [`18`](18-handover-requirements.md) is signed off.

## 14. Open questions

| # | Question | Blocks |
|---|---|---|
| OQ-15-A | Commercial or personal/academic? | All of §10, and IP5 |
| OQ-15-B | Who owns the delivered code? | IP5 |
| OQ-15-C | Is a warranty or support period required after handover? | §13 |
| OQ-15-D | Has KITTI's licence been reviewed against the intended use? | IP4 |

---

**Previous:** [`14-project-plan.md`](14-project-plan.md) · **Next:** [`16-change-request-process.md`](16-change-request-process.md)
