# Context: Frontend and UX

React + Vite + TypeScript. Screens, flows and the states that are easy to forget.

---

## Decisions

### D-05-1 — Screens

| Screen | Route | Purpose |
|---|---|---|
| Sign in / register | `/login`, `/register` | |
| Dashboard | `/` | Job list, newest first, status per row, upload entry point |
| Upload | `/upload` | File picker, validation feedback, progress |
| Job detail | `/jobs/:id` | Live progress while running; results when complete |
| Results | `/jobs/:id` (same route) | Annotated video, object table, class summary |
| Account | `/account` | Profile, usage, delete account |

### D-05-2 — Upload flow

1. Pick or drag a file
2. **Client-side validation first** — extension, size, and duration read from a local `<video>` element. Rejecting a 2 GB file after a ten-minute upload is the worst available outcome.
3. `POST /jobs` for a presigned URL
4. Upload directly to the store with a real byte-level progress bar
5. `POST /jobs/{id}/complete`
6. Redirect to job detail

### D-05-3 — Waiting is the main UX problem

Processing takes minutes. The interface must make that acceptable:

- Named stage ("Detecting objects — frame 412 of 980"), not a bare spinner
- Honest progress from the API's stage and percentage
- An estimate once the detection rate is known, phrased as a range
- The user may navigate away; the job keeps running and the dashboard reflects it
- No layout shift when results arrive

### D-05-4 — Results view

- Annotated video player with per-track boxes and labels
- Table of tracks: thumbnail crop, label, confidence, frame range, duration
- Click a row to seek the player to that track's first frame
- Class summary counts
- Filter by class; sort by confidence
- **Low-confidence predictions are visually distinct** — see C-05-2
- Download JSON; download annotated video

### D-05-5 — Honesty in the interface

This is a product requirement, not decoration. The model knows five classes and was trained on 293 road-scene tracklets.

- The upload screen states what the system is for: road and dashcam footage, five object types
- Results carry a persistent note that only five classes can be recognised
- Confidence is always visible, never hidden behind a hover
- If a video yields very few detections, say so and suggest the input may be out of domain, rather than presenting an empty result as a successful analysis

### D-05-6 — States every screen must handle

Loading, empty, error, partial, and **stale**. The dashboard polls; a job may change state between renders. Design for it rather than patching it later.

---

## Constraints

- **C-05-1** Never display a detector label as the result. Only the project model's class.
- **C-05-2** Below a confidence threshold (proposed 0.6), a prediction renders as "Uncertain — closest match: Van", not as a flat assertion.
- **C-05-3** Accessible: keyboard-navigable, labelled controls, visible focus, AA contrast. Class is never encoded by colour alone.
- **C-05-4** Works at phone width. The results table becomes cards rather than scrolling horizontally.
- **C-05-5** No secrets or object-store credentials in the client. Presigned URLs only.
- **C-05-6** Polling backs off and stops on terminal states. No tab that hammers the API forever.

---

## Open questions

- **OQ-05-1** Confidence threshold for the "uncertain" treatment.
- **OQ-05-2** Whether box overlays are burnt into the video or drawn as a canvas layer over the original. The canvas route allows toggling and filtering; burnt-in is simpler and downloadable.
- **OQ-05-3** Whether thumbnails are stored per track or cropped client-side from the video.
- **OQ-05-4** Dark mode at v1.

---

## Where this came from

`docs/project/08-uiux-requirements.md`.
