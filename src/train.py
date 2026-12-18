"""Training: staged end-to-end fine-tuning plus the fast frozen-backbone path
used for cross-validation and the head ablation.

Two training paths share one model definition:

* **Frozen-backbone path.** The r3d_18 features are precomputed once per
  tracklet window, after which a head trains in seconds. This is what makes a
  9-fold leave-one-video-out sweep across 5 head variants affordable.
* **End-to-end path.** The full model trains with augmentation and staged
  unfreezing of the backbone. Expensive, so it is reserved for the final model.

Leave-one-video-out is the headline protocol because a single video-level test
split cannot support per-class metrics here: Video_13 contains no Pedestrian and
no Cyclist tracklets at all.
"""
from __future__ import annotations

import argparse
import copy
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset

from src.config import (BATCH_SIZE, CANONICAL_SPLIT, CLASS_NAMES, DATA_DIR,
                        EARLY_STOPPING_PATIENCE, MAX_EPOCHS, NUM_CLASSES,
                        NUM_WORKERS, RUNS_DIR, SEED, STAGE_LEARNING_RATES,
                        TARGET_FRAMES, VIDEO_NAMES)
from src.dataset import (IMAGENET_MEAN, IMAGENET_STD, TrackletDataset,
                         compute_geometry_stats, index_cache)
from src.evaluate import predict, summarise
from src.lstm_head import HEAD_VARIANTS, build_head
from src.model_3dresnet import R3DBackbone, TrackletClassifier
from src.utils import get_device, get_logger, save_json, set_seed

LOG = get_logger()
EMBED_CACHE_DIR = DATA_DIR / "embed_cache"
WINDOWS_PER_TRACKLET = 4


# --------------------------------------------------------------------------
# Class weighting
# --------------------------------------------------------------------------
def class_weights(labels: np.ndarray, device) -> torch.Tensor:
    """Inverse-frequency weights over the classes present in this split.

    Without weighting, a model that always predicts Car scores 80% accuracy on
    this dataset, which is exactly the degenerate solution the original run
    drifted towards (recall 1.00 on Car, 0.00 on everything rare).
    """
    counts = np.bincount(labels, minlength=NUM_CLASSES).astype(np.float64)
    weights = np.zeros(NUM_CLASSES, dtype=np.float32)
    present = counts > 0
    weights[present] = counts.sum() / (present.sum() * counts[present])
    return torch.tensor(weights, device=device)


# --------------------------------------------------------------------------
# Frozen-backbone embedding cache
# --------------------------------------------------------------------------
def load_embedding_arrays(records: list[dict]) -> list[dict]:
    """Decompress every cached embedding once and keep it in memory.

    The whole embedding cache is ~37 MB on disk and well under 200 MB resident,
    but the original loader reopened a compressed ``.npz`` on every __getitem__.
    A 9-fold sweep at 40 epochs over 293 tracklets is ~10,400 decompressions per
    head, which is why a fold took ~5 minutes of almost pure I/O. Reading each
    file once makes the frozen-backbone sweeps cheap enough to run a modality
    ablation and a multi-seed sweep over them.
    """
    for record in records:
        if "arrays" in record:
            continue
        with np.load(record["path"]) as data:
            record["arrays"] = (
                data["features"].astype(np.float32),   # (K, 512, T)
                data["geometry"].astype(np.float32),   # (K, T, 17)
                data["mask"].astype(bool),             # (K, T)
            )
    return records


class EmbeddingDataset(Dataset):
    """Serves precomputed r3d_18 features; one sample per tracklet.

    During training a random cached window is drawn (temporal augmentation
    survives precomputation this way); evaluation always uses window 0.
    """

    def __init__(self, records, train: bool = False, geometry_stats=None):
        self.records = records
        self.train = train
        self.geometry_stats = geometry_stats

    def __len__(self):
        return len(self.records)

    def __getitem__(self, idx):
        record = self.records[idx]
        features, geometry, mask = record["arrays"]

        k = int(np.random.randint(len(features))) if self.train else 0
        geom = geometry[k].astype(np.float32).copy()
        if self.geometry_stats is not None:
            mean, std = self.geometry_stats
            geom = (geom - mean) / std
        geom[~mask[k]] = 0.0

        return {
            "features": torch.from_numpy(features[k].astype(np.float32)),
            "geometry": torch.from_numpy(geom),
            "mask": torch.from_numpy(mask[k]),
            "label": torch.tensor(record["label"], dtype=torch.long),
        }


