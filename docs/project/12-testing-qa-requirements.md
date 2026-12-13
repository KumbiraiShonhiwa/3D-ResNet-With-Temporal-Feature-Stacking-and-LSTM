# 12 — Testing and QA Requirements

| | |
|---|---|
| **Document** | Testing and QA Requirements |
| **Project** | Roadscene Analyser *(working title)* |
| **Version** | 0.1 — Draft |
| **Date** | 2026-12-13 |
| **Owner** | Kumbirai Shonhiwa |
| **Status** | Draft for review |
| **Context file** | [`.claude/context/08-testing-and-qa.md`](../../.claude/context/08-testing-and-qa.md) |

### Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-13 | K. Shonhiwa | Initial draft |

---

## 1. Purpose

Defines how functionality is validated. Two different problems live here and are not interchangeable:

- **Software correctness** — deterministic, testable in the ordinary way
- **Model quality** — statistical, measured on 293 examples with a fold standard deviation of 0.149

Applying software-style pass/fail thinking to the second produces gates that fail on noise or pass on nothing. They are specified separately below.

## 2. Test layers

| Layer | Tool | Scope | Runs |
|---|---|---|---|
| Unit | pytest | Pure functions: pseudo-geometry, class mapping, windowing, box expansion | Every push |
| Integration | pytest + testcontainers | API against real Postgres, Redis, MinIO | Every push |
| Pipeline | pytest (slow) | Fixture video end to end: detect → track → classify | Every PR |
| Model regression | pytest (slow, GPU) | Leave-one-video-out against the stored baseline | Nightly / on demand |
| Frontend | Vitest + Testing Library | Components, upload flow, state handling | Every push |
| E2E | Playwright | Register → upload → poll → results, against Compose | Every PR |
| Security | Targeted tests | Cross-user access, traversal, expired URLs, disguised files | Every PR |

## 3. Fixtures

| Fixture | Purpose |
|---|---|
| 3-second synthetic clip at 10 fps, committed | Fast pipeline tests with known object counts |
| Short real KITTI excerpt | Domain-faithful checks |
| Non-video file renamed `.mp4` | Validation and security |
| Zero-object clip | Empty-result handling |
| Cached KITTI tracklet with its stored box | Preprocessing parity |

No test may depend on network access or on data outside the repository.

## 4. The preprocessing-parity test

**The most important test in the suite.** Specified separately because it guards the failure mode that produces no visible symptom.

Training crops come from `build_crop_cache`; inference crops come from the worker. If the margin, minimum size, interpolation, channel order or normalisation differ by any amount, accuracy degrades silently — exactly the class of defect catalogued in `docs/TEARDOWN.html`.

**Test:** take a cached KITTI tracklet, feed its stored 2D box through the **inference** preprocessing path, and assert the resulting tensor is identical to the cached training crop.

Verified by AC-5.3.

## 5. Model quality gates

### 5.1 Why a point target is not used

Baseline is **0.847 ± 0.149** fold-mean macro F1 (`runs/cv_temporal_fpn_bilstm.json`). The standard deviation is larger than most differences anyone would care about. A drop to 0.80 is ordinary fold variation. A gate asserting "≥ 0.84" would fail on noise; a gate asserting "≥ 0.70" passes almost anything. The gates below are set to catch **categorical** failure, which is detectable, rather than small regressions, which are not.

### 5.2 Gates

| # | Gate | Threshold | Action |
|---|---|---|---|
| MG1 | Fold-mean macro F1 | ≥ 0.698 (one sd below baseline) | **Fail** |
| MG2 | Pooled accuracy | > 0.802 (majority baseline) | **Fail** |
| MG3 | Per-class recall | No class at 0.0 | **Fail** — this is collapse onto the majority class, a categorical failure |
| MG4 | Any drop from baseline | — | **Warn**, requiring human judgement |
| MG5 | Ground-truth vs jittered-box accuracy gap | — | **Report only** — no evidence yet to set a threshold |

### 5.3 Reporting

Every model evaluation writes to `runs/`. No figure enters a document, a UI or a commit message without naming the file it came from.

## 6. Functional test coverage

Each functional requirement in [`05-functional-specification.md`](05-functional-specification.md) has at least one test. Priority areas:

| Area | Must cover |
|---|---|
| Upload validation | Oversize, wrong format, disguised non-video, duration exceeded, size mismatch at completion |
| Frame-rate normalisation | A 30 fps input yields 10 fps working frames with both rates recorded |
| Detection filtering | Non-relevant COCO classes discarded; no COCO label reaches a result |
| Person/bicycle merge | Overlapping detections produce one track |
| Track minimum length | Short tracks discarded, not classified |
| Windowing | Long tracks produce multiple windows, averaged; count recorded |
| Masking | Short tracks padded and masked; padding never influences output |
| Job lifecycle | Every transition, including failure and cancellation |
| Ownership | Cross-user access returns 404 |
| Cleanup | Scratch removed on success and on failure |
| Zero detections | Reported as such, not as blank success |

## 7. Non-functional testing

| Type | Approach |
|---|---|
| Performance | Measure wall-clock per stage on reference clips; record against the 3× real-time target |
| Resource | Peak GPU memory with detector and classifier co-resident; must fit the 6 GB dev card |
| Load | Submit N concurrent jobs; confirm the queue absorbs them and the API stays responsive |
| Accessibility | axe automated scan plus manual keyboard traversal of every core flow |
| Responsive | Verified at 360 px, 768 px, 1024 px, 1440 px |
| Recovery | Kill the worker mid-job; confirm requeue or clean failure, never a job stuck in `processing` |

## 8. CI

| Trigger | Runs |
|---|---|
| Push | Lint, type-check, unit, integration, frontend unit |
| PR to main | The above, plus pipeline, E2E and security tests |
| Nightly / manual | Model regression (needs GPU), full performance measurement |

Dependency and secret scanning run on every push.

## 9. Defect management

| Severity | Definition | Response |
|---|---|---|
| Critical | Data loss, cross-user disclosure, system unusable | Fix immediately; release blocked |
| High | Core flow broken, no workaround | Fix before release |
| Medium | Feature impaired, workaround exists | Scheduled |
| Low | Cosmetic | Backlog |

Every fixed defect gets a regression test that reproduces it **first**.

## 10. Quality rules

| # | Rule |
|---|---|
| Q1 | A failing test is never skipped to go green — it is fixed, or deleted with a stated reason |
| Q2 | Coverage is a diagnostic, not a target; there is no percentage gate |
| Q3 | Slow tests are marked and excluded from the fast path — a 45-minute CV sweep cannot sit in the push loop |
| Q4 | Tests are deterministic; seeds fixed via the existing `src/utils.set_seed` |
| Q5 | Any test output quoting a metric names its source file |

## 11. Out of scope

Third-party penetration testing · formal UAT with external participants · chaos engineering · cross-browser testing beyond current major browsers.

## 12. Open questions

| # | Question |
|---|---|
| OQ-12-A | Does CI have GPU access? Determines whether model regression is automated or stays manual |
| OQ-12-B | Jitter magnitudes for MG5 |
| OQ-12-C | Is a small human-labelled set of real dashcam footage created as an out-of-domain check? It is the only way to measure the generalisation risk in BR-R1 |

---

**Previous:** [`11-security-requirements.md`](11-security-requirements.md) · **Next:** [`13-acceptance-criteria.md`](13-acceptance-criteria.md)
