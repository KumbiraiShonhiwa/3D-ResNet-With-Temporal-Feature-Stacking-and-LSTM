# 06 — Technical Specification

| | |
|---|---|
| **Document** | Technical Specification |
| **Project** | Roadscene Analyser *(working title)* |
| **Version** | 0.1 — Draft |
| **Date** | 2026-12-13 |
| **Owner** | Kumbirai Shonhiwa |
| **Status** | Draft for review |
| **Context files** | [`03-model-serving`](../../.claude/context/03-model-serving.md), [`02-detection-tracking`](../../.claude/context/02-detection-tracking.md) |

### Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-13 | K. Shonhiwa | Initial draft |

---

## 1. Purpose

Defines technical expectations and constraints: the stack, the machine-learning changes required, and the limits the implementation must respect.

## 2. Technology stack

| Layer | Technology | Version | Rationale |
|---|---|---|---|
| Language (backend) | Python | 3.12 | Matches the existing pipeline; worker imports `src/` directly |
| API framework | FastAPI | latest stable | Async, Pydantic validation, OpenAPI generated from code |
| ASGI server | Uvicorn | latest stable | |
| Task queue | Celery | 5.x | Mature, well understood |
| Broker / backend | Redis | 7.x | Broker and result backend |
| Database | PostgreSQL | 16 | Relational integrity for ownership |
| ORM / migrations | SQLAlchemy 2.x / Alembic | | |
| Object storage | S3-compatible | MinIO locally | Private buckets, presigned access |
| ML framework | PyTorch | 2.7.1 + cu118 | Already pinned in `requirements.txt` |
| Vision | torchvision | 0.22.1 + cu118 | Supplies both `r3d_18` and the detector |
| Video I/O | ffmpeg / ffprobe | 6.x | Decode, probe, re-encode |
| Frontend | React + Vite + TypeScript | | |
| Containerisation | Docker + Compose | | |

### 2.1 Why the worker imports `src/` directly

No serving boundary, no export step, no second copy of preprocessing to drift out of sync with training. The worker is the same Python process family as the training code, which is what makes the preprocessing-parity test (AC-5.3) possible at all.

## 3. Machine-learning changes

### 3.1 The problem

The model's geometry branch consumes 17 channels derived from the LiDAR box pose: `tx, ty, tz, rx, ry, rz, w, h, l` plus eight motion channels. An uploaded video has no LiDAR, no calibration and no 3D box.

### 3.2 2D pseudo-geometry — 17 channels

`config.NUM_GEOMETRY_FEATURES` stays **17**, so `geometry_encoder`, the 192-channel fusion and every downstream dimension are untouched. The architecture does not change; only what feeds the geometry branch does.

**Base channels (9)** — from the box `(u_min, v_min, u_max, v_max)` in pixels, normalised by frame dimensions:

| # | Channel | Definition |
|---|---|---|
| 1 | `cx` | centre x ÷ frame width |
| 2 | `cy` | centre y ÷ frame height |
| 3 | `w` | box width ÷ frame width |
| 4 | `h` | box height ÷ frame height |
| 5 | `area` | `w × h` |
| 6 | `aspect` | `w ÷ max(h, ε)` |
| 7 | `y_bottom` | `v_max` ÷ frame height — ground contact, the strongest monocular depth cue available |
| 8 | `scale_proxy` | `1 ÷ max(h, ε)`, clipped — inverse height as a distance proxy |
| 9 | `confidence` | detector score; 1.0 in training, where boxes are ground truth |

**Derived channels (8)** — first differences, zero-filled at index 0, following the existing `derive_motion_features` pattern:

| # | Channel | Definition |
|---|---|---|
| 10–11 | `vx, vy` | Δ`cx`, Δ`cy` |
| 12 | `speed` | ‖(`vx`, `vy`)‖ |
| 13–14 | `ax, ay` | Δ`vx`, Δ`vy` |
| 15 | `accel` | ‖(`ax`, `ay`)‖ |
| 16–17 | `dw, dh` | Δ`w`, Δ`h` — scale change, i.e. approach or recession |

### 3.3 What is lost, and why we accept it

The LiDAR channels carry **metric 3D size in metres**. A Van and a Truck differ measurably in width, height and length; in a 2D box they differ mostly in apparent size, which is confounded with distance. Van is already the weakest vehicle class (AP 0.664, and 15 of 23 total errors are Car↔Van).

