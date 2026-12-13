# 03 — Product Requirements Document

| | |
|---|---|
| **Document** | Product Requirements Document (PRD) |
| **Project** | Roadscene Analyser *(working title)* |
| **Version** | 0.1 — Draft |
| **Date** | 2026-12-13 |
| **Owner** | Kumbirai Shonhiwa |
| **Status** | Draft for review |
| **Context files** | [`00-product-decisions`](../../.claude/context/00-product-decisions.md), [`05-frontend-ux`](../../.claude/context/05-frontend-ux.md) |

### Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-13 | K. Shonhiwa | Initial draft |

---

## 1. Purpose

Defines product functionality and user requirements: what the product does from the user's point of view, and what it must not pretend to do.

## 2. Product summary

A web application that analyses road and dashcam video. A signed-in user uploads footage; the system finds objects, follows them across frames, and classifies each as Car, Van, Truck, Pedestrian or Cyclist. The user receives an annotated video, a table of tracked objects with confidence values, and a downloadable JSON result.

## 3. Users

| Persona | Description | Primary need |
|---|---|---|
| **Reviewer** | Assessor, examiner or prospective employer evaluating the work | Upload a clip and see the model work on their own footage |
| **Analyst** | Someone with road footage who wants object counts | Structured, exportable results |
| **Owner** | The project author | Demonstrate the system; inspect failures |

The Reviewer is the primary persona. They arrive with no context, no patience for setup, and a short clip they chose themselves.

## 4. User stories

### 4.1 Account

| # | Story | Priority |
|---|---|---|
| US1 | As a visitor, I register with an email and password so my uploads stay private | Must |
| US2 | As a user, I sign in and out | Must |
| US3 | As a user, I delete my account and all my data | Must |

### 4.2 Upload

| # | Story | Priority |
|---|---|---|
| US4 | As a user, I upload a video and see real progress while it transfers | Must |
| US5 | As a user, I am told immediately if my file is unsuitable, and why | Must |
| US6 | As a user, I know before uploading what footage suits the system and which objects it recognises | Must |
| US7 | As a user, I cancel an upload or a running analysis | Should |

### 4.3 Processing

| # | Story | Priority |
|---|---|---|
| US8 | As a user, I see which stage the analysis has reached and roughly how long remains | Must |
| US9 | As a user, I navigate away and return to a job still running | Must |
| US10 | As a user, a failure tells me what went wrong in terms I can act on | Must |

### 4.4 Results

| # | Story | Priority |
|---|---|---|
| US11 | As a user, I watch my video with detected objects boxed and labelled | Should |
| US12 | As a user, I see a table of every tracked object with class, confidence and when it appears | Must |
| US13 | As a user, I click an object and the video jumps to where it appears | Should |
| US14 | As a user, I see how many of each class were found | Must |
| US15 | As a user, I download results as JSON | Must |
| US16 | As a user, I can tell which predictions the system is unsure about | Must |
| US17 | As a user, I filter results by class and sort by confidence | Could |

### 4.5 History

| # | Story | Priority |
|---|---|---|
| US18 | As a user, I see my previous analyses with their status | Must |
| US19 | As a user, I reopen a past result | Must |
| US20 | As a user, I delete an analysis and its stored video | Must |

## 5. Functional requirements

| # | Requirement | Priority |
|---|---|---|
| PR1 | Accept MP4, MOV, AVI and MKV containers with common codecs | Must |
| PR2 | Validate format, size and duration before processing, rejecting with a specific reason | Must |
| PR3 | Detect candidate objects in each frame | Must |
| PR4 | Track detected objects across frames, assigning a stable identifier | Must |
| PR5 | Classify each tracked object into one of the five classes | Must |
| PR6 | Return **one classification per tracked object**, not per frame | Must |
| PR7 | Return a confidence value and the full class-probability distribution per object | Must |
| PR8 | Produce an annotated video with boxes and labels | Should |
| PR9 | Produce a downloadable JSON result | Must |
| PR10 | Report stage-level progress during processing | Must |
| PR11 | Preserve job history per user | Must |
| PR12 | Record the model version against every result | Must |
| PR13 | Discard tracks too short to classify meaningfully rather than guessing | Must |
| PR14 | Display a per-class count summary | Must |

### 5.1 Why one classification per object

The model consumes a window of frames and emits a single label for the whole tracklet — that is what the temporal architecture is for. A per-frame label would be a fiction constructed after the fact. The product surface reflects the model's actual granularity.

## 6. Non-functional requirements

| # | Requirement | Target |
|---|---|---|
| NFR1 | Processing time | Within 3× real time for footage up to the accepted duration cap *(provisional — OQ-03-A)* |
| NFR2 | Upload responsiveness | Progress updates at least every 2 seconds |
| NFR3 | Availability | Best effort; a single GPU host with no HA commitment at v1 |
| NFR4 | Concurrency | Queue accepts submissions beyond GPU capacity without rejecting them |
| NFR5 | Accessibility | WCAG 2.1 AA for core flows |
| NFR6 | Responsive layout | Usable from 360 px width upward |
| NFR7 | Browser support | Current Chrome, Firefox, Safari, Edge |
| NFR8 | Data privacy | Uploads private; deletable by the user; retained no longer than the stated period |

## 7. Product constraints the user will notice

Stated here because they shape the interface, not only the implementation.

| Constraint | Product consequence |
|---|---|
| Five classes only | A bus, animal or scooter is misclassified or dropped. The vocabulary is stated before upload. |
| Trained on daylight German road scenes, 293 tracklets | Accuracy on other footage is unknown. The product says so and scopes itself to road and dashcam video. |
| 7 Trucks and 9 Cyclists in the whole training set | Rare-class predictions are unreliable. Confidence is always shown. |
| Model is bidirectional, so inherently offline | No live or streaming mode is offered. |
| No LiDAR at inference | No distance, speed or 3D position is reported — only image-space results. |
| Minutes, not seconds | The interface is designed around waiting: named stages, resumable navigation, honest estimates. |

## 8. Out of scope for v1

Live streaming or webcam input; distance, speed or trajectory estimation; custom or user-added classes; model fine-tuning by users; team or organisation accounts; a public developer API; native mobile apps; video editing of any kind.

## 9. Open questions

| # | Question | Blocks |
|---|---|---|
| OQ-03-A | Maximum duration, resolution and file size | NFR1, Technical Specification |
| OQ-03-B | Confidence threshold below which a prediction is shown as uncertain | UI/UX |
| OQ-03-C | Is annotated video in v1 or deferred (PR8, US11)? | Scope, Project Plan |
| OQ-03-D | Is email verification required at registration? | Security |

---

**Previous:** [`02-business-requirements.md`](02-business-requirements.md) · **Next:** [`04-scope-document.md`](04-scope-document.md)