@torch.no_grad()
def precompute_embeddings(entries, device, overwrite: bool = False) -> list[dict]:
    """Run the frozen backbone once per tracklet window and cache the result."""
    backbone = R3DBackbone(pretrained=True).to(device).eval()
    records = []

    for entry in entries:
        out_path = EMBED_CACHE_DIR / entry.video / entry.path.name
        out_path.parent.mkdir(parents=True, exist_ok=True)

        if out_path.exists() and not overwrite:
            records.append({"path": out_path, "label": entry.label, "video": entry.video})
            continue

        # Deterministic evenly-spaced windows; window 0 is the canonical one.
        starts = [0]
        if entry.length > TARGET_FRAMES:
            span = entry.length - TARGET_FRAMES
            starts = sorted({int(round(s)) for s in
                             np.linspace(0, span, WINDOWS_PER_TRACKLET)})

        with np.load(entry.path, allow_pickle=True) as data:
            crops, valid, geometry = data["crops"], data["valid"], data["geometry"]

        clips, geoms, masks = [], [], []
        for start in starts:
            if entry.length >= TARGET_FRAMES:
                idx = np.arange(start, start + TARGET_FRAMES)
                m = np.ones(TARGET_FRAMES, dtype=bool)
            else:
                idx = np.concatenate([np.arange(entry.length),
                                      np.full(TARGET_FRAMES - entry.length, entry.length - 1)])
                m = np.zeros(TARGET_FRAMES, dtype=bool)
                m[:entry.length] = True
            m = m & valid[idx]

            clip = crops[idx].astype(np.float32) / 255.0
            clip = (clip - IMAGENET_MEAN) / IMAGENET_STD
            clip[~m] = 0.0
            clips.append(np.ascontiguousarray(clip.transpose(3, 0, 1, 2)))
            geoms.append(geometry[idx].astype(np.float32))
            masks.append(m)

        batch = torch.from_numpy(np.stack(clips)).to(device)
        features = backbone(batch, out_frames=TARGET_FRAMES).cpu().numpy()

        np.savez_compressed(out_path, features=features.astype(np.float32),
                            geometry=np.stack(geoms), mask=np.stack(masks),
                            label=entry.label)
        records.append({"path": out_path, "label": entry.label, "video": entry.video})

    del backbone
    torch.cuda.empty_cache()
    return records


class EmbeddedClassifier(nn.Module):
    """Head-only model consuming precomputed backbone features.

    ``use_visual`` and ``use_geometry`` select the modality ablation. A branch
    that is switched off is not built at all, rather than zeroed: feeding zeros
    through a BatchNorm and concatenating the result still gives the head
    trainable parameters on that path, which would understate the gap between a
    single modality and the fusion.
    """

    def __init__(self, head: str, visual_dim: int = 128, geometry_dim: int = 64,
                 use_visual: bool = True, use_geometry: bool = True):
        super().__init__()
        if not (use_visual or use_geometry):
            raise ValueError("at least one of use_visual/use_geometry must be set")
        from src.config import NUM_GEOMETRY_FEATURES
        self.use_visual = use_visual
        self.use_geometry = use_geometry

        self.visual_proj = nn.Sequential(
            nn.Conv1d(R3DBackbone.OUT_CHANNELS, visual_dim, 1),
            nn.BatchNorm1d(visual_dim),
            nn.ReLU(inplace=True),
        ) if use_visual else None
        self.geometry_encoder = nn.Sequential(
            nn.Conv1d(NUM_GEOMETRY_FEATURES, geometry_dim, 3, padding=1),
            nn.BatchNorm1d(geometry_dim),
            nn.ReLU(inplace=True),
        ) if use_geometry else None

        fused_dim = (visual_dim if use_visual else 0) + (geometry_dim if use_geometry else 0)
        self.head = build_head(head, fused_dim)

    def forward(self, features, geometry, mask):
        branches = []
        if self.use_visual:
            branches.append(self.visual_proj(features))
        if self.use_geometry:
            branches.append(self.geometry_encoder(geometry.transpose(1, 2)))

        fused = torch.cat(branches, dim=1) if len(branches) > 1 else branches[0]
        fused = fused * mask.unsqueeze(1).to(fused.dtype)
        return self.head(fused, mask)


