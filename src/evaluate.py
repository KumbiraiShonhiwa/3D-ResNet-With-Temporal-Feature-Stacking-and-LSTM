"""Metrics, plots and prediction dumps.

Every metric here passes ``zero_division=0`` and takes an explicit ``labels``
list. The original notebook did neither, so it emitted a wall of
UndefinedMetricWarning and silently reported 0.00 for classes that simply had no
test samples -- Video_13 contains no Pedestrian and no Cyclist at all.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import (ConfusionMatrixDisplay, accuracy_score,
                             average_precision_score, classification_report,
                             confusion_matrix, f1_score)

from src.config import CLASS_NAMES, FIGURES_DIR, NUM_CLASSES


@torch.no_grad()
def predict(model, loader, device) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return ``(probabilities, predictions, labels)`` for a whole loader."""
    model.eval()
    probs, labels = [], []
    for batch in loader:
        logits = model(batch["clip"].to(device, non_blocking=True),
                       batch["geometry"].to(device, non_blocking=True),
                       batch["mask"].to(device, non_blocking=True))
        probs.append(torch.softmax(logits.float(), dim=1).cpu().numpy())
        labels.append(batch["label"].numpy())

    probs = np.concatenate(probs) if probs else np.zeros((0, NUM_CLASSES))
    labels = np.concatenate(labels) if labels else np.zeros(0, dtype=int)
    return probs, probs.argmax(axis=1), labels


def per_class_average_precision(probs: np.ndarray, labels: np.ndarray) -> dict:
    """AP per class, ``None`` where the split contains no positive example.

    Reporting 0.0 for an absent class -- as the original code did -- drags the
    mean down and reads as a model failure rather than a missing test sample.
    """
    out = {}
    for idx, name in enumerate(CLASS_NAMES):
        positives = (labels == idx)
        out[name] = (float(average_precision_score(positives.astype(int), probs[:, idx]))
                     if positives.any() else None)
    return out


def summarise(probs: np.ndarray, preds: np.ndarray, labels: np.ndarray) -> dict:
    """Headline metrics for one evaluation split."""
    present = sorted(set(labels.tolist()))
    ap = per_class_average_precision(probs, labels)
    measured_ap = [v for v in ap.values() if v is not None]

    counts = np.bincount(labels, minlength=NUM_CLASSES)
    weighted_map = (float(sum(ap[CLASS_NAMES[c]] * counts[c] for c in present
                              if ap[CLASS_NAMES[c]] is not None) / counts.sum())
                    if counts.sum() else 0.0)

    return {
        "n": int(len(labels)),
        "accuracy": float(accuracy_score(labels, preds)) if len(labels) else 0.0,
        # Macro-F1 over classes actually present; averaging in absent classes as
        # zero would misreport a data gap as a model failure.
        "macro_f1": float(f1_score(labels, preds, labels=present, average="macro",
                                   zero_division=0)) if len(labels) else 0.0,
        "weighted_f1": float(f1_score(labels, preds, average="weighted",
                                      zero_division=0)) if len(labels) else 0.0,
        "classes_present": [CLASS_NAMES[c] for c in present],
        "average_precision": ap,
        "macro_map": float(np.mean(measured_ap)) if measured_ap else 0.0,
        "weighted_map": weighted_map,
    }


def per_class_f1(preds: np.ndarray, labels: np.ndarray) -> dict:
    """F1 per class, ``None`` where the split contains no example of that class."""
    scores = f1_score(labels, preds, labels=list(range(NUM_CLASSES)),
                      average=None, zero_division=0)
    present = set(labels.tolist())
    return {name: (float(scores[i]) if i in present else None)
            for i, name in enumerate(CLASS_NAMES)}


