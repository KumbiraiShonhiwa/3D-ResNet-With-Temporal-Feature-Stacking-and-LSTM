# 07 — Software Architecture Document

| | |
|---|---|
| **Document** | Software Architecture Document |
| **Project** | Roadscene Analyser *(working title)* |
| **Version** | 0.1 — Draft |
| **Date** | 2026-12-13 |
| **Owner** | Kumbirai Shonhiwa |
| **Status** | Draft for review |
| **Context files** | [`03-model-serving`](../../.claude/context/03-model-serving.md), [`09-deployment`](../../.claude/context/09-deployment.md) |

### Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-13 | K. Shonhiwa | Initial draft |

---

## 1. Purpose

Explains how the system is structured: components, responsibilities, boundaries, data flow, and the reasoning behind the significant decisions.

## 2. Architectural drivers

| # | Driver | Consequence |
|---|---|---|
| AD1 | Inference takes minutes, not milliseconds | Asynchronous job queue; the API never blocks on inference |
| AD2 | One GPU is the scarce resource | A single dedicated worker; everything else scales independently |
| AD3 | Preprocessing must match training exactly | The worker imports `src/` rather than reimplementing it |
| AD4 | Uploads are large and private | Direct-to-store transfer with presigned URLs; bytes never pass through the API |
| AD5 | Users must only see their own data | Ownership in the schema, enforced by a single shared dependency |
| AD6 | A third party must be able to operate it | Containerised, configuration-driven, documented |

## 3. System context

```
┌──────────┐        HTTPS        ┌─────────────────────────────┐
│ Browser  │ ──────────────────▶ │  web (nginx + React build)  │
└──────────┘                     └──────────────┬──────────────┘
     │                                          │ /api proxy
     │ presigned PUT / GET                      ▼
     │                            ┌─────────────────────────────┐
     │                            │  api (FastAPI)              │
     │                            └───┬──────────┬──────────┬───┘
     │                                │          │          │
     ▼                                ▼          ▼          ▼
┌──────────────┐              ┌────────────┐ ┌───────┐ ┌─────────┐
│ object store │◀─────────────│  postgres  │ │ redis │ │ (store) │
│  (S3/MinIO)  │              └────────────┘ └───┬───┘ └─────────┘
└──────▲───────┘                                 │
       │                                         ▼
       │                         ┌─────────────────────────────┐
       └─────────────────────────│  worker (GPU, Celery)       │
         read source /           │   detector + tracker +      │
         write annotated         │   src/ classifier           │
                                 └─────────────────────────────┘
```

## 4. Components

| Component | Responsibility | Not responsible for |
|---|---|---|
| **web** | Serve the React build; reverse-proxy `/api` | Any business logic |
| **api** | Auth, job lifecycle, presigned URLs, result reads, validation of declared metadata | Video bytes, inference, decoding |
| **worker** | Probe, decode, detect, track, crop, classify, annotate, persist | Serving HTTP |
| **postgres** | Users, jobs, tracks, boxes | Binary content |
| **redis** | Celery broker and result backend | Durable state |
| **object store** | Source video, annotated output, results JSON, model checkpoints | Access control beyond presigned URLs |
| **migrate** | One-shot Alembic runner | Running alongside the app |

### 4.1 The api / worker split is the load-bearing boundary

The API is stateless, fast and horizontally scalable. The worker is stateful in its GPU residency, slow, and singular. Keeping them separate means a queue of twenty videos cannot make the application unreachable — the worst outcome is that results take longer.

## 5. Backend module structure

```
app/
  main.py                 FastAPI application assembly
  config.py               Pydantic settings, validated at startup
  deps.py                 shared dependencies — current_user, owned_job
  api/v1/
    auth.py  jobs.py  results.py  health.py
  domain/
    models.py             SQLAlchemy models
    schemas.py            Pydantic request/response models
    enums.py              JobStatus, Stage, ErrorCode
  services/
    storage.py            presigned URLs, object lifecycle
    jobs.py               lifecycle transitions
    users.py              registration, authentication
  worker/
    celery_app.py
    tasks.py              the orchestrating task
    pipeline/
      probe.py  decode.py  detect.py  track.py
      features.py         2D pseudo-geometry
      classify.py         loads src/ model
      annotate.py
  db/
    session.py
    migrations/           Alembic
```

`src/` stays exactly where it is and is imported by `app/worker/pipeline/classify.py`. It is not copied, vendored or reimplemented.

