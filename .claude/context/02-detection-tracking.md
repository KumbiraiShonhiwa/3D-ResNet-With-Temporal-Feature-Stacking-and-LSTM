# Context: Detection and tracking

The stages that do not exist in `src/` and must be built. They turn frames into tracklets the classifier can consume.

---

## Decisions

### D-02-1 — Detector

`torchvision.models.detection.fasterrcnn_resnet50_fpn` with COCO weights, frozen, `eval()` mode. BSD-3 licensed; see D-00-4 for why not YOLO.

Runs batched over frames on the GPU. Score threshold starts at **0.5**, tunable via config and to be set by measurement, not assumption.

### D-02-2 — COCO to project classes

COCO has 80 classes; we use five. The detector's own labels are used **only to decide what to track**, never as the final answer — the project model assigns the class.

| COCO class | Keep? | Note |
|---|---|---|
| `car` | yes | |
| `truck` | yes | COCO does not separate Van from Truck or Car; our model makes that call |
| `bus` | yes | tracked, then classified; most often lands on Truck |
| `person` | yes | Pedestrian vs Cyclist is our model's job |
| `bicycle`, `motorcycle` | yes | a ridden bicycle is usually detected as both `person` and `bicycle` |
| everything else | no | dropped before tracking |

**The `person` / `bicycle` overlap is the known hard case.** A cyclist generates two overlapping detections. Deduplicate before tracking: where a `person` box overlaps a `bicycle` box above an IoU threshold, merge to a single box spanning both. Getting this wrong guarantees poor Cyclist recall regardless of model quality — and Cyclist recall is already the weakest measured class (0.56 on nine examples).

### D-02-3 — Tracker

A lightweight IoU + Kalman tracker in the SORT/ByteTrack family. Requirements rather than a specific library:

- Permissive licence (**not** the AGPL Ultralytics bundle)
- Assigns a stable integer `track_id`
- Handles short occlusions — keep a track alive for N missed frames before terminating
- No appearance embedding needed; road objects at 10 fps are well separated by motion

Output per track: `track_id`, and per frame a box plus a detector confidence.

### D-02-4 — Tracklet formation

A finished track becomes a tracklet candidate. Mirror the training-time rules in `src/dataset.py` so inference and training agree:

- Expand each box by **15%** context margin (`BOX_CONTEXT_MARGIN`), clip to the frame
- Reject a box whose clipped side is under **4 px** (`MIN_BOX_PIXELS`); mark that frame invalid
- Resize the crop to **112×112**
- Drop a track with **no valid crop at all** (`index_cache` does the same)
- Window to **32 frames** (`TARGET_FRAMES`); pad short tracks and **mask** the padding

### D-02-5 — Tracks longer than 32 frames

Training samples one window per tracklet (window 0 at evaluation). At inference a 30-second clip can produce tracks of hundreds of frames.

**Classify several evenly spaced windows per track and average the softmax outputs.** Cheaper than it sounds, since the backbone dominates cost and windows batch together, and it avoids the arbitrariness of judging a long track by its first 3.2 seconds. Record the number of windows used on the result.

---

## Constraints

- **C-02-1** Detector labels never reach the user as the final class. The project model decides.
- **C-02-2** Inference-time cropping must match training-time cropping exactly — same margin, same minimum size, same resize interpolation, same RGB ordering. A mismatch here is a silent accuracy loss, which is the failure mode this repository's `TEARDOWN.html` is about.
- **C-02-3** Normalisation uses the **Kinetics** statistics already in `src/dataset.py` (`IMAGENET_MEAN = [0.43216, 0.394666, 0.37645]`, `IMAGENET_STD = [0.22803, 0.22145, 0.216989]`) — despite the variable names, these are not the ImageNet values. Import them; do not retype them.
- **C-02-4** Tracks shorter than a configured minimum (proposed: 5 frames) are discarded as noise rather than classified. A 1-frame track carries no motion signal at all.
- **C-02-5** Detector and classifier must not both be resident on a 6 GB card beyond what fits. Measure; load sequentially if needed.

---

## Open questions

- **OQ-02-1** Tracker library choice — needs a licence and accuracy check.
- **OQ-02-2** Detection score threshold and the person/bicycle merge IoU — both require measurement on real footage.
- **OQ-02-3** Minimum track length.
- **OQ-02-4** Whether to run detection on every frame at 10 fps or every Nth frame with tracker interpolation.

---

## Where this came from

`docs/project/05-functional-specification.md`, `06-technical-specification.md`.