# Modality configurations for the ablation, named as they are reported.
MODALITY_VARIANTS = {
    "fused": {"use_visual": True, "use_geometry": True},
    "visual_only": {"use_visual": True, "use_geometry": False},
    "geometry_only": {"use_visual": False, "use_geometry": True},
}


@torch.no_grad()
def predict_embedded(model, loader, device):
    model.eval()
    probs, labels = [], []
    for batch in loader:
        logits = model(batch["features"].to(device), batch["geometry"].to(device),
                       batch["mask"].to(device))
        probs.append(torch.softmax(logits.float(), dim=1).cpu().numpy())
        labels.append(batch["label"].numpy())
    probs = np.concatenate(probs)
    return probs, probs.argmax(axis=1), np.concatenate(labels)


def train_embedded_head(head_name, train_records, test_records, device,
                        epochs: int = 40, lr: float = 1e-3, batch_size: int = 16,
                        use_visual: bool = True, use_geometry: bool = True):
    """Train one head on cached features; return metrics on the held-out video."""
    train_labels = np.array([r["label"] for r in train_records])
    geometry_stats = _embedding_geometry_stats(train_records)

    train_ds = EmbeddingDataset(train_records, train=True, geometry_stats=geometry_stats)
    test_ds = EmbeddingDataset(test_records, train=False, geometry_stats=geometry_stats)
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, drop_last=False)
    test_loader = DataLoader(test_ds, batch_size=batch_size, shuffle=False)

    model = EmbeddedClassifier(head_name, use_visual=use_visual,
                               use_geometry=use_geometry).to(device)
    criterion = nn.CrossEntropyLoss(weight=class_weights(train_labels, device))
    optimiser = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimiser, T_max=epochs)

    for _ in range(epochs):
        model.train()
        for batch in train_loader:
            optimiser.zero_grad(set_to_none=True)
            logits = model(batch["features"].to(device), batch["geometry"].to(device),
                           batch["mask"].to(device))
            loss = criterion(logits, batch["label"].to(device))
            loss.backward()
            optimiser.step()
        scheduler.step()

    probs, preds, labels = predict_embedded(model, test_loader, device)
    return summarise(probs, preds, labels), probs, preds, labels


def _embedding_geometry_stats(records):
    """Mean/std of the geometry channels over training records only."""
    chunks = []
    for record in records:
        _, geometry, mask = record["arrays"]
        geom, m = geometry[0], mask[0]
        if m.any():
            chunks.append(geom[m])
    stacked = np.concatenate(chunks, axis=0)
    mean = stacked.mean(axis=0).astype(np.float32)
    std = stacked.std(axis=0).astype(np.float32)
    std[std < 1e-6] = 1.0
    return mean, std


def leave_one_video_out(records, head_name, device, epochs: int = 40,
                        seed: int = SEED, use_visual: bool = True,
                        use_geometry: bool = True, quiet: bool = False):
    """9-fold CV, one video held out per fold. Returns per-fold metrics + pooled."""
    fold_metrics, all_preds, all_labels, all_probs = [], [], [], []

    for video in VIDEO_NAMES:
        test_records = [r for r in records if r["video"] == video]
        train_records = [r for r in records if r["video"] != video]
        if not test_records:
            continue

        set_seed(seed)
        metrics, probs, preds, labels = train_embedded_head(
            head_name, train_records, test_records, device, epochs=epochs,
            use_visual=use_visual, use_geometry=use_geometry)
        metrics["video"] = video
        fold_metrics.append(metrics)
        all_probs.append(probs)
        all_preds.append(preds)
        all_labels.append(labels)
        if not quiet:
            LOG.info("  %-9s n=%-3d acc=%.3f macroF1=%.3f", video, metrics["n"],
                     metrics["accuracy"], metrics["macro_f1"])

    pooled_probs = np.concatenate(all_probs)
    pooled_preds = np.concatenate(all_preds)
    pooled_labels = np.concatenate(all_labels)

    return {
        "seed": int(seed),
        "use_visual": bool(use_visual),
        "use_geometry": bool(use_geometry),
        "folds": fold_metrics,
        "macro_f1_mean": float(np.mean([m["macro_f1"] for m in fold_metrics])),
        "macro_f1_std": float(np.std([m["macro_f1"] for m in fold_metrics])),
        "accuracy_mean": float(np.mean([m["accuracy"] for m in fold_metrics])),
        "accuracy_std": float(np.std([m["accuracy"] for m in fold_metrics])),
        "pooled": summarise(pooled_probs, pooled_preds, pooled_labels),
    }, pooled_probs, pooled_preds, pooled_labels


