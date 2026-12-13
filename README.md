# 3D ResNet with Temporal Feature Stacking and LSTM

Multi-modal **tracklet classification** on the KITTI raw dataset. A 3D ResNet
consumes short clips of per-object image crops, a geometry branch encodes the
LiDAR box pose and its derived motion, and a temporal head — a dilated Temporal
FPN followed by a stacked BiLSTM — classifies the tracklet as one of
**Car, Van, Truck, Pedestrian, Cyclist**.

The repository also contains a self-contained MNIST CNN study (`src/mnist.py`).

---

## Architecture

```
Object crops (T x 112 x 112 x 3)        Tracklet pose (T x 17)
        │                                        │
        ▼                                        ▼
3D ResNet-18 (r3d_18, Kinetics-400)      Conv1D geometry encoder
   spatial pool + temporal resample              │
        │  (T x 512) ──► 1x1 proj (T x 128)      │ (T x 64)
        └──────────────────┬─────────────────────┘
                           ▼
                  concat (T x 192), masked
                           ▼
             Conv1D prefix + BatchNorm
                           ▼
          Temporal FPN  (dilations 1 / 2 / 4, top-down merge)
                           ▼
          BiLSTM(128) → BiLSTM(64), padding-aware
                           ▼
              masked mean → Dense(128) → Dropout(0.5)
                           ▼
                     5-class softmax
```

The geometry branch carries the nine KITTI pose/dimension values
(`tx, ty, tz, rx, ry, rz, w, h, l`) plus eight derived motion channels
(velocity, speed, acceleration, acceleration magnitude).

---

## Dataset reality

This is a small dataset, and the evaluation protocol is built around that fact.
Measured directly from the tracklet XML across the nine sequences:

| Class | Tracklets |
|-------|-----------|
| Car | 235 |
| Van | 30 |
| Pedestrian | 12 |
| Cyclist | 9 |
| Truck | 7 |
| **Total** | **293** |

12,489 tracklet-frames, of which 12,388 (99.2%) yield a usable crop. 130 of the
293 tracklets are shorter than the 32-frame window — the shortest is a single
frame — so short sequences are zero-padded and **masked**, and the recurrent
head is packed so it never consumes padding.

**Video_13 contains no Pedestrian and no Cyclist tracklets.** A single
video-level test split therefore cannot produce meaningful per-class metrics,
which is why the headline protocol is **leave-one-video-out cross-validation**
over all nine sequences, reported as mean ± standard deviation.

---

## Project structure

```
src/
  config.py          # paths, class map, hyperparameters, seed
  calibration.py     # calibration parsing, 3D→2D projection, box corners
  dataset.py         # XML parsing, crop cache builder, TrackletDataset
  model_3dresnet.py  # r3d_18 backbone, staged freezing, full classifier
  lstm_head.py       # Temporal FPN block, BiLSTM head, ablation variants
  train.py           # training loops, cross-validation driver, CLI
  evaluate.py        # metrics, confusion matrices, learning curves
  mnist.py           # the separate MNIST CNN study
  utils.py           # seeding, logging, checkpoint helpers
notebooks/
  KITTI_Model.ipynb  # thin driver over src/
  MNIST_Model.ipynb
docs/
  Technical Reports/ # technical_report_v2.html — current, measured
  TEARDOWN.html      # what the original pipeline got wrong and what replaced it
  Visualisations/    # generated figures
  project/           # documentation for the planned video application
runs/                # measured results as JSON; these back the report
```

---

## Planned application

[`docs/project/`](docs/project/README.md) holds the documentation for a web
application built on this model: users upload road or dashcam footage and
receive objects detected, tracked and classified.

The model is a **tracklet classifier, not a detector** — it is handed
ground-truth 3D boxes with KITTI calibration and LiDAR geometry. An uploaded
video provides none of that, so the application adds a detector and a tracker
upstream and retrains the geometry branch on 2D-derived features. That gap, and
the decisions taken around it, are what those eighteen documents are about.

Operating instructions for implementation live in [`CLAUDE.md`](CLAUDE.md) and
`.claude/context/`.

---

## Installation

```bash
git clone https://github.com/your-username/3D-ResNet-Temporal-Stacking-LSTM.git
cd 3D-ResNet-Temporal-Stacking-LSTM

python -m venv .venv
.venv/Scripts/activate          # Windows;  source .venv/bin/activate on Linux/macOS

pip install torch==2.7.1+cu118 torchvision==0.22.1+cu118 \
    --index-url https://download.pytorch.org/whl/cu118
pip install -r requirements.txt
```

The KITTI sequences are expected under `data/Video_<n>/` with `Video.xml`, the
three `calib_*.txt` files, and a `sequence_images/` directory of PNG frames.

