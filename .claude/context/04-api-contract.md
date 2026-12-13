# Context: API contract

The HTTP surface. Keep this file and `docs/project/09-api-integration-requirements.md` in step.

---

## Decisions

### D-04-1 — Shape

REST over JSON, FastAPI, versioned under `/api/v1`. OpenAPI generated from Pydantic models and served at `/api/v1/openapi.json` — the schema is produced from the code, never hand-maintained.

### D-04-2 — Job lifecycle

```
created ──▶ uploaded ──▶ queued ──▶ processing ──▶ completed
   │            │            │           │
   └────────────┴────────────┴───────────┴────▶ failed
                                               cancelled
```

`created` is issued with the presigned upload URL. The client confirms the upload to reach `uploaded`. Terminal states are `completed`, `failed`, `cancelled`.

### D-04-3 — Endpoints

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/auth/register` | Create account |
| `POST` | `/api/v1/auth/login` | Obtain token |
| `POST` | `/api/v1/auth/refresh` | Refresh token |
| `POST` | `/api/v1/auth/logout` | Revoke |
| `GET` | `/api/v1/me` | Current user |
| `POST` | `/api/v1/jobs` | Create job, returns presigned upload target |
| `POST` | `/api/v1/jobs/{id}/complete` | Confirm upload, enqueue |
| `GET` | `/api/v1/jobs` | List own jobs, paginated |
| `GET` | `/api/v1/jobs/{id}` | Status and progress |
| `DELETE` | `/api/v1/jobs/{id}` | Cancel if active, else delete job and artefacts |
| `GET` | `/api/v1/jobs/{id}/results` | Per-track classifications |
| `GET` | `/api/v1/jobs/{id}/video` | Presigned URL for the annotated video |
| `GET` | `/api/v1/health` | Liveness |
| `GET` | `/api/v1/health/ready` | DB, Redis, store, model loaded |

### D-04-4 — Results payload

One entry per **track**, not per frame (D-00-5):

```json
{
  "job_id": "…",
  "model_version": "prod-2026-12-01-a1b2c3d",
  "source": { "duration_s": 24.3, "fps": 29.97, "working_fps": 10, "frames": 243 },
  "tracks": [
    {
      "track_id": 7,
      "label": "Car",
      "confidence": 0.94,
      "class_probabilities": { "Car": 0.94, "Van": 0.05, "Truck": 0.01,
                               "Pedestrian": 0.0, "Cyclist": 0.0 },
      "first_frame": 12,
      "last_frame": 198,
      "windows_classified": 4,
      "boxes": [ { "frame": 12, "x": 410, "y": 221, "w": 86, "h": 64,
                   "detector_confidence": 0.88 } ]
    }
  ],
  "summary": { "Car": 11, "Van": 2, "Truck": 0, "Pedestrian": 3, "Cyclist": 1 }
}
```

`confidence` is the classifier's softmax maximum, averaged across windows. `detector_confidence` is separate and must never be conflated with it.

### D-04-5 — Progress reporting

`GET /jobs/{id}` returns a coarse stage and a percentage:

```json
{ "status": "processing", "stage": "detecting", "progress": 0.42,
  "stages": ["validating","decoding","detecting","tracking","classifying","annotating"] }
```

Video analysis takes minutes. A progress bar that only moves at the end will be read as a hang.

### D-04-6 — Errors

RFC 7807 problem details, with a stable machine-readable `code`:

```json
{ "type": "https://…/errors/unsupported-codec", "title": "Unsupported codec",
  "status": 422, "code": "UNSUPPORTED_CODEC",
  "detail": "Detected codec 'av1' is not supported.", "instance": "/api/v1/jobs/…" }
```

Codes to define: `UNSUPPORTED_CODEC`, `FILE_TOO_LARGE`, `DURATION_EXCEEDED`, `NOT_A_VIDEO`, `UPLOAD_INCOMPLETE`, `QUOTA_EXCEEDED`, `JOB_NOT_FOUND`, `JOB_NOT_READY`, `INFERENCE_FAILED`.

### D-04-7 — Polling, not websockets

The client polls `GET /jobs/{id}` on a backoff (2 s rising to 10 s). Websockets are not justified for a job that takes minutes, and polling survives reconnects without state.

---

## Constraints

- **C-04-1** Every job-scoped endpoint verifies ownership. A job belonging to another user returns **404**, not 403 — do not leak existence.
- **C-04-2** No endpoint returns a raw object-store path. Only short-lived presigned URLs.
- **C-04-3** The API never performs inference and never blocks on the worker.
- **C-04-4** `model_version` appears on every result so an accuracy question can be traced to a checkpoint.
- **C-04-5** Breaking changes require a new path version. Additive fields do not.
- **C-04-6** List endpoints are paginated by default. A user with 500 jobs must not be able to request them all at once.

---

## Open questions

- **OQ-04-1** Whether `boxes` ship inline (large for long tracks) or behind a separate endpoint.
- **OQ-04-2** Per-user quotas: jobs per day, concurrent jobs, total storage.
- **OQ-04-3** Session cookies vs bearer JWT — see `07-security.md`.

---

## Where this came from

`docs/project/09-api-integration-requirements.md`.
