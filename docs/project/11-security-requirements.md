# 11 — Security Requirements

| | |
|---|---|
| **Document** | Security Requirements |
| **Project** | Roadscene Analyser *(working title)* |
| **Version** | 0.1 — Draft |
| **Date** | 2026-12-13 |
| **Owner** | Kumbirai Shonhiwa |
| **Status** | Draft for review |
| **Context file** | [`.claude/context/07-security.md`](../../.claude/context/07-security.md) |

### Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-13 | K. Shonhiwa | Initial draft |

---

## 1. Purpose

Defines security and access expectations. The system accepts untrusted binary uploads from authenticated users and stores content that may identify real people and places — those two facts drive everything here.

## 2. Assets and threats

| Asset | Threat | Severity |
|---|---|---|
| Uploaded video | Disclosure to another user | **Critical** |
| Uploaded video | Malicious file exploiting the decoder | High |
| Results and job history | Disclosure to another user | High |
| User credentials | Theft, brute force, reuse | High |
| GPU capacity | Resource exhaustion by a single user | Medium |
| Model checkpoint | Tampering or substitution | Medium |
| Infrastructure credentials | Leakage through logs, images or the repository | **Critical** |

The headline threat is mundane and the one most worth engineering against: **one user reading another user's footage**.

## 3. Authentication

| # | Requirement |
|---|---|
| SR-A1 | Passwords hashed with Argon2id, per-password salt, parameters documented |
| SR-A2 | Minimum 12 characters, checked against a common-password list |
| SR-A3 | Access token lifetime 15 minutes |
| SR-A4 | Refresh token in an `HttpOnly; Secure; SameSite=Lax` cookie, stored hashed, rotated on use |
| SR-A5 | Refresh tokens revoked on logout, password change and reuse detection |
| SR-A6 | Authentication responses never distinguish unknown account from wrong password |
| SR-A7 | Registration never confirms whether an email is already registered |
| SR-A8 | Auth endpoints rate-limited per IP and per account |

## 4. Authorisation

| # | Requirement |
|---|---|
| SR-Z1 | Every job-scoped request resolves the job **by id and owner in one query** — not fetch-then-check |
| SR-Z2 | A job owned by another user returns **404**, never 403 — existence is itself information |
| SR-Z3 | Ownership is enforced by a single shared dependency; no endpoint reimplements it |
| SR-Z4 | Ownership is also expressed in the schema by foreign key, so a missing application check is not a total failure |
| SR-Z5 | The `admin` role is defined but grants no additional access at v1 |

## 5. Upload security

The upload path hands an arbitrary binary from an untrusted source to `ffmpeg` — a large C codebase with a long CVE history. It is treated as hostile input.

| # | Requirement |
|---|---|
| SR-U1 | Format determined by **probing the file**, never from the client-declared content type |
| SR-U2 | Size enforced in the presigned policy, so the store rejects oversize uploads without the API seeing them |
| SR-U3 | Duration, resolution and total decoded frames capped, enforced **before** decoding begins |
| SR-U4 | `ffmpeg`/`ffprobe` run with a wall-clock timeout and a memory limit |
| SR-U5 | Decoding happens in the worker container, which holds no credentials beyond its own scoped store access |
| SR-U6 | Storage keys derive from the job UUID. The uploaded filename is metadata only and never reaches a path, a shell or a command |
| SR-U7 | Scratch directories are job-scoped and removed at every terminal state |

## 6. Storage security

| # | Requirement |
|---|---|
| SR-S1 | Buckets private; no public-read ACL under any circumstance |
| SR-S2 | All access via presigned URLs — GET ~15 minutes, PUT ~1 hour |
| SR-S3 | Upload policies constrain content length and key prefix, so a presigned URL cannot write outside its own job path |
| SR-S4 | No API response contains a raw storage path |
| SR-S5 | Encryption at rest enabled where the provider supports it |

## 7. Transport and headers

