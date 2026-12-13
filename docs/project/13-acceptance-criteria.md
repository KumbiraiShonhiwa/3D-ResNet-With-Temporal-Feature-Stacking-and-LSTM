# 13 — Acceptance Criteria

| | |
|---|---|
| **Document** | Acceptance Criteria |
| **Project** | Roadscene Analyser *(working title)* |
| **Version** | 0.1 — Draft |
| **Date** | 2026-12-13 |
| **Owner** | Kumbirai Shonhiwa |
| **Status** | Draft for review |
| **Context file** | [`.claude/context/08-testing-and-qa.md`](../../.claude/context/08-testing-and-qa.md) |

### Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-13 | K. Shonhiwa | Initial draft |

---

## 1. Purpose

Defines when a feature, and the project as a whole, is complete. Criteria are written to be verifiable — each one can be demonstrated or measured, and none depends on an opinion.

## 2. Definition of Done — any feature

A feature is done when **all** of the following hold:

1. Behaviour matches its specification in [`05-functional-specification.md`](05-functional-specification.md)
2. Automated tests cover the happy path and the failure paths named in the spec
3. Error states are handled and surfaced, not swallowed
4. It works at 360 px width and is keyboard-navigable where it has a UI
5. No secret, credential or user content appears in logs
6. The matching `.claude/context/` file reflects any decision taken while building it
7. Linting and type-checking pass
8. Any metric quoted names the file in `runs/` it came from

## 3. Feature acceptance criteria

Given / When / Then. Each references the functional requirement it verifies.

### AC-1 — Registration and sign-in *(FS-1.1, FS-1.2)*

| # | Criterion |
|---|---|
| AC-1.1 | **Given** a valid unused email and a 12+ character password, **when** I register, **then** my account is created and I am signed in |
| AC-1.2 | **Given** an email already registered, **when** I register, **then** the response does not reveal that the address exists |
| AC-1.3 | **Given** wrong credentials, **when** I sign in, **then** the error does not distinguish unknown email from wrong password |
| AC-1.4 | **Given** repeated failed sign-ins, **when** the limit is passed, **then** further attempts are rate-limited |
| AC-1.5 | **Given** I am signed in, **when** I delete my account with password confirmation, **then** my user row, jobs, results and stored objects are all removed |

### AC-2 — Upload *(FS-2.1 – FS-2.6)*

| # | Criterion |
|---|---|
| AC-2.1 | **Given** the upload screen, **when** it loads, **then** accepted formats, limits and the five classes are stated before I choose a file |
| AC-2.2 | **Given** an oversized or wrong-format file, **when** I select it, **then** it is rejected client-side with a specific reason and **no bytes are uploaded** |
| AC-2.3 | **Given** a valid file, **when** I upload, **then** progress updates at least every 2 seconds |
| AC-2.4 | **Given** a file renamed to `.mp4` that is not a video, **when** the worker probes it, **then** the job fails with `NOT_A_VIDEO` and no GPU work occurs |
| AC-2.5 | **Given** an upload in progress, **when** I cancel, **then** the job is abandoned and its partial object cleaned up |

### AC-3 — Processing *(FS-3, FS-10)*

| # | Criterion |
|---|---|
| AC-3.1 | **Given** a queued job, **when** processing runs, **then** the reported stage advances through validating → decoding → detecting → tracking → classifying → annotating |
| AC-3.2 | **Given** a 30 fps upload, **when** it is decoded, **then** frames are resampled to 10 fps and both rates are recorded on the job |
| AC-3.3 | **Given** a running job, **when** I navigate away and return, **then** the current state is shown correctly |
| AC-3.4 | **Given** a worker crash mid-job, **when** the worker restarts, **then** the job is retried or marked failed — never left in `processing` indefinitely |
| AC-3.5 | **Given** a completed or failed job, **when** it reaches that state, **then** its scratch directory is removed |

### AC-4 — Detection and tracking *(FS-4, FS-5)*

| # | Criterion |
|---|---|
| AC-4.1 | **Given** the fixture clip with known contents, **when** detection runs, **then** objects of the six retained COCO types are found and all others discarded |
| AC-4.2 | **Given** a frame containing a cyclist, **when** overlapping `person` and `bicycle` boxes are produced, **then** they merge into one box and one track |
| AC-4.3 | **Given** an object visible across N frames, **when** tracking runs, **then** it holds one stable `track_id` throughout |
| AC-4.4 | **Given** a track shorter than the minimum, **when** classification runs, **then** it is discarded rather than classified |
| AC-4.5 | **Given** any result, **when** it is returned, **then** no COCO label appears anywhere in it |

### AC-5 — Classification *(FS-6, FS-7)*