**Expect a drop.** It will be measured and published, not tuned away.

### 3.4 Required change to existing code

`src/dataset.py` → `build_crop_cache` already computes the projected, expanded, clipped 2D box but persists only the crop. It must additionally persist:

- `boxes` — `(L, 4)` array of the clipped box per frame
- `frame_size` — `(width, height)` for normalisation

The cache is then rebuilt (`build_crop_cache(overwrite=True)`, ~100 s). This is the only change this project makes to the existing pipeline.

### 3.5 Box-jitter augmentation

Training boxes are ground truth; inference boxes come from a detector. Without mitigation the model meets a distribution at inference it never saw in training.

During retraining, each box is perturbed before cropping and before pseudo-geometry derivation — centre and size jittered by a random fraction (proposed ±5%, resampled per window), and `confidence` sampled rather than fixed at 1.0 so the channel is not a constant the model learns to ignore.

### 3.6 Production checkpoint

**No current training mode produces a deployable model.** `--mode cv` and `--mode ablation` train per fold and discard; only `--mode end2end` saves `runs/end2end_model.pt`, and that path has never been run to completion.

A new `--mode production` trains one model on all nine sequences and writes a versioned checkpoint containing `state_dict`, `geometry_stats`, head name, class map, training-run identifier and a SHA-256. Cross-validation remains the honest performance estimate; the production model is simply fitted on everything available.

### 3.7 Detector

`torchvision.models.detection.fasterrcnn_resnet50_fpn`, COCO weights, frozen, `eval()`.

**Chosen on licensing grounds.** YOLO (Ultralytics) is faster and more accurate off the shelf but is AGPL-3.0, whose network-use copyleft would oblige source disclosure for a hosted service. Faster R-CNN is BSD-3 via torchvision, already a dependency, and adds no obligation. Recorded here so the trade-off is not silently revisited.

### 3.8 Tracker

Requirements rather than a fixed library: permissive licence (not the AGPL bundle), stable integer identifiers, tolerance of short occlusions, no appearance embedding required. IoU plus Kalman, in the SORT/ByteTrack family. Selection is OQ-06-A.

## 4. Inference constraints

| # | Constraint |
|---|---|
| TC1 | Inference preprocessing must match training preprocessing exactly — margin 0.15, minimum 4 px, 112×112, same interpolation, RGB order, Kinetics normalisation imported from `src/dataset.py` |
| TC2 | Masking is load-bearing: padded steps zeroed on both branches, LSTM packed to true lengths, pooling masked |
| TC3 | Frames resampled to 10 fps to match the training frame rate |
| TC4 | Detector and classifier must co-reside within the GPU memory budget; measured, not assumed |
| TC5 | Models load once per worker process, never per task |
| TC6 | All inference under `torch.inference_mode()` with autocast |

## 5. Performance expectations

| Property | Expectation |
|---|---|
| Dev GPU | RTX 3050, 6 GB — the classifier alone measured 0.63 GB peak at batch size 4 |
| Dominant cost | Per-frame detection, not classification |
| Target | Within 3× real time for accepted durations *(provisional — OQ-03-A)* |
| Worker concurrency | 1 — a single GPU |
| Scaling | Add worker processes on additional GPUs; no code change required |

## 6. Non-functional technical requirements

| # | Requirement |
|---|---|
| NFT1 | All configuration from environment variables, validated at startup by a Pydantic settings model that fails loudly |
| NFT2 | Structured JSON logging with a request identifier |
| NFT3 | Health endpoints distinguishing liveness from readiness |
| NFT4 | Dependencies pinned; new dependencies require a licence check |
| NFT5 | Deterministic seeding retained via the existing `src/utils.set_seed` |
| NFT6 | No code branches on environment; behaviour differs only by configuration |

## 7. Open questions

| # | Question |
|---|---|
| OQ-06-A | Tracker library selection |
| OQ-06-B | Jitter magnitude and confidence sampling distribution |
| OQ-06-C | Whether the staged fine-tune is completed before the production fit |
| OQ-06-D | Inference batch size on the target GPU |
| OQ-06-E | Whether `confidence` earns its channel or a tenth geometric feature would serve better |

---

**Previous:** [`05-functional-specification.md`](05-functional-specification.md) · **Next:** [`07-software-architecture.md`](07-software-architecture.md)
