# Context: Model serving and the retrain

The 2D pseudo-geometry specification, the retrain protocol, and how the model is loaded and run in the worker.

---

## Decisions

### D-03-1 — 2D pseudo-geometry: exactly 17 channels

Keep `config.NUM_GEOMETRY_FEATURES = 17` so `geometry_encoder`, the 192-channel fusion and every downstream dimension are untouched. The architecture does not change; only what feeds the geometry branch does.

**9 base channels**, per frame, from the box `(u_min, v_min, u_max, v_max)` in pixels, normalised by frame width/height:

| # | Channel | Definition |
|---|---|---|
| 1 | `cx` | box centre x / frame width |
| 2 | `cy` | box centre y / frame height |
| 3 | `w` | box width / frame width |
| 4 | `h` | box height / frame height |
| 5 | `area` | `w * h` |
| 6 | `aspect` | `w / max(h, eps)` |
| 7 | `y_bottom` | `v_max` / frame height — ground contact, the strongest monocular depth cue |
| 8 | `scale_proxy` | `1 / max(h, eps)`, clipped — inverse height as a distance proxy |
| 9 | `confidence` | detector score; **1.0 during training**, where boxes are ground truth |

**8 derived channels**, following the existing `derive_motion_features` pattern (first differences, zero-filled at index 0):

| # | Channel | Definition |
|---|---|---|
| 10–11 | `vx, vy` | first difference of `cx, cy` |
| 12 | `speed` | `‖(vx, vy)‖` |
| 13–14 | `ax, ay` | first difference of `vx, vy` |
| 15 | `accel` | `‖(ax, ay)‖` |
| 16–17 | `dw, dh` | first difference of `w, h` — scale change, i.e. approach or recession |

Standardisation stays as it is: mean and standard deviation computed over **training tracklets only** (`compute_geometry_stats`), and padded steps zeroed after normalising.

### D-03-2 — `build_crop_cache` must persist the 2D box

`src/dataset.py` already computes the projected, expanded, clipped 2D box but saves only the crop. Add a `boxes` array `(L, 4)` and the frame dimensions to the `.npz`, so pseudo-geometry can be derived without re-projecting. This is a **required, small change to existing code** and the only one this plan touches in `src/`.

Rebuild the cache after the change (`build_crop_cache(overwrite=True)`, ~100 s).

### D-03-3 — Retrain protocol

- Same nine sequences, same 293 tracklets, same leave-one-video-out protocol
- Geometry branch fed from the new 17 channels instead of the LiDAR ones
- Report against the current baseline: **0.847 ± 0.149** fold-mean macro F1, **0.922** pooled accuracy
- Expect a drop. The LiDAR channels carry metric 3D size, which genuinely separates Van from Truck; 2D boxes do not. A drop is an honest finding, not a bug to tune away.

### D-03-4 — Box-jitter augmentation

Training boxes are ground truth; inference boxes come from a detector and are noisier, sometimes badly. Without mitigation the model meets a distribution at inference it never saw in training.

During retrain, jitter each box by a random perturbation of its centre and size (proposed: ±5% of width/height, resampled per window) before cropping and before deriving pseudo-geometry. Set `confidence` to a sampled value rather than 1.0 so the channel is not a constant the model learns to ignore.

### D-03-5 — A deployable checkpoint does not currently exist

Worth stating plainly: **no training mode produces a model the application can load.** `--mode cv` and `--mode ablation` train a model per fold and discard it; only `--mode end2end` writes `runs/end2end_model.pt`, and that path has never been run to completion. `*.pt` is also gitignored.

The application needs a new mode — `--mode production` — that trains one model on **all nine sequences** with the agreed configuration and saves a versioned checkpoint containing `state_dict`, `geometry_stats`, head name, class map and a training-run identifier. Cross-validation remains the honest estimate of its performance; the production model is simply fitted on everything.

### D-03-6 — Inference in the worker

Load once per worker process, not per task. Hold the detector and the classifier as module-level singletons on the GPU. Run under `torch.inference_mode()` with autocast. Batch windows across tracks.

---

## Constraints

- **C-03-1** `NUM_GEOMETRY_FEATURES` stays 17. If a channel proposal changes, replace one — do not change the count.
- **C-03-2** Preprocessing must match training exactly. See C-02-2 and C-02-3.
- **C-03-3** The mask is load-bearing. Padded steps must be zeroed on both branches, the LSTM packed to true lengths, pooling masked. All of this already works in `src/lstm_head.py` — do not bypass it.
- **C-03-4** Checkpoints are versioned and immutable. A result row records which checkpoint produced it, so an accuracy change is attributable.
- **C-03-5** Peak VRAM on the dev card (6 GB) must stay within budget with both models loaded. The classifier alone measured 0.63 GB at batch size 4; the detector is the larger unknown.
- **C-03-6** No metric derived from the retrain enters a document until it is written to `runs/`.

---

## Open questions

- **OQ-03-1** Jitter magnitude and confidence sampling distribution — tune against measured robustness.
- **OQ-03-2** Whether to run the production fit with the frozen backbone or complete the staged fine-tune first. The fine-tune has never been run; it may be worth resolving that gap before fitting the production model.
- **OQ-03-3** Inference batch size on the target GPU.
- **OQ-03-4** Whether `confidence` earns its channel, or whether a tenth geometric feature would serve better.

---

## Where this came from

`docs/project/06-technical-specification.md`, `07-software-architecture.md`.
