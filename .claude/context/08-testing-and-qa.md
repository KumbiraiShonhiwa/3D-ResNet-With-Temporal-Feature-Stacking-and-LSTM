# Context: Testing and QA

Two different problems. Software correctness is testable in the ordinary way. Model quality is statistical and this dataset is small, which changes what a passing gate can honestly mean.

---

## Decisions

### D-08-1 — Layers

| Layer | Tool | Scope |
|---|---|---|
| Unit | pytest | Pure functions: pseudo-geometry derivation, class mapping, window sampling, box expansion |
| Integration | pytest + testcontainers | API against real Postgres, Redis, MinIO |
| Pipeline | pytest, marked slow | A 3-second fixture video end to end through detect → track → classify |
| Model regression | pytest, marked slow | Leave-one-video-out against a stored baseline |
| Frontend | Vitest + Testing Library | Components, upload flow, state handling |
| E2E | Playwright | Register → upload → poll → results, against Compose |

### D-08-2 — Fixtures

- A **3-second, 10 fps synthetic clip** committed to the repo with known object counts, for fast pipeline tests
- One **real KITTI sequence excerpt** for domain-faithful checks
- Deterministic seeds everywhere (`set_seed` already exists in `src/utils.py`)
- Golden-file comparison on pseudo-geometry output, so a preprocessing change cannot drift silently

### D-08-3 — The preprocessing-parity test is the most important test in the suite

Training-time and inference-time crops must be byte-identical for the same box. Assert it directly: take a cached KITTI tracklet, run its stored box through the inference preprocessing path, and compare against the cached crop.

If this test is absent, a margin, interpolation mode or channel-order mismatch will cost accuracy silently — which is precisely the failure class `docs/TEARDOWN.html` documents.

### D-08-4 — Model regression gate, honestly specified

The baseline is **0.847 ± 0.149** fold-mean macro F1 (`runs/cv_temporal_fpn_bilstm.json`). The standard deviation is the whole problem: a drop from 0.847 to 0.80 is well inside normal fold variation and is **not** evidence of regression.

The gate:

- **Fail** if fold-mean macro F1 falls more than one standard deviation below baseline (< 0.698)
- **Warn** on any drop, requiring a human judgement
- **Fail** if any per-class recall reaches 0.0 — that is the collapse-to-majority failure mode, which is categorical rather than statistical
- **Fail** if pooled accuracy drops below the 0.802 majority baseline

Do not write a gate asserting a point target. The data cannot support one.

### D-08-5 — Detector-noise robustness

A dedicated test measures accuracy on ground-truth boxes versus jittered boxes (±5%, ±10%). The gap estimates the cost of real detector error. It is reported, not gated, until there is enough evidence to set a threshold.

### D-08-6 — What CI runs

Per push: lint, type-check, unit, integration. Per PR to main: adds pipeline and frontend tests. Nightly or on demand: model regression and E2E, which need a GPU.

---

## Constraints

- **C-08-1** No test depends on network access or on data outside the repository.
- **C-08-2** Model tests are marked and excluded from the fast path. A 45-minute CV sweep cannot sit in the push loop.
- **C-08-3** Every bug fixed gets a regression test reproducing it first.
- **C-08-4** Test output quoting a metric names the run file it came from.
- **C-08-5** A failing test is never skipped to go green. Fix it or delete it with a stated reason.
- **C-08-6** Coverage is a diagnostic, not a target. No percentage gate.

---

## Open questions

- **OQ-08-1** Whether CI has GPU access, which decides if model regression can be automated or stays manual.
- **OQ-08-2** Jitter magnitudes for D-08-5 (links to OQ-03-1).
- **OQ-08-3** Whether a small human-labelled set of real dashcam footage is created as an out-of-domain check — the only way to measure the risk in C-00-1.

---

## Where this came from

`docs/project/12-testing-qa-requirements.md`, `13-acceptance-criteria.md`.
