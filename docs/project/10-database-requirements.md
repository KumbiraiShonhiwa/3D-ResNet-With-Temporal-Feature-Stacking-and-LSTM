# 10 — Database Requirements

| | |
|---|---|
| **Document** | Database Requirements |
| **Project** | Roadscene Analyser *(working title)* |
| **Version** | 0.1 — Draft |
| **Date** | 2026-12-13 |
| **Owner** | Kumbirai Shonhiwa |
| **Status** | Draft for review |
| **Context file** | [`.claude/context/06-data-and-db.md`](../../.claude/context/06-data-and-db.md) |

### Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-13 | K. Shonhiwa | Initial draft |

---

## 1. Purpose

Defines the data structures, their relationships, and the rules governing storage, retention and deletion.

## 2. Principles

| # | Principle |
|---|---|
| DP1 | Every table holding user content reaches `users` by a foreign key — ownership lives in the schema, not only in application code |
| DP2 | Binary content lives in object storage; the database holds metadata and references |
| DP3 | Timestamps are `timestamptz` in UTC; formatting is the client's problem |
| DP4 | Cascade behaviour is explicit on every foreign key |
| DP5 | Migrations are versioned, reversible where possible, and never run automatically at application start |

## 3. Entity relationships

```
users 1───∞ jobs 1───∞ tracks 1───∞ track_boxes
  │
  └───∞ api_keys        (reserved, unused at v1)
```

## 4. Tables

### 4.1 `users`

| Column | Type | Notes |
|---|---|---|
| `id` | uuid PK | |
| `email` | citext unique not null | Case-insensitive |
| `password_hash` | text not null | Argon2id |
| `role` | text not null default `'user'` | `user` \| `admin` |
| `is_active` | boolean not null default true | |
| `created_at` | timestamptz not null | |
| `last_login_at` | timestamptz | |

Index: unique on `email`.

### 4.2 `jobs`

| Column | Type | Notes |
|---|---|---|
| `id` | uuid PK | |
| `user_id` | uuid FK → `users.id` ON DELETE CASCADE | |
| `status` | text not null | `created` \| `uploaded` \| `queued` \| `processing` \| `completed` \| `failed` \| `cancelled` |
| `stage` | text | `validating` … `annotating` |
| `progress` | numeric(4,3) | 0.000–1.000 |
| `original_filename` | text | Metadata only — **never** used to build a storage key or path |
| `size_bytes` | bigint | |
| `duration_s` | numeric(8,2) | |
| `source_fps` | numeric(6,3) | As uploaded |
| `working_fps` | numeric(6,3) | After resampling — 10 |
| `frame_count` | integer | Frames actually processed |
| `width`, `height` | integer | |
| `codec` | text | |
| `storage_key_source` | text | |
| `storage_key_annotated` | text | |
| `model_version` | text | Recorded, never inferred |
| `detector_version` | text | |
| `error_code` | text | |
| `error_detail` | text | Internal; not returned verbatim to clients |
| `created_at`, `started_at`, `finished_at` | timestamptz | |

Indexes: `(user_id, created_at DESC)` for the dashboard; `(status)` for operational queries.

### 4.3 `tracks`

| Column | Type | Notes |
|---|---|---|
| `id` | uuid PK | |
| `job_id` | uuid FK → `jobs.id` ON DELETE CASCADE | |
| `track_id` | integer not null | Tracker's identifier, unique within the job |
| `label` | text not null | One of the five classes |
| `confidence` | numeric(5,4) not null | Classifier softmax maximum, averaged across windows |
| `uncertain` | boolean not null | Below the display threshold |
| `class_probabilities` | jsonb not null | Full five-class distribution |
| `first_frame`, `last_frame` | integer not null | |
| `windows_classified` | smallint not null | |
| `detector_confidence_mean` | numeric(5,4) | **Distinct from `confidence`** |

Indexes: `(job_id)`; unique `(job_id, track_id)`.

### 4.4 `track_boxes`

