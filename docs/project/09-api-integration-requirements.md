# 09 — API / Integration Requirements

| | |
|---|---|
| **Document** | API / Integration Requirements |
| **Project** | Roadscene Analyser *(working title)* |
| **Version** | 0.1 — Draft |
| **Date** | 2026-12-13 |
| **Owner** | Kumbirai Shonhiwa |
| **Status** | Draft for review |
| **Context file** | [`.claude/context/04-api-contract.md`](../../.claude/context/04-api-contract.md) |

### Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-13 | K. Shonhiwa | Initial draft |

---

## 1. Purpose

Defines communication between the frontend and the backend, and between the backend and the external systems it depends on.

## 2. Principles

| # | Principle |
|---|---|
| AP1 | REST over JSON, versioned at `/api/v1` |
| AP2 | OpenAPI generated from Pydantic models, never hand-written |
| AP3 | Additive changes within a version; breaking changes require a new version |
| AP4 | Every job-scoped request resolves by id **and** owner together |
| AP5 | No raw storage paths — presigned URLs only |
| AP6 | The API never performs inference and never blocks on the worker |

## 3. Authentication

Access token (15 min) in the `Authorization: Bearer` header; rotating refresh token in an `HttpOnly; Secure; SameSite=Lax` cookie. Refresh tokens are stored hashed and revoked on logout, password change and reuse detection.

## 4. Endpoints

### 4.1 Authentication

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `POST` | `/api/v1/auth/register` | — | Create account |
| `POST` | `/api/v1/auth/login` | — | Issue tokens |
| `POST` | `/api/v1/auth/refresh` | cookie | Rotate tokens |
| `POST` | `/api/v1/auth/logout` | bearer | Revoke refresh token |
| `GET` | `/api/v1/me` | bearer | Current user |
| `DELETE` | `/api/v1/me` | bearer | Delete account and all data |

### 4.2 Jobs

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/jobs` | Create job; return presigned upload target |
| `POST` | `/api/v1/jobs/{id}/complete` | Confirm upload; enqueue |
| `GET` | `/api/v1/jobs` | List own jobs, paginated |
| `GET` | `/api/v1/jobs/{id}` | Status, stage, progress |
| `DELETE` | `/api/v1/jobs/{id}` | Cancel if active; otherwise delete job and artefacts |
| `GET` | `/api/v1/jobs/{id}/results` | Per-track classifications |
| `GET` | `/api/v1/jobs/{id}/video` | Presigned URL for the annotated video |

### 4.3 System

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/health` | Liveness — process is up |
| `GET` | `/api/v1/health/ready` | Readiness — database, Redis, object store, model |

## 5. Job lifecycle

```
created ──▶ uploaded ──▶ queued ──▶ processing ──▶ completed
   │            │            │           │
   └────────────┴────────────┴───────────┴────▶ failed / cancelled
```

Terminal: `completed`, `failed`, `cancelled`.

## 6. Representative payloads

### 6.1 `POST /api/v1/jobs`

```json
{ "filename": "dashcam_01.mp4", "size_bytes": 48211234, "content_type": "video/mp4" }
```

```json
{
  "job_id": "7c9e…",
  "status": "created",
  "upload": { "method": "PUT", "url": "https://…", "expires_at": "2026-12-13T12:15:00Z",
              "headers": { "Content-Type": "video/mp4" } }
}
```

### 6.2 `GET /api/v1/jobs/{id}`

```json
{
  "job_id": "7c9e…", "status": "processing", "stage": "detecting", "progress": 0.42,
  "stages": ["validating","decoding","detecting","tracking","classifying","annotating"],
  "created_at": "2026-12-13T12:10:04Z", "started_at": "2026-12-13T12:10:31Z",
  "source": { "filename": "dashcam_01.mp4", "duration_s": 24.3,
              "fps": 29.97, "working_fps": 10, "frames": 243,
              "width": 1920, "height": 1080, "codec": "h264" }
}
```

### 6.3 `GET /api/v1/jobs/{id}/results`

