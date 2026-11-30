"""Cheap check B: a small text model that runs on a plain CPU.

Word and character counts feed a linear classifier. Character pieces let it
cope with OCR mistakes and with more than one script. It trains in seconds."""
from pathlib import Path
from typing import Sequence

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from docsort.taxonomy import DocType


class SmallModel:
    def __init__(self, seed: int = 7) -> None:
        self.seed = seed
        self._pipeline: Pipeline | None = None
        self._labels: tuple[DocType, ...] = ()

    def fit(self, texts: Sequence[str], labels: Sequence[DocType]) -> "SmallModel":
        if len(set(labels)) < 2:
            raise ValueError("the small model needs examples of at least two different types")
        features = FeatureUnion([
            ("words", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True)),
            ("pieces", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)),
        ])
        classifier = LogisticRegression(C=10.0, class_weight="balanced", max_iter=2000,
                                        random_state=self.seed)
        self._pipeline = Pipeline([("features", features), ("classifier", classifier)])
        self._pipeline.fit(list(texts), [int(label) for label in labels])
        self._labels = tuple(DocType(int(c)) for c in self._pipeline.named_steps["classifier"].classes_)
        return self

    def predict_proba(self, text: str) -> dict[DocType, float]:
        """A confidence for every type seen in training; the values sum to 1."""
        if self._pipeline is None:
            raise RuntimeError("the small model has not been trained yet")
        row = self._pipeline.predict_proba([text])[0]
        return {label: float(p) for label, p in zip(self._labels, row)}

    def predict_proba_many(self, texts: Sequence[str]) -> list[dict[DocType, float]]:
        """`predict_proba` for many texts in one pass, which is far quicker than one at a time."""
        if self._pipeline is None:
            raise RuntimeError("the small model has not been trained yet")
        if not texts:
            return []
        rows = self._pipeline.predict_proba(list(texts))
        return [{label: float(p) for label, p in zip(self._labels, row)} for row in rows]

    def top(self, text: str) -> tuple[DocType, float]:
        probs = self.predict_proba(text)
        best = max(probs, key=probs.get)
        return best, probs[best]

    def save(self, path: Path) -> None:
        joblib.dump({"seed": self.seed, "pipeline": self._pipeline, "labels": self._labels}, Path(path))

    @classmethod
    def load(cls, path: Path) -> "SmallModel":
        saved = joblib.load(Path(path))
        model = cls(seed=saved["seed"])
        model._pipeline = saved["pipeline"]
        model._labels = saved["labels"]
        return model
