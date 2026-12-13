# 01 — Project Brief

| | |
|---|---|
| **Document** | Project Brief |
| **Project** | Roadscene Analyser *(working title — see OQ-01-A)* |
| **Version** | 0.1 — Draft |
| **Date** | 2026-12-13 |
| **Owner** | Kumbirai Shonhiwa |
| **Status** | Draft for review |
| **Context file** | [`.claude/context/00-product-decisions.md`](../../.claude/context/00-product-decisions.md) |

### Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-13 | K. Shonhiwa | Initial draft |

---

## 1. Purpose

This brief defines the business problem, the objective and the expected outcome for building a web application on top of the existing KITTI tracklet classification model held in this repository.

## 2. Background

The repository contains a working, measured machine-learning pipeline: a 3D ResNet-18 (Kinetics-400 pretrained) over clips of per-object image crops, fused with a geometry and motion branch, through a dilated Temporal FPN and a stacked bidirectional LSTM. It classifies a tracked object as one of **Car, Van, Truck, Pedestrian or Cyclist**.

Measured under leave-one-video-out cross-validation across nine KITTI sequences (`runs/cv_temporal_fpn_bilstm.json`):

| Metric | Value |
|---|---|
| Pooled accuracy, n = 293 | 0.922 |
| Macro F1, fold mean ± sd | 0.847 ± 0.149 |
| Majority-class baseline | 0.802 |

The model exists only as a research pipeline driven from the command line. It has no interface, no deployment, and no way for anyone other than its author to use it.

## 3. Business problem

**The asset is unusable by anyone who cannot run Python on a GPU.** Demonstrating the work currently means sharing a repository and a set of JSON files. There is no way to show the model working on footage a reviewer, client or employer brings themselves.

There is a second, harder problem underneath it, and this brief states it rather than deferring it:

> **The model classifies objects it is given. It does not find them.**

It requires ground-truth 3D bounding boxes from KITTI annotation files, KITTI camera-to-LiDAR calibration, and tracklets already linked across frames. An uploaded video provides none of these. The gap between "we have a classifier" and "a user can upload a video" is a detector, a tracker, and a retrain of the geometry branch — not an interface.

## 4. Objective

Deliver a web application in which an authenticated user uploads road or dashcam footage and receives it back annotated, with each detected object tracked across frames and assigned one of the five classes, together with a confidence score and a downloadable structured result.

### Supporting objectives

1. Close the capability gap by adding detection and tracking stages, and by retraining the geometry branch on features derivable from 2D boxes.
2. Preserve the integrity of the measured results. No figure is published that was not produced by a run recorded in `runs/`.
3. Produce a deliverable that can be deployed, handed over and operated by someone other than its author.

## 5. Expected outcome

| Outcome | Measure of success |
|---|---|
| A deployed, authenticated web application | A user can register, upload a video and retrieve results without developer assistance |
| An end-to-end inference pipeline | Detection → tracking → classification runs unattended on uploaded footage |
| A retrained model that works without LiDAR | Leave-one-video-out performance on 2D pseudo-geometry measured and published against the 0.847 ± 0.149 baseline |
| Operable by a third party | Deployment, configuration and recovery documented and demonstrated |
| Honest performance communication | Confidence surfaced in the interface; known limitations stated in-product, not only in documentation |

## 6. Scope summary

**In:** upload and validation, detection, tracking, tracklet classification, annotated video output, structured results, user accounts with private data, deployment on a single GPU host.

**Out:** real-time or streaming inference, 3D localisation or distance estimation, classes beyond the five, object re-identification across videos, mobile applications.

Full treatment in [`04-scope-document.md`](04-scope-document.md).

## 7. Principal risks

| # | Risk | Impact | Response |
|---|---|---|---|
| R1 | Model does not generalise beyond KITTI road scenes | High | Scope product to road/dashcam footage; surface confidence; flag out-of-domain input |
| R2 | 2D pseudo-geometry performs materially worse than LiDAR geometry | High | Measure before committing; accept and publish a lower figure rather than concealing it |
| R3 | Detector boxes are noisier than the ground-truth boxes used in training | Medium | Box-jitter augmentation during retrain; measure the gap explicitly |
| R4 | Severe class imbalance — 7 Trucks and 9 Cyclists in the entire training set | High | Class weighting retained; set expectations in-product; treat rare-class accuracy as unproven |
| R5 | Single GPU is a throughput ceiling | Medium | Async queue from the outset; document the scale-out path |
| R6 | Unmeasured work remains — end-to-end fine-tuning was never completed | Medium | Resolve before the production fit, or state the limitation |

## 8. Constraints

- 293 training tracklets in total; no budget assumed for new labelling
- Development hardware is a 6 GB RTX 3050
- Detector must be permissively licensed, ruling out AGPL-licensed YOLO distributions
- The five-class vocabulary is fixed without a retrain

## 9. Stakeholders

| Role | Responsibility |
|---|---|
| Project owner | Kumbirai Shonhiwa — direction, acceptance, prioritisation |
| Implementation | Development with AI assistance, governed by `.claude/context/` |
| Reviewer / client | Reviews documentation and accepts deliverables |

## 10. Open questions

| # | Question | Blocks |
|---|---|---|
| OQ-01-A | Final product name | Branding, domain, UI copy |
| OQ-01-B | Maximum video duration and file size | Technical Specification, Project Plan |
| OQ-01-C | Is this a portfolio and academic deliverable, or a commercial product? | Statement of Work, Security scope |
| OQ-01-D | Is the annotated video required at v1, or is JSON sufficient? | Scope, Project Plan |

---

**Next:** [`02-business-requirements.md`](02-business-requirements.md)
