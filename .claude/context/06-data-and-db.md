# Context: Data and database

PostgreSQL schema, object-store layout, retention.

---

## Decisions

### D-06-1 — Tables

```
users         id, email (unique, citext), password_hash, created_at,
              last_login_at, is_active, role

jobs          id, user_id → users, status, stage, progress,
              original_filename, size_bytes, duration_s, source_fps,
              working_fps, frame_count, width, height, codec,
              storage_key_source, storage_key_annotated,
              model_version, detector_version,
              created_at, started_at, finished_at,
              error_code, error_detail

tracks        id, job_id → jobs, track_id (per-job integer),
              label, confidence, class_probabilities (jsonb),
              first_frame, last_frame, windows_classified,
              detector_confidence_mean

track_boxes   id, track_id → tracks, frame_index,
              x, y, w, h, detector_confidence

api_keys      id, user_id → users, key_hash, name, created_at,
              last_used_at, revoked_at          -- reserved, not v1
```

### D-06-2 — `track_boxes` is the volume table

A 30-second clip at 10 fps with 15 objects produces up to ~4,500 rows per job. Acceptable, but it means:

- Index `(track_id, frame_index)`
- Never return it unpaginated
- It is the first candidate for a retention sweep, since the annotated video already encodes the same information visually

An alternative is storing boxes as a JSONB blob on `tracks`. Rejected for v1: queryable rows are worth more during development, and the volume is manageable. Revisit if it hurts.

### D-06-3 — Ownership is enforced in the schema, not only in code

Every user-facing table reaches `users` by a foreign key. Every query filters on it. Application-level checks are the second line, not the first.

### D-06-4 — Object-store layout

```
uploads/{user_id}/{job_id}/source.{ext}
outputs/{user_id}/{job_id}/annotated.mp4
outputs/{user_id}/{job_id}/results.json
thumbnails/{user_id}/{job_id}/{track_id}.jpg
```

`user_id` in the key path makes a misconfigured policy fail closed and makes bulk deletion on account closure a prefix operation.

### D-06-5 — Migrations

Alembic, one migration per schema change, committed with the code that needs it. Migrations run as a deployment step, never automatically on application start — concurrent workers racing a schema change is a bad way to find out.

### D-06-6 — Retention

- Source video: deleted after a configurable period (proposed 30 days)
- Annotated output and results: retained while the job exists
- Deleting a job removes its rows and its object-store prefix
- Deleting an account removes everything, synchronously where possible, as a queued job where not
- Scratch directories are deleted when the job reaches a terminal state

### D-06-7 — `model_version` on every job

Stored, never inferred. A question about why two videos classified differently must be answerable six months later.

---

## Constraints

- **C-06-1** No table holding user content lacks a path to `users`.
- **C-06-2** Passwords are Argon2id hashes. Never reversible, never logged.
- **C-06-3** Cascade behaviour is explicit on every foreign key.
- **C-06-4** Timestamps are `timestamptz` in UTC. Formatting is the client's problem.
- **C-06-5** Monetary and probability values are never floats where exactness matters; `class_probabilities` is JSONB and is for display, with `confidence` stored as a numeric column for sorting.
- **C-06-6** No destructive migration without a documented rollback.

---

## Open questions

- **OQ-06-1** Retention period for source video (links to OQ-01-3).
- **OQ-06-2** Whether to keep `track_boxes` relational or move to JSONB.
- **OQ-06-3** Soft delete vs hard delete for jobs.
- **OQ-06-4** Whether per-user quotas live in the schema or in config.

---

## Where this came from

`docs/project/10-database-requirements.md`.
