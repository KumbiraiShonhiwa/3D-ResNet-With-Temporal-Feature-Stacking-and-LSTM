# 02 — Business Requirements Document

| | |
|---|---|
| **Document** | Business Requirements Document (BRD) |
| **Project** | Roadscene Analyser *(working title)* |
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

States what the business needs from this project, independent of how it is built. Requirements here are the basis for acceptance.

## 2. Business drivers

| # | Driver | Rationale |
|---|---|---|
| BD1 | Make an existing research asset demonstrable | The model is measured and working but reachable only through a command line |
| BD2 | Prove end-to-end delivery capability | A deployed, documented, operable system evidences more than a notebook |
| BD3 | Establish a foundation for further computer-vision work | Ingestion, queueing, storage and serving are reusable for any future model |
| BD4 | Communicate model performance honestly | The project's own `TEARDOWN.html` documents the cost of published figures that were never measured; the product must not repeat it |

## 3. Business requirements

### 3.1 Functional business requirements

| # | Requirement | Priority |
|---|---|---|
| BR1 | A user shall upload a video file and receive object classifications without technical assistance | Must |
| BR2 | The system shall identify objects in footage and classify each as Car, Van, Truck, Pedestrian or Cyclist | Must |
| BR3 | Each classified object shall carry a confidence value visible to the user | Must |
| BR4 | Results shall be exportable in a structured, machine-readable format | Must |
| BR5 | The system shall return the video annotated with detected objects and their labels | Should |
| BR6 | A user shall access only their own uploads and results | Must |
| BR7 | A user shall delete their own uploads and results | Must |
| BR8 | The system shall state its limitations to the user at the point of use | Must |
| BR9 | The system shall indicate progress during processing | Must |
| BR10 | The system shall retain a history of a user's previous analyses | Should |

### 3.2 Non-functional business requirements

| # | Requirement | Priority |
|---|---|---|
| BR11 | Uploads shall be private to the uploading user and never publicly accessible | Must |
| BR12 | The system shall be deployable and operable by a third party from documentation alone | Must |
| BR13 | The system shall degrade honestly — failure is reported, never silently returned as an empty result | Must |
| BR14 | Processing shall complete within a time a user will tolerate for the length of video accepted | Must |
| BR15 | The system shall record which model version produced each result | Must |

## 4. The capability gap

The BRD states this because it is a cost and risk item, not an implementation detail.

The existing model is a **classifier**, not a detector. It requires inputs that an uploaded video cannot supply:

| Required today | Present in an uploaded MP4 |
|---|---|
| Ground-truth 3D boxes from KITTI `Video.xml` | No |
| KITTI calibration matrices | No |
| 17 geometry channels from the LiDAR box pose | No |
| Objects already linked across frames | No |

Meeting BR1 and BR2 therefore requires three pieces of work beyond building an application:

1. **A detector** to find candidate objects in each frame
2. **A tracker** to link detections into tracklets
3. **A retrain** of the geometry branch on features derivable from 2D boxes

The retrain needs no new labelling: the existing cache-building code already projects each ground-truth 3D box into the image, so the training signal is available from the nine KITTI sequences already held.

## 5. Business risks

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| BR-R1 | Accuracy on user footage falls materially below the measured 0.922 | High | High | Scope to road/dashcam footage; surface confidence; measure on detector boxes before publishing any accuracy claim |
| BR-R2 | Rare-class performance is unreliable | High | Medium | Trained on 7 Trucks and 9 Cyclists; state as a known limitation; never present rare-class accuracy as established |
| BR-R3 | Users expect classes the system does not have | Medium | Medium | State the five-class vocabulary in-product before upload |
| BR-R4 | 2D geometry loses the metric 3D size that separates Van from Truck | High | Medium | Measure the retrain against baseline; accept and publish a lower figure |
| BR-R5 | Uploaded dashcam footage contains identifiable people and locations | High | High | Treat as personal data: private storage, documented retention, user-initiated deletion |
| BR-R6 | Single GPU limits concurrent users | Medium | Medium | Asynchronous queue from the outset; document scale-out |
| BR-R7 | A permissively licensed detector underperforms the AGPL alternative | Medium | Low | Accepted deliberately; licence freedom judged worth the accuracy difference |

## 6. Assumptions

| # | Assumption |
|---|---|
| A1 | Users supply road or dashcam footage, not arbitrary video |
| A2 | Processing is offline; no user expects a real-time result |
| A3 | A single GPU host is sufficient for the expected concurrency |
| A4 | The nine KITTI sequences remain the only training data |
| A5 | Users accept that their footage is stored for a stated retention period |

## 7. Success criteria

| # | Criterion | Measure |
|---|---|---|
| SC1 | A non-technical user completes upload to result unaided | Observed in user testing |
| SC2 | The retrained model's performance is measured and published | A run file exists; figures appear in documentation with that source named |
| SC3 | The system is deployed and reachable | A URL serves the application over TLS |
| SC4 | A third party deploys it from documentation alone | Demonstrated during handover |
| SC5 | No published figure lacks a source in `runs/` | Verified by review before release |

## 8. Out of scope

Real-time inference; distance or speed estimation; classes beyond the five; cross-video re-identification; native mobile applications; multi-tenant organisations or team accounts; a public API for third-party developers at v1.

## 9. Open questions

| # | Question | Blocks |
|---|---|---|
| OQ-02-A | Commercial or academic/portfolio deliverable? | Statement of Work, security depth, licensing posture |
| OQ-02-B | Expected concurrent users | Deployment sizing |
| OQ-02-C | Retention period for uploaded footage | Security, Database |
| OQ-02-D | Does any jurisdiction's data-protection regime apply? | Security Requirements |

---

**Previous:** [`01-project-brief.md`](01-project-brief.md) · **Next:** [`03-product-requirements.md`](03-product-requirements.md)