def bootstrap_per_class_f1(preds: np.ndarray, labels: np.ndarray,
                           n_boot: int = 2000, seed: int = 0,
                           alpha: float = 0.05) -> dict:
    """Percentile bootstrap confidence intervals for per-class and macro F1.

    This exists to put a number on the dataset's class census rather than to
    improve it. Truck (n=7) and Cyclist (n=9) are the whole population of those
    classes in KITTI's nine sequences, so their point F1 is estimated from a
    handful of tracklets; resampling the 293 pooled predictions shows how wide
    that estimate actually is. No amount of training narrows these intervals --
    only more labelled Trucks and Cyclists would.

    Resampling is over tracklets, which is the unit of prediction. A bootstrap
    replicate can omit a rare class entirely; those replicates contribute no
    value for that class and are counted in ``n_effective``.
    """
    rng = np.random.default_rng(seed)
    n = len(labels)
    draws = {name: [] for name in CLASS_NAMES}
    macro = []

    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        b_labels, b_preds = labels[idx], preds[idx]
        present = sorted(set(b_labels.tolist()))
        if not present:
            continue
        macro.append(f1_score(b_labels, b_preds, labels=present,
                              average="macro", zero_division=0))
        scores = f1_score(b_labels, b_preds, labels=list(range(NUM_CLASSES)),
                          average=None, zero_division=0)
        for i, name in enumerate(CLASS_NAMES):
            if i in present:
                draws[name].append(float(scores[i]))

    lo_q, hi_q = 100 * alpha / 2, 100 * (1 - alpha / 2)
    point = per_class_f1(preds, labels)
    counts = np.bincount(labels, minlength=NUM_CLASSES)

    out = {}
    for i, name in enumerate(CLASS_NAMES):
        values = np.asarray(draws[name], dtype=float)
        out[name] = {
            "support": int(counts[i]),
            "f1": point[name],
            "ci_low": float(np.percentile(values, lo_q)) if values.size else None,
            "ci_high": float(np.percentile(values, hi_q)) if values.size else None,
            "ci_width": (float(np.percentile(values, hi_q) - np.percentile(values, lo_q))
                         if values.size else None),
            "n_effective": int(values.size),
        }

    macro = np.asarray(macro, dtype=float)
    return {
        "n_boot": int(n_boot),
        "alpha": alpha,
        "per_class": out,
        "macro_f1": {
            "f1": float(f1_score(labels, preds, labels=sorted(set(labels.tolist())),
                                 average="macro", zero_division=0)),
            "ci_low": float(np.percentile(macro, lo_q)) if macro.size else None,
            "ci_high": float(np.percentile(macro, hi_q)) if macro.size else None,
        },
    }


def text_report(preds: np.ndarray, labels: np.ndarray) -> str:
    return classification_report(labels, preds, labels=list(range(NUM_CLASSES)),
                                 target_names=CLASS_NAMES, zero_division=0)