| Column | Type | Notes |
|---|---|---|
| `id` | bigserial PK | |
| `track_id` | uuid FK → `tracks.id` ON DELETE CASCADE | |
| `frame_index` | integer not null | Index in the **resampled** 10 fps sequence |
| `x`, `y`, `w`, `h` | integer not null | Pixels, original resolution |
| `detector_confidence` | numeric(5,4) | |

Index: `(track_id, frame_index)`.

**This is the volume table.** A 30-second clip at 10 fps with 15 objects produces up to ~4,500 rows. Acceptable, but it must never be returned unpaginated, and it is the first candidate for a retention sweep — the annotated video already encodes the same information visually.

### 4.5 `api_keys` — reserved

| Column | Type |
|---|---|
| `id` | uuid PK |
| `user_id` | uuid FK → `users.id` ON DELETE CASCADE |
| `key_hash` | text not null |
| `name` | text |
| `created_at`, `last_used_at`, `revoked_at` | timestamptz |

Designed now, unused at v1. No endpoint reads it. Recorded here so its presence in migrations is traceable.

## 5. Object storage layout

```
uploads/{user_id}/{job_id}/source.{ext}
outputs/{user_id}/{job_id}/annotated.mp4
outputs/{user_id}/{job_id}/results.json
thumbnails/{user_id}/{job_id}/{track_id}.jpg
models/{model_version}/checkpoint.pt
```

`user_id` leads every user-content key so a misconfigured policy fails closed and account deletion becomes a single prefix operation.

Storage keys are derived from UUIDs. The uploaded filename is stored as metadata and never used to construct a key, a path or a command.

## 6. Data integrity

| # | Rule |
|---|---|
| DI1 | `status` and `stage` constrained to their enumerated values |
| DI2 | `progress` between 0 and 1 |
| DI3 | `last_frame >= first_frame` |
| DI4 | `label` constrained to the five classes |
| DI5 | Deleting a user cascades to jobs, tracks and boxes |
| DI6 | Deleting a job cascades to its tracks and boxes, and triggers removal of its storage prefix |
| DI7 | Every job in a terminal state has `finished_at` set |

Storage cleanup is **not** transactional with the database. A deletion that removes rows but fails on storage must leave a recoverable record — a reconciliation sweep is required, not optional.

## 7. Retention

| Data | Retention | Rationale |
|---|---|---|
| Source video | Configurable, proposed 30 days | Largest object; sensitive; no longer needed once processed |
| Annotated video | While the job exists | The primary deliverable |
| Results JSON and rows | While the job exists | Small |
| `track_boxes` | While the job exists; sweep candidate | Volume |
| Scratch frames | Deleted at terminal state | Never user-visible |
| Deleted account | All data removed, synchronously where possible | |

Uploaded dashcam footage records identifiable people, vehicles and locations. It is treated as personal data: stated retention, user-initiated deletion, no third-party transmission.

## 8. Migrations

Alembic. One migration per schema change, committed with the code that requires it. Run as an explicit deployment step by a one-shot container, never on application start — concurrent workers racing a schema change is a poor way to discover a problem. Backward-compatible for one release (expand now, contract later) so rollback works. No destructive migration without a documented rollback.

## 9. Backup and recovery

| # | Requirement |
|---|---|
| BR1 | Nightly logical backup of PostgreSQL |
| BR2 | Backups verified by restoring to a clean instance — not by the backup command exiting zero |
| BR3 | Object storage versioning or a separate lifecycle backup |
| BR4 | Documented recovery procedure with a measured restore time |

## 10. Performance expectations

Small by database standards. The dashboard query `(user_id, created_at DESC)` is the hot path. `track_boxes` is the only table expected to grow quickly, and only in proportion to jobs processed.

## 11. Open questions

| # | Question |
|---|---|
| OQ-10-A | Source video retention period |
| OQ-10-B | Whether `track_boxes` stays relational or becomes JSONB on `tracks` |
| OQ-10-C | Soft delete versus hard delete for jobs |
| OQ-10-D | Whether quotas live in the schema or in configuration |

---

**Previous:** [`09-api-integration-requirements.md`](09-api-integration-requirements.md) · **Next:** [`11-security-requirements.md`](11-security-requirements.md)