---

## Usage

Build the crop cache once (~100 s for all nine sequences):

```bash
python -c "from src.dataset import build_crop_cache; build_crop_cache(overwrite=True)"
```

Then:

```bash
python -m src.train --mode smoke-test    # one short fold, verifies shapes and VRAM
python -m src.train --mode cv            # leave-one-video-out, headline result
python -m src.train --mode ablation      # all five temporal heads, 9 folds each
python -m src.train --mode end2end       # staged fine-tuning on the canonical split
python -m src.mnist                      # the MNIST study
```

`--mode cv` and `--mode ablation` train on precomputed frozen-backbone features,
so a full nine-fold sweep takes minutes rather than hours. `--mode end2end` runs
the three-stage schedule with augmentation and unfreezes the backbone.

---

## Fine-tuning stages

| Stage | Trainable backbone params | Learning rate |
|-------|---------------------------|---------------|
| 1 | 0 (head only) | 1e-3 |
| 2 | 24,908,800 (`layer4`) | 1e-4 |
| 3 | 31,137,280 (`layer3` + `layer4`) | 3e-5 |

Each stage is a fresh optimisation problem: a new optimiser over a different
parameter set, resuming the previous stage's best checkpoint. Frozen submodules
are held in `eval()` so their BatchNorm running statistics do not keep drifting.

---

## Evaluation

* **Leave-one-video-out CV** across all nine sequences — the headline number,
  reported as mean ± std with per-class metrics pooled across folds.
* **Held-out Video_13** — retained as a secondary result, captioned with the
  fact that two of the five classes are absent from it.
* Per-class average precision is reported as *not measurable* rather than 0.0
  when a split contains no positive example of a class.

---

## Results

Leave-one-video-out over all nine sequences, proposed head
(`temporal_fpn_bilstm`), frozen backbone. Raw output in
`runs/cv_temporal_fpn_bilstm.json`.

| Metric | Value |
|--------|-------|
| Pooled accuracy (n=293) | **0.922** |
| Macro F1, fold mean ± sd | **0.847 ± 0.149** |
| Pooled macro F1 | 0.806 |
| Pooled macro mAP | 0.822 |
| Majority-class baseline | 0.802 |

Per class, pooled across folds:

| Class | Precision | Recall | F1 | AP | Support |
|-------|-----------|--------|----|----|---------|
| Car | 0.97 | 0.96 | 0.96 | 0.978 | 235 |
| Van | 0.70 | 0.77 | 0.73 | 0.664 | 30 |
| Truck | 0.86 | 0.86 | 0.86 | 0.889 | 7 |
| Pedestrian | 0.73 | 0.92 | 0.81 | 0.853 | 12 |
| Cyclist | 0.83 | 0.56 | 0.67 | 0.725 | 9 |

Fifteen of the 23 total errors are Car↔Van confusions. The vehicle and
vulnerable-road-user groups are almost never confused with one another.

### Head ablation

Nine folds each, identical data and schedule; from `runs/ablation.json`.

| Head | Params | Macro F1 (fold mean ± sd) | Pooled acc | Pooled macro F1 | Weighted mAP |
|------|--------|---------------------------|------------|-----------------|--------------|
| `mean_pool_mlp` | 25,349 | 0.743 ± 0.166 | 0.904 | 0.752 | **0.941** |
| `conv1d_only` | 140,805 | 0.722 ± 0.187 | 0.891 | 0.717 | 0.911 |
| `uni_lstm` | 264,837 | 0.829 ± 0.136 | **0.925** | 0.780 | 0.938 |
| `bilstm_no_fpn` | 520,325 | 0.807 ± 0.169 | 0.918 | **0.823** | 0.936 |
| `temporal_fpn_bilstm` | 816,517 | **0.847 ± 0.149** | 0.922 | 0.806 | 0.931 |

**Read this table carefully.** The proposed head leads on fold-mean macro F1,
but by 0.018 against a fold standard deviation of 0.149, and each of the other
three metrics crowns a different variant. With 7 Trucks and 9 Cyclists in the
whole dataset, nine folds cannot resolve differences of that size. The
defensible claim is that all five heads land in the same band and this dataset
cannot separate them.

**Not measured:** end-to-end fine-tuning has only been smoke-tested, so every
number above comes from the frozen backbone; there is no modality ablation; and
each fold is trained once at seed 42, so the standard deviations contain no seed
variance.

The MNIST study (`runs/mnist.json`) reaches 98.55% / 99.18% / 99.53% on the
official 10,000-image test set for `ShallowCNN`, `DualBlockCNN` and
`DeepRegularisedCNN` respectively.

---

## License

MIT License