| # | Requirement |
|---|---|
| SR-T1 | TLS everywhere; HTTP redirects to HTTPS |
| SR-T2 | HSTS with a sensible max-age |
| SR-T3 | `X-Content-Type-Options: nosniff` |
| SR-T4 | Restrictive Content-Security-Policy |
| SR-T5 | `Referrer-Policy: strict-origin-when-cross-origin` |
| SR-T6 | CORS allow-lists the known frontend origin; never `*` with credentials |

## 8. Application security

| # | Requirement |
|---|---|
| SR-P1 | Parameterised queries only. The ORM is not a substitute for thinking about injection |
| SR-P2 | All request bodies validated by Pydantic models; unknown fields rejected |
| SR-P3 | Output encoding in the frontend; no `dangerouslySetInnerHTML` with user content |
| SR-P4 | No debug mode, stack traces or interactive API docs in production |
| SR-P5 | Internal error detail is logged, never returned to the client |
| SR-P6 | The worker exposes no inbound ports |

## 9. Rate limiting and quotas

| Surface | Limit | Reason |
|---|---|---|
| `POST /auth/login`, `/auth/register` | Per IP and per account | Brute force |
| `POST /jobs` | Per user, per day | Each job occupies a GPU for minutes — the most expensive endpoint in the system |
| Concurrent jobs | Per user | Prevents one user monopolising the queue |
| Total storage | Per user | Cost control |

Values are OQ-11-C.

## 10. Secrets

| # | Requirement |
|---|---|
| SR-K1 | All secrets from environment variables, injected at deploy time |
| SR-K2 | No secret in the repository, in an image, or in a Compose file |
| SR-K3 | `.env.example` lists every variable name with empty values |
| SR-K4 | Distinct credentials per environment |
| SR-K5 | Repository scanned for secrets in CI |
| SR-K6 | Model checkpoints verified by SHA-256 before loading — the Kinetics backbone has already failed an integrity check once on a truncated transfer, so this is experience, not ceremony |

## 11. Logging and privacy

| # | Requirement |
|---|---|
| SR-L1 | Structured JSON logs with request id and, where authenticated, user id |
| SR-L2 | **Never logged:** passwords, tokens, cookies, presigned URLs, upload contents |
| SR-L3 | Filenames may be logged; their content may not |
| SR-L4 | Logs retained for a defined period and then discarded |

## 12. Data protection

Uploaded dashcam footage is personal data in substance, whatever its legal classification: it records identifiable people, vehicles, number plates and locations.

| # | Requirement |
|---|---|
| SR-D1 | Stated retention period, enforced automatically |
| SR-D2 | User-initiated deletion of any job and of the whole account |
| SR-D3 | No transmission of user content to any third party — the system calls no external API |
| SR-D4 | Privacy notice stating what is stored, for how long, and how to delete it |
| SR-D5 | If a data-protection regime applies (OQ-11-A), add export, rectification and a lawful-basis statement |

## 13. Dependency security

| # | Requirement |
|---|---|
| SR-X1 | All dependencies pinned |
| SR-X2 | Vulnerability scanning in CI |
| SR-X3 | New dependencies require a licence check — the detector choice (BSD-3 Faster R-CNN over AGPL YOLO) exists for exactly this reason |
| SR-X4 | Base images pinned by digest and rebuilt on security updates |

## 14. Verification

Security requirements are verified by AC-7 in [`13-acceptance-criteria.md`](13-acceptance-criteria.md), and specifically by tests that attempt cross-user access, path traversal in filenames, expired presigned URLs, and a non-video file renamed to `.mp4`.

## 15. Out of scope at v1

Penetration testing by a third party · SOC 2 or ISO 27001 · intrusion detection · WAF · multi-factor authentication · content moderation of uploads.

## 16. Open questions

| # | Question |
|---|---|
| OQ-11-A | Does a data-protection regime (e.g. GDPR) apply? Determines whether a DPA, export and rectification are required |
| OQ-11-B | Is email verification required at registration? |
| OQ-11-C | Specific rate-limit and quota values |
| OQ-11-D | Is malware scanning required beyond format probing? |
| OQ-11-E | Log retention period |

---

**Previous:** [`10-database-requirements.md`](10-database-requirements.md) · **Next:** [`12-testing-qa-requirements.md`](12-testing-qa-requirements.md)