def plot_confusion_matrix(preds, labels, title: str, filename: str,
                          normalize: bool = False) -> Path:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cm = confusion_matrix(labels, preds, labels=list(range(NUM_CLASSES)))
    if normalize:
        with np.errstate(invalid="ignore", divide="ignore"):
            cm = np.nan_to_num(cm / cm.sum(axis=1, keepdims=True))

    fig, ax = plt.subplots(figsize=(7, 6))
    ConfusionMatrixDisplay(cm, display_labels=CLASS_NAMES).plot(
        ax=ax, cmap="Blues", colorbar=False,
        values_format=".2f" if normalize else "d")
    ax.set_title(title)
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
    plt.tight_layout()

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    path = FIGURES_DIR / filename
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_learning_curves(history: dict, title: str, filename: str) -> Path:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
    epochs = range(1, len(history["train_loss"]) + 1)

    axes[0].plot(epochs, history["train_loss"], label="Train", color="#2196F3")
    axes[0].plot(epochs, history["val_loss"], label="Validation", color="#FF5722", ls="--")
    axes[0].set_title("Loss")
    axes[0].set_xlabel("Epoch")
    axes[0].set_ylabel("Cross-entropy")

    axes[1].plot(epochs, [a * 100 for a in history["train_acc"]],
                 label="Train", color="#2196F3")
    axes[1].plot(epochs, [a * 100 for a in history["val_acc"]],
                 label="Validation", color="#FF5722", ls="--")
    axes[1].set_title("Accuracy")
    axes[1].set_xlabel("Epoch")
    axes[1].set_ylabel("Accuracy (%)")

    for ax in axes:
        ax.legend()
        ax.grid(alpha=0.3)

    fig.suptitle(title)
    plt.tight_layout()

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    path = FIGURES_DIR / filename
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_ablation(results: dict, filename: str = "ablation_macro_f1.png") -> Path:
    """Horizontal bar chart of macro-F1 (mean +/- std) per head variant."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    names = list(results)
    means = [results[n]["macro_f1_mean"] for n in names]
    stds = [results[n]["macro_f1_std"] for n in names]
    order = np.argsort(means)

    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.barh([names[i].replace("_", " ") for i in order], [means[i] for i in order],
            xerr=[stds[i] for i in order], color="#4CAF50", alpha=0.85,
            error_kw={"ecolor": "#37474F", "capsize": 4})
    ax.set_xlabel("Macro F1 (leave-one-video-out mean, error bars = 1 std)")
    ax.set_title("Temporal head ablation")
    ax.grid(axis="x", alpha=0.3)
    plt.tight_layout()

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    path = FIGURES_DIR / filename
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_modality(results: dict, filename: str = "modality_ablation.png") -> Path:
    """Grouped bars: macro F1 and pooled accuracy per modality configuration."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    names = list(results)
    means = [results[n]["macro_f1_mean"] for n in names]
    stds = [results[n]["macro_f1_std"] for n in names]
    pooled = [results[n]["pooled"]["accuracy"] for n in names]
    x = np.arange(len(names))

    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.bar(x - 0.2, means, 0.4, yerr=stds, label="Macro F1 (fold mean)",
           color="#4CAF50", alpha=0.85,
           error_kw={"ecolor": "#37474F", "capsize": 4})
    ax.bar(x + 0.2, pooled, 0.4, label="Pooled accuracy", color="#2196F3", alpha=0.85)
    ax.set_xticks(x)
    ax.set_xticklabels([n.replace("_", " ") for n in names])
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Score")
    ax.set_title("Modality ablation (leave-one-video-out, error bars = 1 std)")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    path = FIGURES_DIR / filename
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_per_class_ci(bootstrap: dict,
                      filename: str = "per_class_f1_ci.png") -> Path:
    """Per-class F1 with bootstrap CIs, annotated with support.

    The point of the figure is the width of the Truck and Cyclist intervals.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rows = [(name, d) for name, d in bootstrap["per_class"].items()
            if d["f1"] is not None and d["ci_low"] is not None]
    names = [r[0] for r in rows]
    f1s = np.array([r[1]["f1"] for r in rows])
    lo = np.array([r[1]["ci_low"] for r in rows])
    hi = np.array([r[1]["ci_high"] for r in rows])
    y = np.arange(len(rows))

    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.errorbar(f1s, y, xerr=[f1s - lo, hi - f1s], fmt="o", color="#37474F",
                ecolor="#E53935", elinewidth=2, capsize=5, markersize=7)
    for i, (name, d) in enumerate(rows):
        ax.annotate(f"n={d['support']}", (1.02, i), va="center", fontsize=9)
    ax.set_yticks(y)
    ax.set_yticklabels(names)
    ax.set_xlim(0, 1.15)
    ax.set_xlabel(f"F1 with {int((1 - bootstrap['alpha']) * 100)}% bootstrap "
                  f"interval ({bootstrap['n_boot']} resamples of 293 tracklets)")
    ax.set_title("Per-class F1 reliability is bounded by class support")
    ax.grid(axis="x", alpha=0.3)
    plt.tight_layout()

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    path = FIGURES_DIR / filename
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_seed_variance(sweep: dict,
                       filename: str = "seed_variance.png") -> Path:
    """Per-fold macro F1 across seeds: how much of the 0.149 std is seed noise."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    videos = sweep["videos"]
    matrix = np.asarray(sweep["macro_f1_matrix"], dtype=float)  # (folds, seeds)
    x = np.arange(len(videos))

    fig, ax = plt.subplots(figsize=(10, 4.8))
    for s, seed in enumerate(sweep["seeds"]):
        ax.scatter(x, matrix[:, s], s=38, alpha=0.75, label=f"seed {seed}")
    ax.errorbar(x, matrix.mean(axis=1), yerr=matrix.std(axis=1), fmt="_",
                color="#37474F", markersize=22, elinewidth=2, capsize=5,
                label="fold mean +/- seed std")
    ax.set_xticks(x)
    ax.set_xticklabels([v.replace("Video_", "V") for v in videos])
    ax.set_ylim(0, 1.05)
    ax.set_xlabel("Held-out video")
    ax.set_ylabel("Macro F1")
    ax.set_title(f"Seed variance within folds ({len(sweep['seeds'])} seeds)")
    ax.legend(fontsize=8, ncol=3)
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    path = FIGURES_DIR / filename
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path
