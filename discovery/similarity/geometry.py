"""Forward-only additive ridge fit with a numerical null-space constraint."""

from functools import lru_cache

import numpy as np

THRESHOLD = 0.5
TOLERANCE = 1e-9


def normalized(x):
    x = np.asarray(x, dtype=float)
    length = np.linalg.norm(x)
    if x.ndim != 1 or not np.isfinite(length) or length == 0:
        raise ValueError("expected a nonzero finite vector")
    return x / length


@lru_cache(maxsize=1)
def vectors(size):
    import spacy
    if size not in ("md", "lg"):
        raise ValueError("expected md or lg")
    nlp = spacy.load("en_core_web_" + size, exclude=[
        "tok2vec", "tagger", "parser", "attribute_ruler", "lemmatizer", "ner"])
    if nlp.meta["version"] != "3.8.0":
        raise ValueError("unexpected vector version")
    table = nlp.vocab.vectors

    @lru_cache(maxsize=4096)
    def lookup(word):
        # No unknown-token fallback or decomposition of phrasal verbs.
        index = table.find(key=word.lower())
        return None if index < 0 else normalized(table.data[index])

    return lookup


def features(left, right):
    a, b = normalized(left), normalized(right)
    if a.shape != b.shape:
        raise ValueError("different vector widths")
    return np.r_[1.0, a @ b, np.abs(a - b)]


def fit(x, y, keep, penalty=0.1):
    """Solve for a correction to raw cosine. The floor omits regularization."""
    x, y, keep = (np.asarray(z, dtype=float) for z in (x, y, keep))
    if (x.ndim != 2 or not len(x) or x.shape[1] < 2 or y.shape != (len(x),)
            or keep.ndim != 2 or keep.shape[1] != x.shape[1]
            or not all(np.isfinite(z).all() for z in (x, y, keep))
            or not np.isfinite(penalty) or penalty <= 0):
        raise ValueError("invalid ridge problem")
    # Project without materializing a full basis for the orthogonal complement.
    _, s, vt = np.linalg.svd(keep, full_matrices=False)
    rank = int(np.sum(s > s.max(initial=0) * 1e-12))
    q = vt[:rank]
    design = x - (x @ q.T) @ q
    u, singular, vt = np.linalg.svd(design, full_matrices=False)
    active = singular > 1e-12 * np.linalg.norm(x)
    u, singular, vt = u[:, active], singular[active], vt[active]
    residual = y - x[:, 1]
    coeff = u.T @ residual
    delta = vt.T @ (coeff * singular / (singular**2 + penalty))
    delta -= q.T @ (q @ delta)
    drift = float(np.max(np.abs(keep @ delta), initial=0))
    if not np.isfinite(delta).all() or drift > TOLERANCE:
        raise ArithmeticError("protected constraint failed")
    return delta, {"protected_rank": rank, "fit_rank": len(singular),
                   "floor_sse": float(np.linalg.norm(residual - u @ coeff)**2),
                   "fit_sse": float(np.linalg.norm(residual - x @ delta)**2),
                   "max_drift": drift}


def score(row, delta):
    result = row[1] + row @ delta
    if not np.isfinite(result):
        raise ValueError("nonfinite score")
    return float(result)


def allow_update(baseline, trial, drift):
    return (0 <= drift <= TOLERANCE and trial["false_positives"] == 0
            and trial["true_positives"] > baseline["true_positives"])