def seed_sweep(records, head_name, device, seeds, epochs: int = 40,
               use_visual: bool = True, use_geometry: bool = True):
    """Repeat the whole leave-one-video-out protocol under several seeds.

    The headline macro F1 of 0.847 +/- 0.149 was a standard deviation *across
    folds* computed from a single seed per fold, so it mixes two sources of
    variation and measures neither. This separates them:

    * ``between_fold_std`` -- spread of the per-fold means, i.e. how much the
      held-out video matters once seed noise is averaged out.
    * ``within_fold_seed_std`` -- pooled spread across seeds inside a fold, i.e.
      how much of a fold's score is initialisation luck.
    * ``fold_std_per_seed`` -- the published statistic, recomputed once per
      seed. Its spread says how reproducible the reported +/- 0.149 itself is.
    """
    per_seed, matrix = {}, []

    for seed in seeds:
        LOG.info("--- seed %d ---", seed)
        summary, _, _, _ = leave_one_video_out(
            records, head_name, device, epochs=epochs, seed=seed,
            use_visual=use_visual, use_geometry=use_geometry, quiet=True)
        per_seed[str(seed)] = summary
        matrix.append([m["macro_f1"] for m in summary["folds"]])
        LOG.info("seed %d: macroF1 %.3f +/- %.3f | pooled acc %.3f", seed,
                 summary["macro_f1_mean"], summary["macro_f1_std"],
                 summary["pooled"]["accuracy"])

    # (folds, seeds)
    matrix = np.asarray(matrix, dtype=float).T
    videos = [m["video"] for m in per_seed[str(seeds[0])]["folds"]]

    fold_means = matrix.mean(axis=1)
    fold_std_per_seed = matrix.std(axis=0)          # the published statistic
    within = np.sqrt(np.mean(matrix.var(axis=1)))   # pooled seed std

    return {
        "head": head_name,
        "seeds": [int(s) for s in seeds],
        "videos": videos,
        "epochs": epochs,
        "macro_f1_matrix": matrix.tolist(),
        "grand_mean": float(matrix.mean()),
        "between_fold_std": float(fold_means.std()),
        "within_fold_seed_std": float(within),
        "fold_std_per_seed": fold_std_per_seed.tolist(),
        "fold_std_mean": float(fold_std_per_seed.mean()),
        "fold_std_min": float(fold_std_per_seed.min()),
        "fold_std_max": float(fold_std_per_seed.max()),
        "pooled_accuracy_per_seed": [per_seed[str(s)]["pooled"]["accuracy"] for s in seeds],
        "pooled_macro_f1_per_seed": [per_seed[str(s)]["pooled"]["macro_f1"] for s in seeds],
        "per_seed": per_seed,
    }


def modality_ablation(records, head_name, device, epochs: int = 40,
                      seeds=(SEED,)):
    """Geometry-only vs visual-only vs fused, under the same LOVO protocol.

    Run over several seeds where asked, because the differences between
    modalities are only interpretable next to the seed noise measured above.
    """
    results = {}
    for name, flags in MODALITY_VARIANTS.items():
        LOG.info("--- modality: %s ---", name)
        if len(seeds) == 1:
            summary, probs, preds, labels = leave_one_video_out(
                records, head_name, device, epochs=epochs, seed=seeds[0], **flags)
        else:
            sweep = seed_sweep(records, head_name, device, seeds, epochs=epochs, **flags)
            summary = sweep["per_seed"][str(seeds[0])]
            summary["seed_sweep"] = {k: v for k, v in sweep.items() if k != "per_seed"}
        results[name] = summary
        LOG.info("%s: macroF1 %.3f +/- %.3f | pooled acc %.3f", name,
                 summary["macro_f1_mean"], summary["macro_f1_std"],
                 summary["pooled"]["accuracy"])
    return results


