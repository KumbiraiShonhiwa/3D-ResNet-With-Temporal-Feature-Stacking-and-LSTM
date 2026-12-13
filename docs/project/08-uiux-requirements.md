# 08 — UI/UX Requirements

| | |
|---|---|
| **Document** | UI/UX Requirements |
| **Project** | Roadscene Analyser *(working title)* |
| **Version** | 0.1 — Draft |
| **Date** | 2026-12-13 |
| **Owner** | Kumbirai Shonhiwa |
| **Status** | Draft for review |
| **Context file** | [`.claude/context/05-frontend-ux.md`](../../.claude/context/05-frontend-ux.md) |

### Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-13 | K. Shonhiwa | Initial draft |

---

## 1. Purpose

Defines interface and experience expectations. Two problems dominate: **the wait** (analysis takes minutes) and **honesty** (the model knows five classes and was trained on 293 road-scene tracklets).

## 2. Design principles

| # | Principle | Consequence |
|---|---|---|
| P1 | Never overstate the model | Confidence always visible; uncertain predictions phrased as closest match |
| P2 | Fail early and locally | Validate in the browser before uploading a single byte |
| P3 | Make waiting legible | Named stages and real progress, never a bare spinner |
| P4 | The user can leave | Jobs survive navigation; the dashboard reflects reality on return |
| P5 | Set expectations before, not after | The five classes and intended footage stated on the upload screen |
| P6 | Accessible by default | AA contrast, keyboard paths, labelled controls, never colour alone |

## 3. Screens

| Screen | Route | Purpose |
|---|---|---|
| Sign in | `/login` | Authenticate |
| Register | `/register` | Create account |
| Dashboard | `/` | Job history, status, entry to upload |
| Upload | `/upload` | Select, validate, transfer |
| Job detail | `/jobs/:id` | Progress while running, results when done |
| Account | `/account` | Profile, usage, deletion |

### 3.1 Dashboard

Newest first. Each row: thumbnail or placeholder, filename, submitted time, status badge, object count when complete. Empty state explains what the product does and links to upload. Rows poll while any job is active; polling stops when all are terminal.

### 3.2 Upload

**Before selection**, visible without scrolling:

- Accepted formats and limits
- The five classes, named
- "Designed for road and dashcam footage"
- A note that analysis takes a few minutes

**On selection:** client-side validation of extension, size and duration (read from a local `<video>` element). Failure is specific — "This video is 4 min 20 s; the limit is 2 minutes" — never "Invalid file".

**During transfer:** byte-level progress, cancellable.

### 3.3 Job detail — running

- Current stage in plain language: "Detecting objects — frame 412 of 980"
- Progress bar driven by the API's percentage
- Estimated remaining time as a range once a rate is measurable
- Reassurance that the user may leave and return
- No layout shift when results replace progress

### 3.4 Job detail — complete

- **Player** with the annotated video
- **Track table**: thumbnail, class, confidence, first/last frame, duration
- **Summary**: count per class
- **Controls**: filter by class, sort by confidence, download JSON, download video
- Selecting a row seeks the player to that track's first frame
- A persistent note that only five classes can be recognised

### 3.5 Job detail — failed

The error code's human message, what the user can do, and a retry affordance where retrying could help. Never a stack trace, never "Something went wrong".

### 3.6 Zero detections

A completed job with no objects is **not** presented as a blank success. It states that nothing recognisable was found and suggests the footage may be outside what the system handles.

## 4. Confidence presentation

| Confidence | Treatment |
|---|---|
| ≥ threshold | Class stated plainly with the percentage |
| < threshold | "Uncertain — closest match: Van", visually distinct, percentage still shown |

Threshold is OQ-08-A; 0.6 is the working proposal.

The classifier's confidence and the detector's confidence are different numbers and are never shown as one.

## 5. Visual language

| Element | Requirement |
|---|---|
| Class identity | Colour **plus** label text and an icon or shape — never colour alone (WCAG 1.4.1) |
| Box overlays | Sufficient contrast against footage; label legible against the box |
| Uncertain predictions | Distinct treatment, e.g. dashed border and muted fill |
| Status badges | Distinguishable in greyscale |
| Typography | System stack; minimum 16 px body |

## 6. Responsive behaviour

| Breakpoint | Behaviour |
|---|---|
| ≥ 1024 px | Player and table side by side |
| 768–1023 px | Stacked, table full width |
| < 768 px | Table becomes cards; 16 px side gutter; no horizontal page scroll |

Minimum supported width 360 px.

## 7. Accessibility — WCAG 2.1 AA

| # | Requirement |
|---|---|
| A1 | Every interactive element keyboard-reachable with visible focus |
| A2 | Form inputs have associated labels; errors linked by `aria-describedby` |
| A3 | Text contrast ≥ 4.5:1; large text ≥ 3:1 |
| A4 | Progress uses `aria-live="polite"` so stage changes are announced |
| A5 | Video player exposes native controls |
| A6 | Information is never conveyed by colour alone |
| A7 | Page titles and heading hierarchy are meaningful |
| A8 | Respects `prefers-reduced-motion` |

## 8. States every screen handles

Loading · Empty · Error · Partial · Stale · Unauthenticated. The dashboard polls, so a job may change between renders; this is designed for, not patched later.

## 9. Copy guidelines

- Plain language. "Analysing" and "Finding objects", not "Inference in progress".
- Errors say what happened, why, and what to do.
- Never imply capability the system lacks: no "all objects", no "any video", no "detects everything in your footage".
- State the limitation once, clearly, where it matters — not buried in a footer.

## 10. Out of scope for v1

Dark mode *(OQ-08-D)* · internationalisation · frame-by-frame scrubbing with per-frame labels (the model does not produce them) · manual correction of predictions · side-by-side comparison of jobs.

## 11. Open questions

| # | Question |
|---|---|
| OQ-08-A | Confidence threshold for the uncertain treatment |
| OQ-08-B | Burnt-in overlays versus a canvas layer over the original video — canvas allows toggling and filtering; burnt-in is simpler and downloadable |
| OQ-08-C | Whether per-track thumbnails are generated server-side or cropped in the browser |
| OQ-08-D | Dark mode at v1 |

---

**Previous:** [`07-software-architecture.md`](07-software-architecture.md) · **Next:** [`09-api-integration-requirements.md`](09-api-integration-requirements.md)
