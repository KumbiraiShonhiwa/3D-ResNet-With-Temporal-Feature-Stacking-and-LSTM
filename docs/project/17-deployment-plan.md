# 17 — Deployment Plan

| | |
|---|---|
| **Document** | Deployment Plan |
| **Project** | Roadscene Analyser *(working title)* |
| **Version** | 0.1 — Draft |
| **Date** | 2026-12-13 |
| **Owner** | Kumbirai Shonhiwa |
| **Status** | Draft for review |
| **Context file** | [`.claude/context/09-deployment.md`](../../.claude/context/09-deployment.md) |

### Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-13 | K. Shonhiwa | Initial draft |

---

## 1. Purpose

Defines how the application moves into production, how it is configured, and how a bad release is reversed.

## 2. Target topology

Docker Compose on a single GPU host.

| Service | Image | GPU | Scales |
|---|---|---|---|
| `web` | nginx + React build | — | yes |
| `api` | Python 3.12 + FastAPI | — | yes |
| `worker` | Python 3.12 + CUDA runtime | **yes** | limited by GPUs |
| `redis` | redis:7 | — | no |
| `postgres` | postgres:16 | — | no |
| `migrate` | same image as `api` | — | one-shot |

Object storage is MinIO in development and managed S3-compatible storage in production.

## 3. Environments

| Environment | Host | Purpose |
|---|---|---|
| Development | Local, RTX 3050 (6 GB) | Build and test |
| Staging | *TBD — OQ-04-C* | Pre-production verification |
| Production | Single GPU VM (T4 / A10 class) | Live |

Dev and production differ **only** in environment variables and the storage endpoint. No code branches on environment.

## 4. Configuration

All configuration via environment variables, validated at startup by a Pydantic settings model that fails loudly and immediately on a missing or malformed value.

| Group | Variables |
|---|---|
| Database | `DATABASE_URL` |
| Queue | `REDIS_URL`, `CELERY_BROKER_URL` |
| Storage | `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_REGION` |
| Auth | `JWT_SECRET`, `ACCESS_TOKEN_TTL`, `REFRESH_TOKEN_TTL` |
| Model | `MODEL_VERSION`, `MODEL_CHECKPOINT_URI`, `MODEL_SHA256` |
| Limits | `MAX_UPLOAD_BYTES`, `MAX_DURATION_S`, `MAX_FRAMES`, `WORKING_FPS` |
| Inference | `DETECTION_SCORE_THRESHOLD`, `MIN_TRACK_LENGTH`, `UNCERTAINTY_THRESHOLD` |
| App | `ENVIRONMENT`, `LOG_LEVEL`, `CORS_ORIGINS`, `PUBLIC_BASE_URL` |

`.env.example` lists every name with empty values and a comment. **No silent default for any credential.**

## 5. Model artefacts

Checkpoints are **not** committed — `*.pt` is gitignored and the files are large. They live in object storage at `models/{version}/checkpoint.pt`, are fetched by the worker at startup, cached on a volume, and the **SHA-256 verified before load**.

This is not ceremony. The Kinetics-400 backbone download has already failed an integrity check once in this project's history, on a truncated transfer.

## 6. Deployment procedure

| # | Step | Abort condition |
|---|---|---|
| 1 | Build images; tag with the commit SHA | Build failure |
| 2 | Push to registry | Push failure |
| 3 | Run the test suite against the built image | Any failure |
| 4 | **Back up the database**; verify the dump is readable | Backup failure |
| 5 | Run `migrate` to completion | Migration failure — **stop here** |
| 6 | Recreate `api` and `web` | Health check failure → §7 |
| 7 | Drain `worker` — let in-flight jobs finish or requeue | Timeout → force requeue |
| 8 | Recreate `worker`; confirm GPU visibility and model load | Model load or checksum failure → §7 |
| 9 | Verify `/api/v1/health/ready` | Not ready → §7 |
| 10 | Smoke test: upload the fixture clip, confirm completion | Failure → §7 |

Step 4 precedes step 5 without exception.

## 7. Rollback

| Scenario | Action |
|---|---|
| Application fault after deploy | Re-deploy the previous image tag; schema is backward-compatible for one release |
| Migration fault | Apply the down migration if safe; otherwise restore the backup from step 4 |
| Model fault | Set `MODEL_VERSION` to the previous checkpoint; restart the worker — no image rebuild needed |
| Total failure | Restore database backup, re-deploy previous tag, verify with the smoke test |

Images are always tagged by commit SHA, never only `latest`, so "the previous version" is unambiguous.

### 7.1 Migration compatibility rule

Migrations must be backward-compatible for one release — **expand now, contract a release later**. A new column is added nullable; code stops using an old column in one release and the column is dropped in the next. Without this, rollback is impossible the moment a migration runs.

## 8. Operational monitoring

| Signal | Why |
|---|---|
| Job duration by stage | Detects a slow stage before users report it |
| Queue depth | Indicates GPU saturation |
| GPU memory and utilisation | The constrained resource |
| Failure count by error code | Distinguishes bad input from a broken system |
| API latency and error rate | |
| Disk usage on the scratch volume | Decoded frames accumulate if cleanup fails |

Structured JSON logs to stdout, collected by the host. A failed job must be diagnosable **from logs alone** — the source video may have been deleted under the retention policy before anyone investigates.

## 9. Backup and recovery

| # | Requirement |
|---|---|
| B1 | Nightly logical PostgreSQL backup |
| B2 | Backups verified by **restoring to a clean instance** — not by the backup command exiting zero |
| B3 | Object storage versioning or a separate lifecycle backup |
| B4 | Documented recovery procedure with a measured restore time |
| B5 | Recovery rehearsed at least once before handover |

## 10. Scheduled operations

| Task | Frequency | Purpose |
|---|---|---|
| Source video retention sweep | Daily | Delete uploads past the retention period |
| Orphaned object reconciliation | Weekly | Storage deletion is not transactional with the database |
| Stuck job sweep | Hourly | Fail jobs left in `processing` beyond a timeout |
| Scratch cleanup | Hourly | Remove directories missed by a crashed worker |
| Backup | Nightly | |

## 11. Pre-production checklist

- [ ] All Phase 6 tasks complete
- [ ] Acceptance criteria AC-1 to AC-9 pass
- [ ] TLS certificate installed; HTTP redirects to HTTPS
- [ ] Interactive API docs and debug mode disabled
- [ ] Secrets injected from the environment; none in images or the repository
- [ ] Database backup and verified restore demonstrated
- [ ] Model checkpoint uploaded and checksum recorded
- [ ] Rate limits and quotas configured
- [ ] Retention sweep scheduled and tested
- [ ] Log collection confirmed, with no secrets present
- [ ] Rollback rehearsed
- [ ] Smoke test passing in production

## 12. Open questions

| # | Question |
|---|---|
| OQ-17-A | Hosting provider and GPU instance type |
| OQ-17-B | Does a staging environment exist (OQ-04-C)? |
| OQ-17-C | Does CI build and push images, or does the host build? |
| OQ-17-D | Domain, certificate issuance and renewal |
| OQ-17-E | Backup retention schedule |

---

**Previous:** [`16-change-request-process.md`](16-change-request-process.md) · **Next:** [`18-handover-requirements.md`](18-handover-requirements.md)
