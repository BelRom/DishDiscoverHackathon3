print("FastAPI файл загружается...")

import sys
from pathlib import Path as _Path
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.classifier.embedding_based import EmbeddingBasedClassifier
from app.core.config import PROJECT_ROOT, BASE_DIR
from app.core.logging import setup_logging
from app.core.templates import init_templates
from app.api.middleware import process_time_middleware
from app.api.routes import create_router

project_root = _Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))


def create_app() -> FastAPI:
    setup_logging(logging.INFO)

    templates = init_templates(BASE_DIR / "templates")

    classifier = EmbeddingBasedClassifier(model_path="./models/bge-m3")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            await classifier.preload_examples(None)
        except Exception:
            logging.exception("Startup warmup failed")
        yield

    app = FastAPI(lifespan=lifespan)

    # middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.middleware("http")(process_time_middleware)

    # STRICT: dataset must be uploaded via /upload-dataset
    app.state.labels = None
    app.state.examples = None
    app.state.inited = False

    router = create_router(
        templates=templates,
        classifier=classifier,
        labels={},  
        project_root=PROJECT_ROOT,
    )
    app.include_router(router)

    return app


app = create_app()
