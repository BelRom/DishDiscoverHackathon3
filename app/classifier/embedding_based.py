import asyncio
import numpy as np
from sentence_transformers import SentenceTransformer
import logging
from typing import Dict, Optional, Tuple, List
import torch


class EmbeddingBasedClassifier:
    """Classifier using sentence-transformers embeddings.

    Model is loaded lazily to avoid heavy work at import time.
    """

    def __init__(self, model_path: str = "./models/xlm-r-nli-stsb", device: str | None = None):
        self.logger = logging.getLogger("modelclassify.Classifier")
        self._model_path = model_path
        self._model: Optional[SentenceTransformer] = None
        # Cache for (label, description) → embedding
        self._label_embedding_cache: Dict[Tuple[str, str], np.ndarray] = {}
        self._device = device or ("cuda" if torch.cuda.is_available() else "cpu")

    def _ensure_model(self) -> None:
        if self._model is None:
            self.logger.info("Loading SentenceTransformer model from %s on %s", self._model_path, self._device)
            self._model = SentenceTransformer(self._model_path, device=self._device)

    def invalidate_cache(self) -> None:
        """Clear label embedding cache, e.g. after labels update."""
        self._label_embedding_cache.clear()
        self.logger.info("Label embedding cache cleared")

    def _safe_normalize(self, v: np.ndarray) -> np.ndarray:
        norm = np.linalg.norm(v)
        return v if norm == 0 else v / norm

    async def preload_examples(self, examples: Optional[Dict[str, List[str]]] = None) -> None:
        """Pre-encode and cache embeddings for provided label descriptions and examples.

        This can be called at application startup to avoid on-first-request latency.
        """
        if examples is None:
            return

        self._ensure_model()
        assert self._model is not None
        loop = asyncio.get_running_loop()

        for label, texts in examples.items():
            for text in texts:
                key = (label, text)
                if key in self._label_embedding_cache:
                    continue
                try:
                    emb = await loop.run_in_executor(None, self._model.encode, [text])
                    self._label_embedding_cache[key] = np.asarray(emb[0])
                except Exception:
                    self.logger.exception("Failed to encode example for label %s", label)

    async def classify_text(
        self,
        text: str,
        labels: Dict[str, str],
        threshold: float = 0.5,
        examples: Optional[Dict[str, List[str]]] = None,
    ) -> Dict[str, Optional[str]]:
        """Return best matching label by cosine similarity using label descriptions and optional examples."""

        self._ensure_model()
        assert self._model is not None
        loop = asyncio.get_running_loop()

        # 1. Embed and cache label descriptions and examples
        label_vectors: Dict[str, List[np.ndarray]] = {}

        for label, description in labels.items():
            key = (label, description)
            if key not in self._label_embedding_cache:
                emb = await loop.run_in_executor(None, self._model.encode, [description])
                self._label_embedding_cache[key] = np.asarray(emb[0])
            label_vectors.setdefault(label, []).append(self._label_embedding_cache[key])

            # Добавим примеры писем
            if examples and label in examples:
                for example_text in examples[label]:
                    ex_key = (label, example_text)
                    if ex_key not in self._label_embedding_cache:
                        emb = await loop.run_in_executor(None, self._model.encode, [example_text])
                        self._label_embedding_cache[ex_key] = np.asarray(emb[0])
                    label_vectors[label].append(self._label_embedding_cache[ex_key])

        # 2. Embed input text
        input_vec = await loop.run_in_executor(None, self._model.encode, [text])
        input_embedding = self._safe_normalize(np.asarray(input_vec[0]))

        # 3. Compute similarity with each label (avg over all its vectors)
        best_label = None
        best_score = -1.0
        scores = []

        for label, vectors in label_vectors.items():
            if not vectors:
                continue
            avg_vector = np.mean(vectors, axis=0)
            avg_vector = self._safe_normalize(avg_vector)
            score = float(np.dot(input_embedding, avg_vector))
            scores.append((label, score))
            if score > best_score:
                best_score = score
                best_label = label

        not_defined = best_score < threshold
        predicted_label = None if not_defined else best_label

        # Логируем отсортированные оценки
        try:
            sorted_scores = sorted(scores, key=lambda x: x[1], reverse=True)
            scores_str = ", ".join([f"{lbl}={sc:.6f}" for lbl, sc in sorted_scores])
            self.logger.info("label scores: %s", scores_str)
        except Exception:
            self.logger.info("label scores (raw): %s", scores)

        if not_defined:
            self.logger.info(
                "classification: Not defined (best_score=%.6f threshold=%.6f)",
                best_score, threshold
            )
        else:
            self.logger.info("classification: predicted='%s' score=%.6f", predicted_label, best_score)

        return {
            "label": predicted_label or "Not defined",
            "best_label": best_label,
            "score": round(best_score, 6),
            "threshold": threshold,
            "not_defined": not_defined
        }