# --------------------------------------------------------------------------
# End-to-end staged fine-tuning
# --------------------------------------------------------------------------
def run_epoch(model, loader, criterion, device, optimiser=None, scaler=None):
    training = optimiser is not None
    model.train(training)
    total_loss, correct, seen = 0.0, 0, 0

    for batch in loader:
        clip = batch["clip"].to(device, non_blocking=True)
        geom = batch["geometry"].to(device, non_blocking=True)
        mask = batch["mask"].to(device, non_blocking=True)
        target = batch["label"].to(device, non_blocking=True)

        with torch.set_grad_enabled(training):
            with torch.autocast("cuda", enabled=(device.type == "cuda")):
                logits = model(clip, geom, mask)
                loss = criterion(logits, target)

            if training:
                optimiser.zero_grad(set_to_none=True)
                scaler.scale(loss).backward()
                scaler.unscale_(optimiser)
                torch.nn.utils.clip_grad_norm_(
                    [p for p in model.parameters() if p.requires_grad], 5.0)
                scaler.step(optimiser)
                scaler.update()

        total_loss += loss.item() * target.size(0)
        correct += (logits.argmax(1) == target).sum().item()
        seen += target.size(0)

    return total_loss / max(seen, 1), correct / max(seen, 1)


def train_end_to_end(train_entries, val_entries, device, head="temporal_fpn_bilstm",
                     stages=(1, 2, 3), max_epochs: int = MAX_EPOCHS):
    """Staged fine-tuning. Each stage resumes the previous stage's best weights.

    Unlike the original loop, each stage is a distinct optimisation problem: a
    fresh optimiser at a stage-specific learning rate over a different set of
    trainable parameters, and the best checkpoint is restored between stages.
    """
    geometry_stats = compute_geometry_stats(train_entries)
    train_loader = DataLoader(
        TrackletDataset(train_entries, augment=True, geometry_stats=geometry_stats),
        batch_size=BATCH_SIZE, shuffle=True, num_workers=NUM_WORKERS, drop_last=False)
    val_loader = DataLoader(
        TrackletDataset(val_entries, augment=False, geometry_stats=geometry_stats),
        batch_size=BATCH_SIZE, shuffle=False, num_workers=NUM_WORKERS)

    labels = np.array([e.label for e in train_entries])
    model = TrackletClassifier(head=head).to(device)
    criterion = nn.CrossEntropyLoss(weight=class_weights(labels, device))

    histories, stage_summaries = {}, []
    best_overall = None

    for stage in stages:
        model.set_stage(stage)
        trainable, total = model.trainable_backbone_parameters()
        LOG.info("Stage %d: backbone trainable %s / %s params, lr=%.1e",
                 stage, f"{trainable:,}", f"{total:,}", STAGE_LEARNING_RATES[stage])

        optimiser = torch.optim.AdamW(
            [p for p in model.parameters() if p.requires_grad],
            lr=STAGE_LEARNING_RATES[stage], weight_decay=1e-4)
        scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
            optimiser, mode="min", factor=0.5, patience=4)
        scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda"))

        history = {"train_loss": [], "val_loss": [], "train_acc": [], "val_acc": []}
        best_loss, best_state, stalled = float("inf"), None, 0

        for epoch in range(max_epochs):
            t0 = time.time()
            tr_loss, tr_acc = run_epoch(model, train_loader, criterion, device,
                                        optimiser, scaler)
            va_loss, va_acc = run_epoch(model, val_loader, criterion, device)
            scheduler.step(va_loss)

            history["train_loss"].append(tr_loss)
            history["val_loss"].append(va_loss)
            history["train_acc"].append(tr_acc)
            history["val_acc"].append(va_acc)

            if va_loss < best_loss - 1e-4:
                best_loss, stalled = va_loss, 0
                best_state = copy.deepcopy(model.state_dict())
            else:
                stalled += 1

            if epoch % 5 == 0 or epoch == max_epochs - 1:
                LOG.info("  epoch %3d  train %.4f/%.3f  val %.4f/%.3f  (%.1fs)",
                         epoch + 1, tr_loss, tr_acc, va_loss, va_acc, time.time() - t0)

            if stalled >= EARLY_STOPPING_PATIENCE:
                LOG.info("  early stop at epoch %d", epoch + 1)
                break

        if best_state is not None:
            model.load_state_dict(best_state)
        histories[f"stage{stage}"] = history
        stage_summaries.append({"stage": stage, "best_val_loss": best_loss,
                                "epochs": len(history["train_loss"]),
                                "backbone_trainable": trainable})
        best_overall = best_loss

    return model, histories, stage_summaries, geometry_stats