| # | Criterion |
|---|---|
| AC-5.1 | **Given** a track, **when** it is classified, **then** exactly one label is returned for the whole track with a full five-class probability distribution |
| AC-5.2 | **Given** a track longer than 32 frames, **when** it is classified, **then** multiple windows are averaged and the count is recorded |
| AC-5.3 | **Given** a cached KITTI tracklet, **when** its stored box is run through the **inference** preprocessing path, **then** the crop is identical to the cached training crop |
| AC-5.4 | **Given** a prediction below the uncertainty threshold, **when** it is displayed, **then** it reads as a closest match, not an assertion |
| AC-5.5 | **Given** any result, **when** it is persisted, **then** the model version is recorded against it |

**AC-5.3 is the single most important criterion in this document.** A silent mismatch between training and inference preprocessing degrades accuracy with no visible symptom — the exact failure class catalogued in `docs/TEARDOWN.html`.

### AC-6 — Results *(FS-8, FS-9)*

| # | Criterion |
|---|---|
| AC-6.1 | **Given** a completed job, **when** I open it, **then** I see the annotated video, a per-track table and per-class counts |
| AC-6.2 | **Given** the results table, **when** I select a track, **then** the player seeks to that track's first frame |
| AC-6.3 | **Given** a completed job, **when** I download JSON, **then** it matches the documented schema and validates against it |
| AC-6.4 | **Given** a video where nothing is detected, **when** it completes, **then** the empty result is explained rather than presented as a successful analysis |
| AC-6.5 | **Given** a deleted job, **when** deletion completes, **then** its rows and its object-store prefix are both gone |

### AC-7 — Security *(see [`11-security-requirements.md`](11-security-requirements.md))*

| # | Criterion |
|---|---|
| AC-7.1 | **Given** another user's job id, **when** I request it, **then** I receive **404**, not 403 |
| AC-7.2 | **Given** any stored object, **when** accessed without a presigned URL, **then** access is denied |
| AC-7.3 | **Given** a presigned URL, **when** its expiry passes, **then** it no longer works |
| AC-7.4 | **Given** a filename containing path traversal or shell metacharacters, **when** it is uploaded, **then** no path or command is affected — storage keys derive from the job UUID |
| AC-7.5 | **Given** application logs, **when** inspected, **then** they contain no password, token, cookie or presigned URL |
| AC-7.6 | **Given** a production deployment, **when** probed, **then** no debug mode, stack trace or interactive API docs are exposed |

### AC-8 — Model quality

The dataset constrains what can honestly be asserted. The fold standard deviation is **0.149**, so a drop from 0.847 to 0.80 is ordinary fold variation, not a regression. Criteria are set accordingly.

| # | Criterion |
|---|---|
| AC-8.1 | **Given** the retrained model, **when** leave-one-video-out is run, **then** results are written to `runs/` and published with that file named |
| AC-8.2 | **Given** the retrained model, **when** evaluated, **then** fold-mean macro F1 is **not more than one standard deviation below** the 0.847 baseline — i.e. ≥ 0.698 |
| AC-8.3 | **Given** the retrained model, **when** evaluated, **then** pooled accuracy exceeds the 0.802 majority-class baseline |
| AC-8.4 | **Given** the retrained model, **when** evaluated, **then** **no class has recall 0.0** — collapse onto the majority class is a categorical failure, not a statistical one |
| AC-8.5 | **Given** ground-truth versus jittered boxes, **when** both are evaluated, **then** the accuracy gap is measured and reported *(reported, not gated — there is not yet evidence to set a threshold)* |
| AC-8.6 | **Given** any accuracy figure in any document or UI, **when** checked, **then** it traces to a file in `runs/` |

### AC-9 — Deployment and handover *(see [`17`](17-deployment-plan.md), [`18`](18-handover-requirements.md))*

| # | Criterion |
|---|---|
| AC-9.1 | **Given** a clean host and the documentation, **when** a third party follows it, **then** the stack starts and serves the application |
| AC-9.2 | **Given** a deployment, **when** `/api/v1/health/ready` is called, **then** it reports database, queue, object store and model status |
| AC-9.3 | **Given** a deployment, **when** the fixture clip is uploaded, **then** it completes successfully end to end |
| AC-9.4 | **Given** a failed deployment, **when** rollback is performed, **then** the previous image serves correctly against the current schema |
| AC-9.5 | **Given** a database backup, **when** restored to a clean instance, **then** the application runs against it |

## 4. Project acceptance

The project is complete when:

1. Every **Must** requirement in [`02`](02-business-requirements.md) and [`03`](03-product-requirements.md) is met
2. All AC-1 to AC-9 criteria pass
3. The retrained model's measured performance is published with its source file
4. The application is deployed and reachable over TLS
5. Handover items in [`18-handover-requirements.md`](18-handover-requirements.md) are transferred and demonstrated
6. Open questions are either resolved or recorded as accepted limitations

## 5. Explicitly not acceptance criteria

- **A target accuracy figure.** The data cannot support one; see AC-8.2.
- **A code-coverage percentage.** Coverage is a diagnostic, not a goal.
- **Performance on arbitrary non-road video.** Out of scope per [`04-scope-document.md`](04-scope-document.md).

---

**Related:** [`05-functional-specification.md`](05-functional-specification.md) · [`12-testing-qa-requirements.md`](12-testing-qa-requirements.md)
