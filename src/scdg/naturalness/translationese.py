"""Translation-vs-native classifier (brief §8e).

Design: for each of 5 languages, 200 content specs are realized twice, once directly from the spec
("native"/from-spec, label 0) and once by translating the English realization (label 1). A
classifier that can tell the two apart means the spec route still differs measurably from
translation; if it cannot, the spec route is not measurably producing translationese (relative to
translation). The same code runs on any two labelled sets, e.g. human-translated vs native text.

* Features: character 1–4-gram TF-IDF (script-agnostic, no tokenizer needed), optionally plus
  per-text naturalness features (e.g. Goldfish bits per byte, length).
* Model: L2 logistic regression (scikit-learn defaults).
* Evaluation: grouped K-fold over item ids, so both versions of a spec are always in the same fold
  (otherwise the classifier can learn content, not style).
* Test: permutation test that swaps the two labels within each item (the exchangeable unit), giving
  a p-value for "AUC above chance"; plus a bootstrap CI over items for ROC AUC.

Decision rule (default, to be confirmed in the pre-registration): the spec route "reads as
translation" when the permutation p < 0.05 AND the AUC lower CI bound > 0.60. A language that
meets it is flagged for swap or regeneration.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Sequence

import numpy as np

AUC_FLOOR = 0.60
ALPHA = 0.05


@dataclass
class TranslationeseResult:
    n_items: int
    n_texts: int
    accuracy: float
    auc: float
    auc_ci: tuple[float, float]
    perm_p: float
    n_perm: int
    flagged: bool
    top_features: list[tuple[str, float]] = field(default_factory=list)

    def as_dict(self) -> dict:
        d = asdict(self)
        d["auc_ci"] = list(self.auc_ci)
        return d


def _vectorizer(max_features: int):
    from sklearn.feature_extraction.text import TfidfVectorizer

    return TfidfVectorizer(
        analyzer="char_wb", ngram_range=(1, 4), sublinear_tf=True, min_df=2, max_features=max_features
    )


def _cv_scores(texts, labels, groups, extra, n_splits, seed, max_features) -> np.ndarray:
    """Out-of-fold P(label = 1) for every text, with vectorizer fit inside each fold."""
    from scipy.sparse import csr_matrix, hstack
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GroupKFold
    from sklearn.preprocessing import StandardScaler

    texts = np.asarray(texts, dtype=object)
    probs = np.zeros(len(texts))
    try:
        cv = GroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    except TypeError:  # scikit-learn < 1.6
        cv = GroupKFold(n_splits=n_splits)
    for tr, te in cv.split(texts, labels, groups):
        vec = _vectorizer(max_features)
        Xtr, Xte = vec.fit_transform(texts[tr]), vec.transform(texts[te])
        if extra is not None:
            sc = StandardScaler().fit(extra[tr])
            Xtr = hstack([Xtr, csr_matrix(sc.transform(extra[tr]))]).tocsr()
            Xte = hstack([Xte, csr_matrix(sc.transform(extra[te]))]).tocsr()
        clf = LogisticRegression(max_iter=2000)
        clf.fit(Xtr, labels[tr])
        probs[te] = clf.predict_proba(Xte)[:, 1]
    return probs


def _auc(y: np.ndarray, p: np.ndarray) -> float:
    from sklearn.metrics import roc_auc_score

    return float(roc_auc_score(y, p))


def translationese_test(
    texts: Sequence[str],
    labels: Sequence[int],
    groups: Sequence[str],
    *,
    extra_features: np.ndarray | None = None,
    n_splits: int = 5,
    n_perm: int = 200,
    n_boot: int = 1000,
    seed: int = 0,
    max_features: int = 50000,
    auc_floor: float = AUC_FLOOR,
    alpha: float = ALPHA,
) -> TranslationeseResult:
    """Run the classifier and the permutation test. ``labels``: 0 native/from-spec, 1 translated."""
    y = np.asarray(labels, dtype=int)
    g = np.asarray(groups)
    if set(np.unique(y)) != {0, 1}:
        raise ValueError("labels must contain both 0 and 1")
    extra = None if extra_features is None else np.asarray(extra_features, dtype=float).reshape(len(y), -1)
    uniq, ginv = np.unique(g, return_inverse=True)
    n_splits = min(n_splits, len(uniq))
    rng = np.random.default_rng(seed)

    p = _cv_scores(texts, y, g, extra, n_splits, seed, max_features)
    acc = float(((p >= 0.5).astype(int) == y).mean())
    auc = _auc(y, p)

    # Bootstrap over items for the AUC interval.
    members = [np.flatnonzero(ginv == k) for k in range(len(uniq))]
    boots = []
    for _ in range(n_boot):
        idx = np.concatenate([members[k] for k in rng.integers(0, len(uniq), len(uniq))])
        if len(np.unique(y[idx])) == 2:
            boots.append(_auc(y[idx], p[idx]))
    lo, hi = (float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))) if boots else (np.nan, np.nan)

    # Permutation null: within each item, randomly flip which text carries which label.
    null = []
    for _ in range(n_perm):
        yp = y.copy()
        for m in members:
            if rng.random() < 0.5:
                yp[m] = 1 - yp[m]
        pp = _cv_scores(texts, yp, g, extra, n_splits, seed, max_features)
        null.append(_auc(yp, pp))
    perm_p = (1 + sum(a >= auc for a in null)) / (1 + len(null)) if n_perm else float("nan")

    # Features most indicative of translation, from a fit on all data (descriptive only).
    top: list[tuple[str, float]] = []
    try:
        from sklearn.linear_model import LogisticRegression

        vec = _vectorizer(max_features)
        X = vec.fit_transform(np.asarray(texts, dtype=object))
        coef = LogisticRegression(max_iter=2000).fit(X, y).coef_[0]
        names = vec.get_feature_names_out()
        order = np.argsort(coef)
        top = [(str(names[i]), float(coef[i])) for i in order[::-1][:15]] + [
            (str(names[i]), float(coef[i])) for i in order[:15]
        ]
    except ValueError:
        pass

    flagged = bool(perm_p < alpha and lo > auc_floor)
    return TranslationeseResult(len(uniq), len(y), acc, auc, (lo, hi), perm_p, n_perm, flagged, top)
