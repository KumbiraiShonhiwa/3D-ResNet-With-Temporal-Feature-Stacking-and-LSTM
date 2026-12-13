# Context: Ingestion pipeline

Everything between "user picks a file" and "frames are ready for detection".

---

## Decisions

### D-01-1 — Direct-to-store upload

The browser uploads to the object store via a **presigned URL** issued by the API. The video never passes through the API process. Rationale: a FastAPI worker holding a multi-hundred-megabyte request body for minutes is the easiest way to make the API unavailable.

Flow: `POST /jobs` returns `{job_id, upload_url, fields}` → browser PUTs the file → `POST /jobs/{id}/complete` moves the job to `queued` and enqueues the Celery task.

### D-01-2 — Validation happens twice

**At request time** (cheap, before the upload URL is issued): declared content type, declared size against the cap, file extension.

**In the worker** (authoritative, before any GPU work): probe the actual file with `ffprobe`. Confirm it is a video, read duration, resolution, frame rate and codec. Reject on mismatch with the declared values. Never trust a client-declared content type — it is the obvious vector for feeding the decoder something hostile.

### D-01-3 — Accepted input

| Property | Accepted |
|---|---|
| Container | `.mp4`, `.mov`, `.avi`, `.mkv` |
| Video codec | H.264, H.265, VP9, MPEG-4 |
| Audio | ignored; discarded on decode |
| Resolution | up to 1920×1080; larger is downscaled, not rejected |
| Duration | see OQ-00-1 — not yet fixed |
| File size | see OQ-00-1 — not yet fixed |

### D-01-4 — Decode to a frame sequence on disk

Decode once with `ffmpeg` into numbered frames in the job's scratch directory, rather than seeking repeatedly in the container. Detection, cropping and annotation all need the same frames, and random access into a compressed stream is where this kind of pipeline usually goes slow.

Scratch layout per job:

```
{scratch}/{job_id}/
  source.mp4
  frames/000000.jpg …
  crops/{track_id}/…
  annotated.mp4
```

Deleted when the job reaches a terminal state and its outputs are persisted.

### D-01-5 — Frame rate normalisation

The model was trained on KITTI at **10 Hz**, and its 32-frame window therefore represents roughly 3.2 seconds. A 30 fps upload processed frame-by-frame would present roughly 1 second in the same window, which is a silent distribution shift in exactly the motion channels the geometry branch reads.

**Resample to 10 fps on decode.** Record both the source and the working frame rate on the job so results can be mapped back to original timestamps.

This is the single most important detail in this file. Getting it wrong degrades accuracy invisibly.

---

## Constraints

- **C-01-1** The API process must never hold video bytes in memory.
- **C-01-2** Decode runs in the worker, never in the request path.
- **C-01-3** Scratch is local to the worker and ephemeral. Nothing the user needs afterwards may live only there.
- **C-01-4** Every uploaded object is private. No public-read ACLs, ever. Download is via short-lived presigned GET only.
- **C-01-5** Frame extraction must be bounded: a cap on total decoded frames, enforced before decode starts, derived from the duration limit.

---

## Open questions

- **OQ-01-1** Duration and size caps (blocks on OQ-00-1).
- **OQ-01-2** Whether to downscale above 1080p in the decode step or let the detector's own transform handle it.
- **OQ-01-3** Retention period for source uploads after a job completes.

---

## Where this came from

`docs/project/05-functional-specification.md`, `06-technical-specification.md`.