```json
{
  "job_id": "7c9e…",
  "model_version": "prod-2026-12-01-a1b2c3d",
  "detector_version": "fasterrcnn_resnet50_fpn-coco-v1",
  "source": { "duration_s": 24.3, "fps": 29.97, "working_fps": 10, "frames": 243 },
  "tracks": [
    {
      "track_id": 7,
      "label": "Car",
      "confidence": 0.94,
      "uncertain": false,
      "class_probabilities": { "Car": 0.94, "Van": 0.05, "Truck": 0.01,
                               "Pedestrian": 0.0, "Cyclist": 0.0 },
      "first_frame": 12, "last_frame": 198,
      "windows_classified": 4,
      "detector_confidence_mean": 0.88
    }
  ],
  "summary": { "Car": 11, "Van": 2, "Truck": 0, "Pedestrian": 3, "Cyclist": 1 }
}
```

**One entry per track, not per frame.** The model classifies a whole tracklet; a per-frame label would be invented after the fact.

`confidence` is the classifier's averaged softmax maximum. `detector_confidence_mean` is a different quantity and must never be conflated with it.

## 7. Errors — RFC 7807

```json
{
  "type": "https://roadscene.example/errors/duration-exceeded",
  "title": "Video too long",
  "status": 422,
  "code": "DURATION_EXCEEDED",
  "detail": "Video is 4 min 20 s. The maximum is 2 min.",
  "instance": "/api/v1/jobs/7c9e…"
}
```

| Code | HTTP | Condition |
|---|---|---|
| `VALIDATION_ERROR` | 422 | Malformed request body |
| `NOT_A_VIDEO` | 422 | No readable video stream |
| `UNSUPPORTED_CODEC` | 422 | Codec outside the accepted set |
| `FILE_TOO_LARGE` | 413 | Exceeds size cap |
| `DURATION_EXCEEDED` | 422 | Exceeds duration cap |
| `UPLOAD_INCOMPLETE` | 409 | Object missing or size mismatch |
| `QUOTA_EXCEEDED` | 429 | Per-user limit reached |
| `JOB_NOT_FOUND` | 404 | Unknown id **or not owned by the caller** |
| `JOB_NOT_READY` | 409 | Results requested before completion |
| `INFERENCE_FAILED` | 500 | Unexpected worker error |
| `UNAUTHENTICATED` | 401 | Missing or expired token |

`JOB_NOT_FOUND` deliberately covers both unknown and unowned. Whether an id exists is itself information.

## 8. Polling

The client polls `GET /jobs/{id}` on a backoff from 2 s to 10 s, stopping at a terminal state. Websockets are not used: a job runs for minutes and polling survives reconnects with no server-side session state.

## 9. Internal integrations

| System | Protocol | Notes |
|---|---|---|
| PostgreSQL | TCP, SQLAlchemy | Pooled; credentials from environment |
| Redis | TCP, Celery | Broker and result backend; not durable state |
| Object store | S3 API | Private buckets; presigned URLs only |
| Worker | Celery over Redis | Fire-and-forget; progress written to the database, not returned through the broker |

## 10. External integrations

None at v1. No third-party API is called, and no user content leaves the deployment. Stated explicitly because it is a meaningful privacy property of the system, given that uploads may contain identifiable people and locations.

## 11. Non-functional API requirements

| # | Requirement |
|---|---|
| NFA1 | All responses JSON, UTF-8 |
| NFA2 | List endpoints paginated by default, with a maximum page size |
| NFA3 | Every response carries a request id, echoed in logs |
| NFA4 | CORS allow-lists the known frontend origin; never `*` with credentials |
| NFA5 | Rate limits on auth endpoints and on job creation |
| NFA6 | `model_version` present on every result |
| NFA7 | Timestamps ISO 8601 in UTC |
| NFA8 | OpenAPI schema served; interactive docs disabled in production |

## 12. Reserved for later

API keys for programmatic access — the `api_keys` table is designed in [`10-database-requirements.md`](10-database-requirements.md) but no endpoint uses it at v1. Recorded so the schema decision is traceable rather than mysterious.

## 13. Open questions

| # | Question |
|---|---|
| OQ-09-A | Whether per-frame boxes ship inline or behind a separate paginated endpoint — a long track makes the payload large |
| OQ-09-B | Quota values: jobs per day, concurrent jobs, total storage |
| OQ-09-C | Presigned URL expiry windows |

---

**Previous:** [`08-uiux-requirements.md`](08-uiux-requirements.md) · **Next:** [`10-database-requirements.md`](10-database-requirements.md)
