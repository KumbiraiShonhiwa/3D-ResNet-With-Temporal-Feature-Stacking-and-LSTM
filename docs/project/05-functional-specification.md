# 05 — Functional Specification

| | |
|---|---|
| **Document** | Functional Specification |
| **Project** | Roadscene Analyser *(working title)* |
| **Version** | 0.1 — Draft |
| **Date** | 2026-12-13 |
| **Owner** | Kumbirai Shonhiwa |
| **Status** | Draft for review |
| **Context files** | [`01-ingestion-pipeline`](../../.claude/context/01-ingestion-pipeline.md), [`02-detection-tracking`](../../.claude/context/02-detection-tracking.md), [`03-model-serving`](../../.claude/context/03-model-serving.md) |

### Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-13 | K. Shonhiwa | Initial draft |

---

## 1. Purpose

Describes how each feature behaves — inputs, processing, outputs, and what happens when things go wrong. Requirements are identified `FS-n` and referenced by [`13-acceptance-criteria.md`](13-acceptance-criteria.md).

## 2. Processing pipeline overview

```
 upload ─▶ validate ─▶ decode @10fps ─▶ detect ─▶ map classes ─▶ track
                                                                   │
                       annotate ◀── classify ◀── crop + geometry ◀─┘
                            │
                            └──▶ persist results ──▶ notify
```

Only "classify" uses the existing model. Every other stage is new.

---

## 3. F1 — Account management

### FS-1.1 Registration
Email and password. Email must be unique and syntactically valid; password minimum 12 characters, checked against a common-password list. On success the user is signed in. On duplicate email the response is deliberately generic — registration must not confirm whether an address is registered.

### FS-1.2 Sign in
Email and password. Failed attempts are rate-limited per IP and per account. The error never distinguishes "unknown email" from "wrong password".

### FS-1.3 Sign out
Revokes the refresh token server-side. A stolen access token remains valid until expiry (15 minutes) by design.

### FS-1.4 Account deletion
Requires password re-entry. Deletes the user, their jobs, results and every stored object under their prefix. Irreversible, and the confirmation says so.

---

## 4. F2 — Upload

### FS-2.1 Pre-upload guidance
Before a file is chosen, the screen states: accepted formats, size and duration limits, the five recognised classes, and that the system is intended for road and dashcam footage.

### FS-2.2 Client-side validation
On selection, and **before any bytes leave the browser**: extension against the accepted list, file size against the cap, and duration read from a local `<video>` element. Failure shows a specific reason and the upload does not begin.

### FS-2.3 Job creation
`POST /jobs` with filename, size and content type returns a job id and a presigned upload target. Status `created`.

### FS-2.4 Transfer
The browser uploads directly to object storage. A byte-level progress bar updates at least every 2 seconds. The user may cancel, which abandons the job and schedules cleanup.

### FS-2.5 Completion
`POST /jobs/{id}/complete` verifies the object exists and its size matches the declaration, moves the job to `queued`, and enqueues the processing task.

### FS-2.6 Server-side validation (in the worker)
Authoritative, before any GPU work. `ffprobe` reads the real container, codec, duration, resolution and frame rate. Any mismatch with the declared values, or any value outside the accepted ranges, fails the job with a specific error code. A client-declared content type is never trusted.

---

## 5. F3 — Decode

### FS-3.1 Frame extraction
The video is decoded once to numbered frames in a job-scoped scratch directory. Audio is discarded.

### FS-3.2 Frame-rate normalisation
Frames are resampled to **10 fps**.

This is behavioural, not incidental. The model was trained on KITTI at 10 Hz, so its 32-frame window spans about 3.2 seconds. Feeding 30 fps frames would compress that window to about 1 second and silently shift the distribution of exactly the velocity and acceleration channels the geometry branch reads. Both the source and working frame rates are recorded so results map back to original timestamps.

### FS-3.3 Bounds
Total decoded frames are capped, derived from the duration limit, and the cap is enforced before decoding starts.

---

## 6. F4 — Detection

### FS-4.1 Per-frame detection
Faster R-CNN (COCO, frozen, `eval()`) runs batched over the decoded frames. Detections below the score threshold (default 0.5) are discarded.

### FS-4.2 Class filtering
Only `car`, `truck`, `bus`, `person`, `bicycle` and `motorcycle` are retained. Everything else is dropped before tracking.

### FS-4.3 Person/bicycle deduplication
A ridden bicycle typically produces overlapping `person` and `bicycle` detections. Where they overlap above an IoU threshold, they are merged into a single box spanning both.

Without this the same cyclist enters tracking twice and is classified twice, which directly damages the product's weakest measured class — Cyclist recall is 0.56 on nine training examples.

### FS-4.4 Detector labels are not results
COCO labels decide only *what to track*. The user never sees them. The project model assigns the class.

---

## 7. F5 — Tracking

### FS-5.1 Association
Detections are linked frame to frame by IoU and motion prediction, each track receiving a stable integer identifier.

### FS-5.2 Occlusion tolerance
A track survives a configurable number of missed frames before termination, so a briefly occluded object is not split into two tracks.

