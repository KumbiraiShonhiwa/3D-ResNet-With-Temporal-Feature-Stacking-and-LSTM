# 04 — Scope Document

| | |
|---|---|
| **Document** | Scope Document |
| **Project** | Roadscene Analyser *(working title)* |
| **Version** | 0.1 — Draft |
| **Date** | 2026-12-13 |
| **Owner** | Kumbirai Shonhiwa |
| **Status** | Draft for review |
| **Context file** | [`.claude/context/00-product-decisions.md`](../../.claude/context/00-product-decisions.md) |

### Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-13 | K. Shonhiwa | Initial draft |

---

## 1. Purpose

Defines what this project includes and excludes. Anything not listed as in scope is out of scope, and changes to this document follow [`16-change-request-process.md`](16-change-request-process.md).

## 2. In scope

### 2.1 Machine learning

| # | Item | Note |
|---|---|---|
| IS1 | Detection stage using torchvision Faster R-CNN (COCO, frozen) | New |
| IS2 | Mapping of relevant COCO classes to the project's five, including person/bicycle deduplication | New |
| IS3 | Multi-object tracker producing stable track identifiers | New |
| IS4 | 2D pseudo-geometry feature derivation, 17 channels | New |
| IS5 | Persisting the projected 2D box in the crop cache | Change to `src/dataset.py` |
| IS6 | Retrain of the model on 2D pseudo-geometry | Uses existing nine sequences |
| IS7 | Box-jitter augmentation to narrow the train/inference domain gap | New |
| IS8 | A training mode producing a versioned, deployable checkpoint | New — none exists today |
| IS9 | Leave-one-video-out re-evaluation and publication of the result | Against the 0.847 ± 0.149 baseline |

### 2.2 Application

| # | Item |
|---|---|
| IS10 | User registration, sign-in, sign-out, account deletion |
| IS11 | Video upload via presigned URL with client and server validation |
| IS12 | Asynchronous job processing with a queue and a GPU worker |
| IS13 | Stage-level progress reporting |
| IS14 | Results: per-track class, confidence, probability distribution, frame range |
| IS15 | Annotated video output |
| IS16 | JSON export |
| IS17 | Job history per user |
| IS18 | Deletion of a job and its artefacts |
| IS19 | REST API with generated OpenAPI schema |
| IS20 | React web interface covering every flow above |

### 2.3 Infrastructure and delivery

| # | Item |
|---|---|
| IS21 | Docker Compose stack: web, api, worker, redis, postgres, object store |
| IS22 | PostgreSQL schema with Alembic migrations |
| IS23 | S3-compatible object storage, private, presigned access only |
| IS24 | Deployment to a single GPU host |
| IS25 | Structured logging and health endpoints |
| IS26 | Automated tests: unit, integration, pipeline, model regression |
| IS27 | This documentation set and the `.claude/context/` operating files |
| IS28 | Handover materials |

## 3. Out of scope

### 3.1 Explicitly excluded, with reasons

| # | Excluded | Reason |
|---|---|---|
| OS1 | Real-time or streaming inference | The model is bidirectional and classifies a completed window; it is structurally offline |
| OS2 | Distance, speed or 3D position estimation | No LiDAR and no calibration at inference |
| OS3 | Classes beyond the five | Requires labelled data and a retrain |
| OS4 | User-defined or custom classes | As OS3 |
| OS5 | Re-identifying an object across separate videos | No appearance-embedding model; not required by any user story |
| OS6 | Native mobile applications | Responsive web covers the need |
| OS7 | Team, organisation or shared-workspace accounts | Single-user ownership only at v1 |
| OS8 | Public developer API with keys and quotas | Schema reserved; not built |
| OS9 | Video editing, trimming or format conversion as a user feature | Not an analysis function |
| OS10 | Horizontal autoscaling or Kubernetes | Single GPU host; scale-out documented, not built |
| OS11 | High-availability guarantees | No redundancy at v1 |
| OS12 | Annotating objects the detector finds but our five classes do not cover | Out of vocabulary |
| OS13 | Training or fine-tuning initiated by users | Operational and cost risk |
| OS14 | Localisation beyond English | |
| OS15 | Payment, billing or subscription | |

### 3.2 Deferred — candidate for a later phase

| # | Deferred | Trigger for reconsideration |
|---|---|---|
| D1 | Completing the end-to-end staged fine-tuning run | May be pulled into scope before the production fit; see OQ-04-B |
| D2 | Out-of-domain input detection | If testing shows users frequently submit unsuitable footage |
| D3 | OAuth sign-in | If registration friction proves to be a barrier |
| D4 | Public API with keys | If programmatic demand appears |
| D5 | Thumbnail generation per track | If the results table needs it for usability |

## 4. Scope boundaries worth stating plainly

**The detector is a means, not a feature.** Its COCO labels never reach the user. It exists to supply boxes to our classifier. We do not commit to detection accuracy as a product metric.

**The retrain is in scope; new data collection is not.** The same 293 tracklets are used. If the retrained model is materially worse, that is a published finding, not a trigger for a labelling project.

**Honest reporting is in scope and non-negotiable.** Surfacing confidence, stating the five-class vocabulary and reporting failure rather than returning an empty success are requirements (BR8, BR13), not polish.

## 5. Scope dependencies

| # | Dependency | Impact if unmet |
|---|---|---|
| DEP1 | KITTI crop cache rebuildable with 2D boxes persisted | Blocks IS4–IS9 |
| DEP2 | GPU host available for deployment | Blocks IS24 |
| DEP3 | Answers to OQ-03-A (duration, size, resolution caps) | Blocks IS11, IS12 sizing |
| DEP4 | A permissively licensed tracker selected | Blocks IS3 |

## 6. Change control

Any addition to section 2 or removal from section 3 is a scope change, raised and approved through [`16-change-request-process.md`](16-change-request-process.md). Scope changes are recorded in this document's changelog with the change request number.

## 7. Open questions

| # | Question | Blocks |
|---|---|---|
| OQ-04-A | Is annotated video (IS15) in v1 or deferred? | Project Plan effort |
| OQ-04-B | Is the end-to-end fine-tune (D1) pulled into scope? | Model quality, timeline |
| OQ-04-C | Is a staging environment in scope? | Deployment Plan |

---

**Previous:** [`03-product-requirements.md`](03-product-requirements.md) · **Next:** [`05-functional-specification.md`](05-functional-specification.md)