def _fold_validation_video(test_video: str) -> str:
    """Pick the validation video for a fold: the next sequence in canonical order.

    End-to-end training needs a validation split for early stopping and for the
    best-checkpoint restore between stages, and it cannot be the held-out test
    video without leaking it. Taking the next video in ``VIDEO_NAMES`` is
    arbitrary but fixed, so every fold trains on seven videos and no fold ever
    sees its own test sequence.
    """
    i = VIDEO_NAMES.index(test_video)
    return VIDEO_NAMES[(i + 1) % len(VIDEO_NAMES)]


def leave_one_video_out_end_to_end(entries, device, head="temporal_fpn_bilstm",
                                   max_epochs: int = 30, stages=(1, 2, 3),
                                   seed: int = SEED):
    """The headline protocol with the backbone actually training.

    Every published number for this project comes from a frozen Kinetics-400
    backbone that has never seen a KITTI crop. This runs the same nine folds
    with staged unfreezing so the two are directly comparable.
    """
    fold_results, all_probs, all_preds, all_labels = [], [], [], []

    for test_video in VIDEO_NAMES:
        val_video = _fold_validation_video(test_video)
        test_entries = [e for e in entries if e.video == test_video]
        val_entries = [e for e in entries if e.video == val_video]
        train_entries = [e for e in entries
                         if e.video not in (test_video, val_video)]
        if not test_entries or not val_entries or not train_entries:
            LOG.warning("skipping fold %s: empty train, val or test split", test_video)
            continue

        LOG.info("=== fold %s (val=%s, train=%d, test=%d) ===", test_video,
                 val_video, len(train_entries), len(test_entries))
        set_seed(seed)
        t0 = time.time()
        model, histories, stage_summaries, geometry_stats = train_end_to_end(
            train_entries, val_entries, device, head=head, stages=stages,
            max_epochs=max_epochs)

        test_loader = DataLoader(
            TrackletDataset(test_entries, augment=False, geometry_stats=geometry_stats),
            batch_size=BATCH_SIZE, shuffle=False, num_workers=NUM_WORKERS)
        probs, preds, labels = predict(model, test_loader, device)
        metrics = summarise(probs, preds, labels)
        metrics["video"] = test_video
        metrics["val_video"] = val_video
        metrics["stages"] = stage_summaries
        metrics["minutes"] = round((time.time() - t0) / 60.0, 2)

        fold_results.append(metrics)
        all_probs.append(probs)
        all_preds.append(preds)
        all_labels.append(labels)
        LOG.info("  %-9s n=%-3d acc=%.3f macroF1=%.3f (%.1f min)", test_video,
                 metrics["n"], metrics["accuracy"], metrics["macro_f1"],
                 metrics["minutes"])

        del model, histories
        if device.type == "cuda":
            torch.cuda.empty_cache()

    pooled_probs = np.concatenate(all_probs)
    pooled_preds = np.concatenate(all_preds)
    pooled_labels = np.concatenate(all_labels)

    return {
        "head": head,
        "seed": int(seed),
        "stages": list(stages),
        "max_epochs": max_epochs,
        "protocol": "leave-one-video-out, end-to-end staged fine-tuning, "
                    "validation video = next sequence in canonical order",
        "folds": fold_results,
        "macro_f1_mean": float(np.mean([m["macro_f1"] for m in fold_results])),
        "macro_f1_std": float(np.std([m["macro_f1"] for m in fold_results])),
        "accuracy_mean": float(np.mean([m["accuracy"] for m in fold_results])),
        "accuracy_std": float(np.std([m["accuracy"] for m in fold_results])),
        "total_minutes": round(sum(m["minutes"] for m in fold_results), 1),
        "pooled": summarise(pooled_probs, pooled_preds, pooled_labels),
    }, pooled_probs, pooled_preds, pooled_labels


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Train the KITTI tracklet classifier")
    parser.add_argument("--mode", default="cv",
                        choices=["cv", "ablation", "modality", "seeds", "e2e-cv",
                                 "end2end", "smoke-test"])
    parser.add_argument("--head", default="temporal_fpn_bilstm", choices=list(HEAD_VARIANTS))
    parser.add_argument("--epochs", type=int, default=40)
    parser.add_argument("--seeds", type=int, nargs="+", default=[42, 43, 44, 45, 46],
                        help="seeds for --mode seeds (and optionally --mode modality)")
    parser.add_argument("--modality-seeds", type=int, default=1,
                        help="how many of --seeds to use in --mode modality")
    parser.add_argument("--max-epochs", type=int, default=30,
                        help="per-stage epoch cap for --mode e2e-cv")
    parser.add_argument("--bootstrap", type=int, default=2000,
                        help="bootstrap resamples for per-class F1 intervals")
    parser.add_argument("--overwrite-embeddings", action="store_true")
    args = parser.parse_args()

    set_seed(SEED)
    device = get_device()
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    LOG.info("device=%s mode=%s", device, args.mode)

    entries = index_cache()
    LOG.info("%d cached tracklets", len(entries))

    if args.mode == "smoke-test":
        train_entries = [e for e in entries if e.video in CANONICAL_SPLIT["train"]][:12]
        val_entries = [e for e in entries if e.video in CANONICAL_SPLIT["val"]][:6]
        model, histories, summaries, _ = train_end_to_end(
            train_entries, val_entries, device, head=args.head, stages=(1,), max_epochs=2)
        LOG.info("smoke test OK: %s", summaries)
        if device.type == "cuda":
            LOG.info("peak VRAM: %.2f GB", torch.cuda.max_memory_allocated() / 1e9)
        return

    if args.mode == "e2e-cv":
        from src.evaluate import (bootstrap_per_class_f1, plot_confusion_matrix,
                                  plot_per_class_ci, text_report)
        summary, probs, preds, labels = leave_one_video_out_end_to_end(
            entries, device, head=args.head, max_epochs=args.max_epochs, seed=SEED)
        LOG.info("end-to-end LOVO: macroF1 %.3f +/- %.3f | pooled accuracy %.3f "
                 "(%.1f min total)", summary["macro_f1_mean"], summary["macro_f1_std"],
                 summary["pooled"]["accuracy"], summary["total_minutes"])
        print(text_report(preds, labels))

        summary["bootstrap"] = bootstrap_per_class_f1(preds, labels,
                                                      n_boot=args.bootstrap, seed=SEED)
        save_json(summary, RUNS_DIR / f"e2e_cv_{args.head}.json")
        plot_confusion_matrix(preds, labels,
                              "End-to-end leave-one-video-out (pooled, n=293)",
                              "confusion_matrix_lovo_end2end.png")
        plot_per_class_ci(summary["bootstrap"], "per_class_f1_ci_end2end.png")
        return

    LOG.info("precomputing frozen-backbone embeddings ...")
    t0 = time.time()
    records = precompute_embeddings(entries, device, overwrite=args.overwrite_embeddings)
    load_embedding_arrays(records)
    LOG.info("embeddings ready for %d tracklets (%.1fs)", len(records), time.time() - t0)

    if args.mode == "modality":
        from src.evaluate import plot_modality
        seeds = tuple(args.seeds[:max(1, args.modality_seeds)])
        results = modality_ablation(records, args.head, device,
                                    epochs=args.epochs, seeds=seeds)
        save_json(results, RUNS_DIR / "modality_ablation.json")
        plot_modality(results)
        return

    if args.mode == "seeds":
        from src.evaluate import plot_seed_variance
        sweep = seed_sweep(records, args.head, device, args.seeds, epochs=args.epochs)
        LOG.info("grand mean macroF1 %.3f | between-fold std %.3f | "
                 "within-fold seed std %.3f | published-style fold std %.3f "
                 "(range %.3f-%.3f)", sweep["grand_mean"], sweep["between_fold_std"],
                 sweep["within_fold_seed_std"], sweep["fold_std_mean"],
                 sweep["fold_std_min"], sweep["fold_std_max"])
        save_json(sweep, RUNS_DIR / f"seed_sweep_{args.head}.json")
        plot_seed_variance(sweep)
        return

    if args.mode == "ablation":
        from src.evaluate import plot_ablation
        results = {}
        for head_name in HEAD_VARIANTS:
            LOG.info("--- ablation: %s ---", head_name)
            summary, *_ = leave_one_video_out(records, head_name, device, epochs=args.epochs)
            results[head_name] = summary
            LOG.info("%s: macroF1 %.3f +/- %.3f | pooled acc %.3f",
                     head_name, summary["macro_f1_mean"], summary["macro_f1_std"],
                     summary["pooled"]["accuracy"])
        save_json(results, RUNS_DIR / "ablation.json")
        plot_ablation(results)
        return

    if args.mode == "cv":
        from src.evaluate import (bootstrap_per_class_f1, plot_confusion_matrix,
                                  plot_per_class_ci, text_report)
        summary, probs, preds, labels = leave_one_video_out(
            records, args.head, device, epochs=args.epochs)
        LOG.info("macroF1 %.3f +/- %.3f | pooled accuracy %.3f",
                 summary["macro_f1_mean"], summary["macro_f1_std"],
                 summary["pooled"]["accuracy"])
        print(text_report(preds, labels))
        summary["bootstrap"] = bootstrap_per_class_f1(preds, labels,
                                                      n_boot=args.bootstrap, seed=SEED)
        plot_per_class_ci(summary["bootstrap"])
        save_json(summary, RUNS_DIR / f"cv_{args.head}.json")
        plot_confusion_matrix(preds, labels,
                              "Leave-one-video-out (pooled, n=293)",
                              "confusion_matrix_lovo.png")
        plot_confusion_matrix(preds, labels,
                              "Leave-one-video-out, row-normalised",
                              "confusion_matrix_lovo_normalised.png", normalize=True)
        return

    if args.mode == "end2end":
        from src.evaluate import plot_confusion_matrix, plot_learning_curves, text_report
        train_entries = [e for e in entries if e.video in CANONICAL_SPLIT["train"]]
        val_entries = [e for e in entries if e.video in CANONICAL_SPLIT["val"]]
        test_entries = [e for e in entries if e.video in CANONICAL_SPLIT["test"]]

        model, histories, summaries, geometry_stats = train_end_to_end(
            train_entries, val_entries, device, head=args.head)

        test_loader = DataLoader(
            TrackletDataset(test_entries, augment=False, geometry_stats=geometry_stats),
            batch_size=BATCH_SIZE, shuffle=False)
        probs, preds, labels = predict(model, test_loader, device)
        metrics = summarise(probs, preds, labels)
        LOG.info("held-out Video_13: acc %.3f macroF1 %.3f", metrics["accuracy"],
                 metrics["macro_f1"])
        print(text_report(preds, labels))

        save_json({"stages": summaries, "test": metrics, "history": histories},
                  RUNS_DIR / "end2end.json")
        torch.save({"state_dict": model.state_dict(),
                    "geometry_stats": geometry_stats,
                    "head": args.head}, RUNS_DIR / "end2end_model.pt")
        for name, history in histories.items():
            plot_learning_curves(history, f"End-to-end fine-tuning ({name})",
                                 f"learning_curves_{name}.png")
        plot_confusion_matrix(preds, labels, "Held-out Video_13 (n=27)",
                              "confusion_matrix_video13.png")


if __name__ == "__main__":
    main()
