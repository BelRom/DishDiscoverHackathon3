import logging
from pathlib import Path
from typing import Dict

from app.classifier.embedding_based import EmbeddingBasedClassifier
from app.domain.examples import build_examples

log = logging.getLogger(__name__)

async def preload_model_and_examples(
    classifier: EmbeddingBasedClassifier,
    labels: Dict[str, str],
    project_root: Path,
    max_per_label: int = 3,
) -> None:
    try:
        log.info("Startup: preloading model and examples")
        examples = build_examples(labels, project_root=project_root, max_per_label=max_per_label)
        await classifier.preload_examples(examples)
        log.info("Startup: preload complete")
    except Exception:
        log.exception("Startup preload failed")