### FS-5.3 Minimum length
Tracks shorter than the minimum (proposed 5 frames) are discarded, not classified. A one- or two-frame track carries no motion signal, and the geometry branch would receive essentially zeros.

### FS-5.4 Output
Per track: identifier, and per frame a box with its detector confidence.

---

## 8. F6 — Crop and feature construction

### FS-6.1 Cropping
For each track, each frame's box is expanded by a **15%** context margin, clipped to the frame, and resized to **112×112**. A box whose clipped side falls below **4 px** marks that frame invalid.

These values mirror `BOX_CONTEXT_MARGIN`, `MIN_BOX_PIXELS` and `CROP_SIZE` in `src/config.py`. Inference preprocessing must match training preprocessing exactly — margin, minimum size, interpolation and channel order — or accuracy degrades with no visible symptom.

### FS-6.2 Normalisation
Crops are normalised with the Kinetics statistics already defined in `src/dataset.py`. These are imported, never retyped.

### FS-6.3 Windowing
Each track is cut into 32-frame windows. Shorter tracks are padded and the padding **masked**, exactly as in training.

### FS-6.4 Pseudo-geometry
17 channels per frame are derived from the 2D boxes — 9 base, 8 motion-derived — as specified in [`03-model-serving.md`](../../.claude/context/03-model-serving.md) and [`06-technical-specification.md`](06-technical-specification.md).

### FS-6.5 Tracks longer than one window
Several evenly spaced windows are classified and their softmax outputs averaged. The number used is recorded on the result. Judging a 30-second track by its first 3.2 seconds would be arbitrary.

---

## 9. F7 — Classification

### FS-7.1 Inference
Windows are batched through the model under `inference_mode` with autocast. Output is a probability distribution over the five classes.

### FS-7.2 Per-track result
One label per track: the highest-probability class after averaging across windows. The full distribution is retained.

### FS-7.3 Low confidence
Below the uncertainty threshold the result is still returned, flagged as uncertain, and presented as "closest match" rather than an assertion. Predictions are never silently dropped for low confidence.

---

## 10. F8 — Annotation

### FS-8.1 Annotated video
Boxes and labels are drawn per frame and re-encoded to H.264 MP4. Each box carries the track's single class and confidence, consistent for the track's whole life.

### FS-8.2 Visual encoding
Class is distinguished by more than colour. Uncertain predictions are visually distinct from confident ones.

---

## 11. F9 — Results

### FS-9.1 Persistence
Job metadata, per-track results and per-frame boxes are written to the database; the annotated video and JSON to object storage. The model version is recorded on the job.

### FS-9.2 Presentation
The results screen shows the annotated video, a per-track table (class, confidence, frame range, duration), and a per-class count summary. Selecting a track seeks the player to its first frame.

### FS-9.3 Export
JSON download per [`04-api-contract.md`](../../.claude/context/04-api-contract.md). Annotated video download via short-lived presigned URL.

---

## 12. F10 — Progress and failure

### FS-10.1 Progress
The job exposes a named stage and a percentage, polled by the client on a backoff from 2 s to 10 s. Stages: validating, decoding, detecting, tracking, classifying, annotating.

### FS-10.2 Failure
A failed job records a stable error code and a human-readable reason, and the user is told what to do about it. A job never completes with an empty result presented as success — zero detections is reported as such, with a note that the footage may be unsuitable.

### FS-10.3 Retry
A failure caused by infrastructure (worker crash, transient storage error) is retried automatically up to a bounded number of attempts. A failure caused by the input is not retried.

### FS-10.4 Cleanup
Scratch directories are removed when a job reaches a terminal state, whether it succeeded or failed.

---

## 13. Error behaviour summary

| Code | Condition | User sees |
|---|---|---|
| `NOT_A_VIDEO` | Probe finds no video stream | "This file is not a video we can read." |
| `UNSUPPORTED_CODEC` | Codec outside the accepted set | Codec named, accepted list given |
| `FILE_TOO_LARGE` | Exceeds size cap | Limit stated |
| `DURATION_EXCEEDED` | Exceeds duration cap | Limit stated |
| `UPLOAD_INCOMPLETE` | Object missing or size mismatch at completion | Prompt to re-upload |
| `QUOTA_EXCEEDED` | Per-user limit reached | Limit and reset time |
| `INFERENCE_FAILED` | Unexpected worker error | Generic message, support reference; details logged, not exposed |
| *(no error)* | Zero objects detected | Completed with an empty result and an explanation |

---

## 14. Open questions

| # | Question |
|---|---|
| OQ-05-A | Minimum track length (FS-5.3) |
| OQ-05-B | Detection score threshold and person/bicycle merge IoU (FS-4.1, FS-4.3) |
| OQ-05-C | Uncertainty threshold (FS-7.3) |
| OQ-05-D | Number of windows per long track (FS-6.5) |
| OQ-05-E | Whether detection runs on every frame or every Nth with interpolation |

---

**Previous:** [`04-scope-document.md`](04-scope-document.md) · **Next:** [`06-technical-specification.md`](06-technical-specification.md)
