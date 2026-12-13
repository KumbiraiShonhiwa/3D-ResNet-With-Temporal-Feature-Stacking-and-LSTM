# 18 — Handover Requirements

| | |
|---|---|
| **Document** | Handover Requirements |
| **Project** | Roadscene Analyser *(working title)* |
| **Version** | 0.1 — Draft |
| **Date** | 2026-12-13 |
| **Owner** | Kumbirai Shonhiwa |
| **Status** | Draft for review |
| **Context file** | [`.claude/context/09-deployment.md`](../../.claude/context/09-deployment.md) |

### Changelog

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-13 | K. Shonhiwa | Initial draft |

---

## 1. Purpose

Defines what must be transferred at delivery so the recipient can operate, maintain and extend the system without the original author.

## 2. The test of a successful handover

> **A competent engineer who has never seen this project can deploy it, diagnose a failed job, and retrain the model — working from the written material alone.**

Every item below exists to serve that test. Anything that only works because the author remembers something is not handed over.

## 3. Code and repository

| # | Item | Acceptance |
|---|---|---|
| H1 | Full Git repository with history | Clones and builds |
| H2 | `README.md` covering setup, run and test | Followed successfully by someone new |
| H3 | `CLAUDE.md` and `.claude/context/` | Reflect the system as built |
| H4 | Pinned dependency manifests | Reproducible install |
| H5 | `.env.example` with every variable named | No missing variable discovered at runtime |
| H6 | Dockerfiles and Compose manifests | Stack starts from them |
| H7 | Alembic migrations from empty schema to current | Applies cleanly to a new database |
| H8 | Test suite | Passes on a clean checkout |

### 3.1 Repository notes to carry over

Two outstanding items are recorded in `docs/TEARDOWN.html` and must be either resolved or explicitly transferred:

- **Git history still contains `node_modules`.** Purging it shrinks the repository but rewrites commits and requires a force push. It remains the owner's decision.
- **End-to-end fine-tuning has never been run to completion.** Every published figure comes from a frozen backbone. The recipient must know this.

## 4. Machine-learning assets

| # | Item | Acceptance |
|---|---|---|
| H9 | Production checkpoint with version and SHA-256 | Loads and reproduces its recorded metrics |
| H10 | All run artefacts in `runs/` | Every published figure traceable to one |
| H11 | Crop cache build procedure | Cache rebuildable from raw KITTI |
| H12 | Retraining procedure, end to end | A retrain can be performed from documentation |
| H13 | Evaluation procedure and the baseline figures | Leave-one-video-out reproducible |
| H14 | Statement of model limitations | Transferred and acknowledged |

### 4.1 Model limitations to transfer in writing

| Limitation | Detail |
|---|---|
| Training data | 293 tracklets, nine daylight KITTI road sequences |
| Class imbalance | 235 Car, 30 Van, 12 Pedestrian, 9 Cyclist, 7 Truck |
| Baseline | 0.922 pooled accuracy, 0.847 ± 0.149 fold-mean macro F1 — **on ground-truth boxes with a frozen backbone** |
| Fold variance | 0.149 — larger than any architectural difference measured |
| Unmeasured | End-to-end fine-tuning, modality ablation, seed variance |
| Dominant error | Car↔Van, 15 of 23 total errors |
| Weakest class | Cyclist, recall 0.56 on nine examples |

The recipient must understand that **a reported improvement smaller than 0.149 is not an improvement.** This is the single most important thing to transfer about the model.

## 5. Infrastructure and access

| # | Item | Acceptance |
|---|---|---|
| H15 | Host access credentials | Recipient can log in |
| H16 | Registry credentials | Can pull and push images |
| H17 | Object storage credentials and bucket configuration | Can read and write |
| H18 | Database credentials and connection details | Can connect |
| H19 | Domain and DNS control | Can change records |
| H20 | TLS certificate and renewal procedure | Renewal demonstrated or automated |
| H21 | Any third-party account | Ownership transferred |

Credentials transfer through a secure channel, never email or chat, and **every secret is rotated at handover**. A credential the departing party still knows is not handed over.

## 6. Documentation

| # | Item |
|---|---|
| H22 | This 18-document set, updated to match what was built |
| H23 | Operations runbook (§7) |
| H24 | Architecture diagram matching the deployed system |
| H25 | API documentation — generated OpenAPI schema |
| H26 | Database schema documentation |
| H27 | Open questions and accepted limitations, consolidated |
| H28 | Known defects and backlog |

Documentation describing something other than what was built is worse than none. A final reconciliation pass (Phase 7.4) is a handover deliverable, not an optional tidy-up.

## 7. Operations runbook

The runbook must answer, each with concrete commands:

| Scenario | Must cover |
|---|---|
| Deploying a new version | Full procedure from [`17`](17-deployment-plan.md) §6 |
| Rolling back | Procedure from [`17`](17-deployment-plan.md) §7 |
| A job is stuck in `processing` | Diagnosis and recovery |
| A job failed | Where to look; how to read the error code |
| The worker will not start | GPU visibility, model download, checksum mismatch |
| Disk is filling | Scratch cleanup, retention sweep |
| The queue is backed up | What is normal, when to worry |
| Restoring the database | Full restore procedure, rehearsed |
| Deploying a new model | Upload, checksum, `MODEL_VERSION`, restart |
| A user asks for their data to be deleted | Procedure and verification |
| Rotating a credential | Per credential type |

## 8. Knowledge transfer sessions

| # | Session | Content |
|---|---|---|
| KT1 | Architecture walkthrough | Components, data flow, the api/worker boundary |
| KT2 | ML pipeline walkthrough | Detection → tracking → geometry → classification, and why preprocessing parity matters |
| KT3 | Deployment exercise | **Recipient deploys while the author watches, not the reverse** |
| KT4 | Operations exercise | Recipient diagnoses a deliberately failed job |
| KT5 | Retraining walkthrough | Cache rebuild, retrain, evaluate, publish |

KT3 and KT4 are the ones that matter. A demonstration proves the author can do it; an exercise proves the recipient can.

## 9. Handover acceptance checklist

- [ ] Repository transferred; recipient has full access
- [ ] A third party has deployed from documentation alone (AC-9.1)
- [ ] Production checkpoint transferred and verified against its recorded metrics
- [ ] All credentials transferred securely and **rotated**
- [ ] Runbook complete and exercised
- [ ] All five knowledge-transfer sessions delivered
- [ ] Documentation reconciled with the built system
- [ ] Model limitations transferred in writing and acknowledged
- [ ] Known defects and backlog handed over
- [ ] Backup restore demonstrated
- [ ] Rollback demonstrated
- [ ] Outstanding items (§3.1) explicitly accepted
- [ ] Support period agreed or confirmed as none (OQ-15-C)

## 10. Post-handover

| Item | Status |
|---|---|
| Warranty or defect-fix period | *TBD — OQ-15-C* |
| Support arrangement | *TBD* |
| Author's continuing access | Revoked at handover unless a support period is agreed |

## 11. Open questions

| # | Question |
|---|---|
| OQ-18-A | Who is the recipient (OQ-02-A)? |
| OQ-18-B | Is a support or warranty period required? |
| OQ-18-C | Is the `node_modules` history purge performed before handover? |
| OQ-18-D | Is the end-to-end fine-tune completed before handover, or transferred as an open item? |

---

**Previous:** [`17-deployment-plan.md`](17-deployment-plan.md) · **Index:** [`README.md`](README.md)
