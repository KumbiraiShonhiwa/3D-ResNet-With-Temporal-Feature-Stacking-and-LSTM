# Context: Deployment and operations

Docker Compose on a single GPU host. Dev on an RTX 3050 (6 GB), production on a single GPU VM. The scale-out path is documented, not built.

---

## Decisions

### D-09-1 — Services

| Service | Image | Notes |
|---|---|---|
| `web` | nginx + built React assets | Static, also reverse-proxies `/api` |
| `api` | Python 3.12 + FastAPI (uvicorn) | No GPU, horizontally scalable |
| `worker` | Python 3.12 + CUDA runtime | **GPU**, the only service needing one |
| `redis` | redis:7 | Celery broker and result backend |
| `postgres` | postgres:16 | Named volume |
| `minio` | MinIO | Local only; real S3 in production |
| `migrate` | same image as `api` | One-shot, runs Alembic, exits |

### D-09-2 — The worker is the constrained resource

One GPU, one worker, concurrency 1. Both the detector and the classifier must be resident on a 6 GB card in dev. Raising concurrency without measuring VRAM will produce OOM failures mid-job.

Celery config: `--concurrency=1`, `--max-tasks-per-child` set so a slow leak cannot accumulate across a long-running process, acknowledgement late so a crashed task is retried rather than lost.

### D-09-3 — Configuration

Twelve-factor: all configuration through environment variables, validated at startup by a Pydantic settings model that fails loudly on a missing or malformed value. `.env.example` lists every variable with empty values and a comment. Never a silent default for a credential.

### D-09-4 — Model artefacts

Checkpoints are **not** committed — `*.pt` is already gitignored and the files are large. They live in the object store under `models/{version}/`, fetched by the worker at startup and cached on a volume, with the SHA-256 verified before load.

The Kinetics-400 backbone download has previously failed an integrity check on a truncated transfer, which is exactly why verification is mandatory rather than advisory.

### D-09-5 — Deployment sequence

1. Build and tag images
2. Push to registry
3. Back up the database
4. Run `migrate` to completion; abort on failure
5. Recreate `api` and `web`
6. Drain and recreate `worker` — let in-flight jobs finish or requeue them
7. Verify `/api/v1/health/ready`
8. Smoke test: upload the fixture clip, confirm a completed job

### D-09-6 — Rollback

Images are tagged by commit SHA, never only `latest`. Rollback re-deploys the previous tag. Migrations must be backward-compatible for one release so the previous image runs against the new schema — expand first, contract a release later.

### D-09-7 — Observability

Structured JSON logs to stdout, collected by the host. Health endpoints distinguishing liveness from readiness. Metrics worth having from day one: job duration by stage, queue depth, GPU memory and utilisation, failure count by error code.

A job that fails must be diagnosable from logs alone, without reproducing it — the source video may have been deleted by then.

---

## Constraints

- **C-09-1** Migrations never run automatically on application start. Concurrent workers racing a schema change is how data gets lost.
- **C-09-2** No secrets in images, in Compose files or in the repository.
- **C-09-3** The worker has no inbound ports exposed.
- **C-09-4** Postgres and MinIO data live on named volumes, never in the container layer.
- **C-09-5** A model checkpoint is never loaded without a verified checksum.
- **C-09-6** Database backup is verified by restoring it, not by the backup command exiting zero.
- **C-09-7** Dev and production differ only in environment and the object-store endpoint. No code branching on environment.

---

## Open questions

- **OQ-09-1** Hosting provider and GPU instance type.
- **OQ-09-2** Backup schedule and retention.
- **OQ-09-3** Whether CI builds and pushes images or deployment builds on the host.
- **OQ-09-4** Domain, TLS certificate issuance and renewal.
- **OQ-09-5** Whether a staging environment exists, or production is the only deployed environment.

---

## Where this came from

`docs/project/17-deployment-plan.md`, `18-handover-requirements.md`.
