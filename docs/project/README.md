# Project Documentation — Roadscene Analyser

Documentation for a planned web application that lets users upload road or dashcam video and receive objects detected, tracked and classified by this repository's 3D ResNet model.

**Status:** Draft for review · **Date:** 2026-12-13 · **Owner:** Kumbirai Shonhiwa

---

## Read this first

The repository contains a **tracklet classifier, not a detector**. It is handed ground-truth 3D boxes from KITTI annotations, with calibration and LiDAR-derived geometry, and it classifies the object. An uploaded MP4 provides none of that.

The application therefore adds a detector and a tracker upstream and retrains the geometry branch on features derived from 2D boxes. That gap is the main thing these documents exist to handle, and it is stated in each of them rather than buried.

---

## The documents

### Why and what

| # | Document | Defines |
|---|---|---|
| 01 | [Project Brief](01-project-brief.md) | Business problem, objective, expected outcome |
| 02 | [Business Requirements](02-business-requirements.md) | What the business needs |
| 03 | [Product Requirements](03-product-requirements.md) | Product functionality and user requirements |
| 04 | [Scope Document](04-scope-document.md) | What is included and excluded |

### Behaviour

| # | Document | Defines |
|---|---|---|
| 05 | [Functional Specification](05-functional-specification.md) | How features behave |
| 13 | [Acceptance Criteria](13-acceptance-criteria.md) | When something is complete |

### How

| # | Document | Defines |
|---|---|---|
| 06 | [Technical Specification](06-technical-specification.md) | Technical expectations and constraints |
| 07 | [Software Architecture](07-software-architecture.md) | How the system is structured |
| 08 | [UI/UX Requirements](08-uiux-requirements.md) | Interface and experience expectations |
| 09 | [API / Integration Requirements](09-api-integration-requirements.md) | Internal and external communication |
| 10 | [Database Requirements](10-database-requirements.md) | Data structures and relationships |
| 11 | [Security Requirements](11-security-requirements.md) | Security and access expectations |
| 12 | [Testing and QA Requirements](12-testing-qa-requirements.md) | How functionality is validated |

### Commercial and delivery

| # | Document | Defines |
|---|---|---|
| 14 | [Project Plan](14-project-plan.md) | Milestones, dependencies, delivery stages |
| 15 | [Statement of Work](15-statement-of-work.md) | Commercial and contractual responsibilities |
| 16 | [Change Request Process](16-change-request-process.md) | How scope changes are handled |
| 17 | [Deployment Plan](17-deployment-plan.md) | How the application reaches production |
| 18 | [Handover Requirements](18-handover-requirements.md) | What is transferred at delivery |

---

## Agreed decisions

| Decision | Choice |
|---|---|
| Pipeline | Detector + tracker upstream; retrain on 2D pseudo-geometry, 17 channels retained |
| Shape | Web application with an asynchronous job queue |
| Stack | FastAPI · Celery + Redis · PostgreSQL · S3-compatible storage · React + Vite + TypeScript |
| Deployment | Docker Compose on a single GPU host |
| Access | Multi-user accounts, private uploads, row-level ownership |
| Detector | torchvision Faster R-CNN (BSD-3), **not** YOLO (AGPL-3.0) |

---

## Measured baseline

Leave-one-video-out, nine folds, 293 tracklets, frozen backbone — `runs/cv_temporal_fpn_bilstm.json`:

| Metric | Value |
|---|---|
| Pooled accuracy | 0.922 |
| Macro F1, fold mean ± sd | 0.847 ± 0.149 |
| Majority-class baseline | 0.802 |

**The standard deviation of 0.149 governs what can be claimed.** A difference smaller than that is not a result. Acceptance criteria and model gates are written accordingly.

Every figure in these documents traces to a file in `runs/`. No figure is estimated.

---

## Implementation context files

The documents are the specification. The files in [`.claude/context/`](../../.claude/context/) are their operating distillation — what Claude reads while building. They are kept in step: a change to one is a change to both.

Start at [`CLAUDE.md`](../../CLAUDE.md).

---

## Generating the HTML version

Markdown is the source of truth. The styled HTML in `html/` is generated.

```bash
pip install -r requirements-docs.txt
python docs/project/build_html.py
```

Never hand-edit files in `html/`.

---

## Open questions

Each document carries its own open-questions table. The ones blocking work are consolidated in [`14-project-plan.md`](14-project-plan.md) §6.

The most significant is **OQ-02-A** — whether this is a commercial engagement or a personal and academic project. It determines the Statement of Work's commercial terms, the depth of the security requirements and the handover recipient.