## 6. Data flow — one job

1. `POST /jobs` — api writes a `created` job, returns a presigned PUT
2. Browser uploads directly to the object store
3. `POST /jobs/{id}/complete` — api verifies the object, sets `queued`, enqueues the Celery task
4. Worker claims the task, sets `processing`
5. **probe** — `ffprobe`; mismatch fails the job before any GPU work
6. **decode** — frames to scratch at 10 fps
7. **detect** — batched Faster R-CNN; filter to six COCO types; merge person/bicycle
8. **track** — IoU + Kalman; stable ids; drop tracks below the minimum length
9. **features** — crop 112×112 with 15% margin; derive 17 pseudo-geometry channels; window to 32 with masking
10. **classify** — batched model inference; average across windows per track
11. **annotate** — draw boxes and labels; re-encode; upload
12. **persist** — write job, tracks and boxes; upload results JSON; set `completed`
13. **cleanup** — remove the scratch directory

Each stage updates `stage` and `progress` so the client sees real movement.

## 7. Key decisions and their alternatives

### AD-1 — Asynchronous queue rather than synchronous API
**Chosen** because inference takes minutes. A synchronous endpoint would hold connections, time out behind proxies, and make the service unavailable under trivial load. **Cost:** polling, job state, more moving parts.

### AD-2 — Worker imports `src/` rather than a separate model server
**Chosen** because preprocessing parity is the dominant correctness risk. A separate server (Triton, TorchServe) adds an export step and a second implementation of cropping and normalisation that can drift from training. **Cost:** the worker image carries the full PyTorch stack; model and application scale together.

### AD-3 — Direct-to-store upload
**Chosen** so the API never buffers large files. **Cost:** presigned URL complexity and a two-step upload flow.

### AD-4 — Polling rather than websockets
**Chosen** because jobs run for minutes and polling survives reconnects without server-side session state. **Cost:** slightly higher request volume.

### AD-5 — Relational `track_boxes`
**Chosen** for queryability during development. ~4,500 rows per job is manageable. **Cost:** row volume; revisit as JSONB if it hurts.

### AD-6 — Faster R-CNN over YOLO
**Chosen** on licensing. See [`06-technical-specification.md`](06-technical-specification.md) §3.7.

## 8. Cross-cutting concerns

| Concern | Approach |
|---|---|
| Configuration | Environment variables, validated at startup; no silent defaults for credentials |
| Logging | Structured JSON to stdout, request id, user id where authenticated; never secrets or user content |
| Errors | RFC 7807 problem details with stable codes; internal detail logged, not returned |
| Auth | Short-lived access token plus rotating refresh token; `owned_job` dependency enforces ownership everywhere |
| Migrations | Alembic, run as a deployment step, never on application start |
| Model versioning | Checkpoints in the object store, SHA-256 verified; version recorded on every result |

## 9. Scalability path — documented, not built

| Bottleneck | Response |
|---|---|
| GPU throughput | Additional worker processes on additional GPUs; the queue already supports it |
| API load | More `api` replicas behind the proxy; it is stateless |
| Database | Connection pooling, then read replicas |
| Storage | Already S3-compatible; swap endpoint for managed storage |
| Orchestration | Compose → Kubernetes if autoscaling is ever required |

No part of this is implemented at v1. It is recorded so the single-host choice is visibly deliberate.

## 10. Known architectural risks

| # | Risk | Mitigation |
|---|---|---|
| ARI1 | Single worker is a single point of failure for processing | Jobs persist in the queue; acknowledge late so a crash requeues rather than loses |
| ARI2 | Preprocessing drift between training and inference | AC-5.3 parity test; shared constants imported from `src/` |
| ARI3 | Both models must fit 6 GB in dev | Measure; load sequentially if necessary |
| ARI4 | Scratch disk exhaustion from decoded frames | Frame cap enforced pre-decode; cleanup on every terminal state |
| ARI5 | Long-running tasks lost on deploy | Drain the worker before recreating it |

## 11. Open questions

| # | Question |
|---|---|
| OQ-07-A | Whether `track_boxes` stays relational |
| OQ-07-B | Whether the API needs more than one replica at v1 |
| OQ-07-C | Where model checkpoints live before an object store exists in development |

---

**Previous:** [`06-technical-specification.md`](06-technical-specification.md) · **Next:** [`08-uiux-requirements.md`](08-uiux-requirements.md)
