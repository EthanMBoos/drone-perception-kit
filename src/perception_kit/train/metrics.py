"""Scores. Plain numpy, so the tests run without a dataset or a GPU."""

import numpy as np


def confusion(truth: np.ndarray, pred: np.ndarray, classes: int, ignore: int = 255) -> np.ndarray:
    """Rows are the true class, columns the predicted one."""
    keep = truth != ignore
    counts = np.bincount(truth[keep].astype(np.int64) * classes + pred[keep], minlength=classes**2)
    return counts.reshape(classes, classes)


def iou(cm: np.ndarray) -> np.ndarray:
    """Per class: pixels right, over pixels that are or were called that class."""
    hit = np.diag(cm)
    return hit / np.maximum(cm.sum(0) + cm.sum(1) - hit, 1)


def merge(cm: np.ndarray, group: np.ndarray, groups: int) -> np.ndarray:
    """Confusion matrix of coarser classes; group[k] is the coarse class of fine class k."""
    out = np.zeros((groups, groups), np.int64)
    np.add.at(out, (group[:, None], group[None, :]), cm)
    return out


def depth_errors(truth: np.ndarray, pred: np.ndarray) -> dict:
    """truth and pred in meters; truth <= 0 marks a pixel with no measurement."""
    keep = truth > 0
    t, p = truth[keep], np.maximum(pred[keep], 1e-6)
    ratio = np.maximum(t / p, p / t)
    return {
        "abs_rel": float((np.abs(p - t) / t).mean()),
        "mae_m": float(np.abs(p - t).mean()),
        "delta1": float((ratio < 1.25).mean()),
    }
