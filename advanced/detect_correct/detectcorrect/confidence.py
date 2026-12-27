"""Measures for a confidence: area under the ROC curve, calibration, and risk against coverage."""

from collections.abc import Sequence
from typing import Any

import numpy as np

BINS = 10
SHARES = (0, 5, 10, 15, 20, 30, 40, 50)  # percent that goes to a person


def auroc(confidence: np.ndarray, wrong: np.ndarray) -> float | None:
    """The chance that a wrong item has a lower confidence than a right one. Ties count one half."""
    n_wrong = int(wrong.sum())
    if n_wrong == 0 or n_wrong == len(wrong):
        return None
    values, place, count = np.unique(-confidence, return_inverse=True, return_counts=True)
    ranks = (np.cumsum(count) - (count - 1) / 2)[place]
    return float((ranks[wrong].sum() - n_wrong * (n_wrong + 1) / 2) / (n_wrong * (len(wrong) - n_wrong)))


def calibration(confidence: np.ndarray, right: np.ndarray, bins: int = BINS) -> tuple[float, list[dict[str, Any]]]:
    """The expected calibration error with bins of equal width, and the curve."""
    place = np.minimum((confidence * bins).astype(int), bins - 1)
    curve = [{"from": b / bins, "to": (b + 1) / bins, "n": int(m.sum()), "confidence": float(confidence[m].mean()),
              "right": float(right[m].mean())} for b in range(bins) if (m := place == b).any()]
    return sum(c["n"] * abs(c["confidence"] - c["right"]) for c in curve) / len(confidence), curve


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def platt(train_p: np.ndarray, train_right: np.ndarray, p: np.ndarray) -> np.ndarray:
    """Platt scaling: a logistic curve over the logit of the probability, fitted on other speakers."""
    from sklearn.linear_model import LogisticRegression
    model = LogisticRegression(alpha=1e-6).fit(_logit(train_p)[:, None], train_right)
    return model.predict_proba(_logit(p)[:, None])[:, 1]


def combined(train: Sequence[np.ndarray], train_right: np.ndarray, test: Sequence[np.ndarray]) -> np.ndarray:
    """A logistic model over [confidence, does the second system disagree], fitted on other speakers."""
    from sklearn.linear_model import LogisticRegression
    rows = [np.column_stack([_logit(p), d]) for p, d in (train, test)]
    return LogisticRegression(alpha=1e-6).fit(rows[0], train_right).predict_proba(rows[1])[:, 1]


def risk_coverage(confidence: np.ndarray, wrong: np.ndarray, shares: Sequence[int] = SHARES) -> list[dict[str, Any]]:
    """How many errors stay when the lowest-confidence share goes to a person, who is assumed to correct every one."""
    order = np.argsort(confidence, kind="stable")
    result = []
    for share in shares:
        read = int(np.ceil(share / 100 * len(order)))
        left = int(wrong[order[read:]].sum())
        kept = len(order) - read
        result.append({"percent_to_person": share, "read": read, "wrong_left": left, "kept": kept,
                       "wrong_rate_of_kept": left / kept if kept else None, "caught": int(wrong.sum()) - left})
    return result
