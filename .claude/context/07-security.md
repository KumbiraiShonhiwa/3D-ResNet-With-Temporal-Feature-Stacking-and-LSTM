# Context: Security

Multi-user, private uploads, row-level ownership. The threat that matters most here is not exotic: it is one user reading another user's video.

---

## Decisions

### D-07-1 — Authentication

Email and password, Argon2id hashing with per-password salt. Short-lived access token (15 min) plus a rotating refresh token in an `HttpOnly`, `Secure`, `SameSite=Lax` cookie. Refresh tokens are stored hashed and revoked on logout, on password change and on reuse detection.

OAuth is a later addition, not v1.

### D-07-2 — Authorisation

Every job-scoped request resolves the job **by id and owner together** — one query, not a fetch followed by a check. A job owned by another user returns **404**: whether a given id exists is itself information.

A shared dependency enforces this. No endpoint reimplements it.

### D-07-3 — Upload safety

The upload path accepts an arbitrary binary from an untrusted source and hands it to `ffmpeg`, a large C codebase with a long CVE history. Treat it accordingly:

- Validate by probing the actual file, never by trusting the declared content type (D-01-2)
- Enforce size at the presigned-policy level, so the store rejects oversize uploads without the API seeing them
- Cap duration, resolution and total decoded frames before decode begins
- Run `ffmpeg` with a wall-clock timeout and a memory limit
- Decode in the worker container, which holds no credentials beyond its own scoped store access
- Never interpolate a user-supplied filename into a shell command or a path. Generate storage keys from the job UUID; the original filename is stored as metadata and nothing else.

### D-07-4 — Object store

Private buckets, no public read, ever. All access via presigned URLs with a short expiry (proposed: 15 minutes for GET, 1 hour for PUT). Upload policies constrain content length and key prefix so a presigned URL cannot be used to write outside the job's own path.

### D-07-5 — Secrets

Environment variables injected at deploy time, never committed. `.env.example` lists names with empty values. The repository is scanned for secrets in CI. Database, Redis and store credentials differ per environment.

### D-07-6 — Transport and headers

TLS everywhere. HSTS, `X-Content-Type-Options: nosniff`, a restrictive CSP, `Referrer-Policy: strict-origin-when-cross-origin`. CORS allow-lists the known frontend origin — never `*` with credentials.

### D-07-7 — Rate limiting and quotas

Per-IP limits on authentication endpoints (brute force), per-user limits on job creation (resource exhaustion — each job occupies a GPU for minutes, making this the most expensive endpoint in the system). Concurrent job cap per user.

### D-07-8 — Logging

Structured JSON with a request id and, where authenticated, a user id. **Never log** passwords, tokens, cookies, presigned URLs or the contents of uploads. Errors record a code and context, not a stack trace, to the client.

---

## Constraints

- **C-07-1** Ownership is checked on every job-scoped request without exception.
- **C-07-2** No user-supplied string reaches a shell, a path or a SQL string. Parameterised queries only; the ORM is not an excuse to stop thinking.
- **C-07-3** The worker container has no inbound network exposure.
- **C-07-4** Uploaded video is user content and may be sensitive — dashcam footage records identifiable people, vehicles and locations. Treat it as personal data: documented retention, user-initiated deletion, no third-party transmission.
- **C-07-5** Dependencies are pinned and audited. A new dependency needs a licence check (D-00-4 exists for this reason).
- **C-07-6** No debug mode, no verbose error output and no API docs UI exposed in production.

---

## Open questions

- **OQ-07-1** Whether GDPR-style obligations apply — depends on users and jurisdiction, and determines whether a DPA, a retention policy and an export mechanism are required.
- **OQ-07-2** Email verification at registration for v1.
- **OQ-07-3** Whether uploads need malware scanning beyond format probing.
- **OQ-07-4** Specific rate-limit numbers.

---

## Where this came from

`docs/project/11-security-requirements.md`.
