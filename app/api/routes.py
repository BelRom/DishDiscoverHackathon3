from __future__ import annotations

import csv
import io
import json
import logging
import sys
from pathlib import Path as _Path, PurePosixPath
from typing import Dict, List

import pandas as pd
from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile
from fastapi.templating import Jinja2Templates
from starlette.responses import HTMLResponse, JSONResponse, StreamingResponse

# Ensure project root is on sys.path so top-level packages can be imported
sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))

from app.mailextractor.preprocess_eml_file import preprocess_eml_upload_file
from app.classifier.embedding_based import EmbeddingBasedClassifier
from app.domain.examples import extract_text

log = logging.getLogger(__name__)

def create_router(
    templates: Jinja2Templates,
    classifier: EmbeddingBasedClassifier,
    labels: Dict[str, str],
    project_root,
):
    router = APIRouter()

    @router.get("/", response_class=HTMLResponse)
    def index(request: Request):
        try:
            return templates.TemplateResponse("site_page.html", {"request": request})
        except Exception as e:
            log.error("Template error: %s", str(e))
            raise HTTPException(status_code=500, detail="Internal Server Error")

    @router.post("/upload-dataset")
    async def upload_dataset(
        request: Request,
        labels_xlsx: UploadFile = File(...),
        mails: List[UploadFile] = File(...),
    ):
        # 1) read labels from XLSX
        try:
            xlsx_bytes = await labels_xlsx.read()
            df = pd.read_excel(io.BytesIO(xlsx_bytes))
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to read xlsx: {e}")

        if "Название категории" not in df.columns or "Описание" not in df.columns:
            raise HTTPException(
                status_code=400,
                detail=f"XLSX must contain columns: 'Название категории', 'Описание'. Got: {list(df.columns)}",
            )

        new_labels: Dict[str, str] = {}
        for _, row in df.iterrows():
            name = str(row["Название категории"]).strip()
            desc = "" if pd.isna(row["Описание"]) else str(row["Описание"]).strip()
            if name:
                new_labels[name] = desc

        if not new_labels:
            raise HTTPException(status_code=400, detail="No labels loaded from xlsx")

        # 2) build examples from uploaded folder structure
        examples: Dict[str, List[str]] = {}
        MAX_PER_LABEL = 10

        for f in mails:
            parts = list(PurePosixPath(f.filename).parts)
            if not parts:
                continue

            if parts[0].lower() == "mails":
                parts = parts[1:]

            if len(parts) < 2:
                continue

            label = parts[0].strip()
            if not label:
                continue

            if len(examples.get(label, [])) >= MAX_PER_LABEL:
                continue

            try:
                parsed = await preprocess_eml_upload_file(f)
                text = extract_text(parsed)
                if text and text.strip():
                    examples.setdefault(label, []).append(text)
            except Exception:
                log.exception("Failed to parse uploaded eml: %s", f.filename)

        # 3) save into app.state and warmup
        request.app.state.labels = new_labels
        request.app.state.examples = examples
        request.app.state.inited = True

        classifier.invalidate_cache()
        if examples:
            await classifier.preload_examples(examples)

        examples_total = sum(len(v) for v in examples.values())

        return JSONResponse(
            {
                "ok": True,
                "labels_count": len(new_labels),
                "examples_labels_count": len(examples),
                "examples_total": examples_total,
            }
        )

    @router.post("/upload-eml")
    async def upload_eml(
        request: Request,
        files: List[UploadFile] = File(...),
        export: str | None = Query(default=None, description="csv | jsonl"),
    ):
        # STRICT: dataset must be initialized via /upload-dataset
        active_labels = getattr(request.app.state, "labels", None)
        active_examples = getattr(request.app.state, "examples", None)
        inited = getattr(request.app.state, "inited", False)

        if not inited or active_labels is None or active_examples is None:
            raise HTTPException(
                status_code=400,
                detail="Dataset not initialized. Upload labels.xlsx + mails/ via /upload-dataset",
            )

        parsed_list = []
        for f in files:
            parsed = await preprocess_eml_upload_file(f)
            parsed_list.append((f, parsed))

        results = []
        for f, parsed in parsed_list:
            text = extract_text(parsed)
            classification = await classifier.classify_text(
                text=text,
                labels=active_labels,
                threshold=0.2,
                examples=active_examples,
            )
            results.append(
                {
                    "filename": f.filename,
                    "title": parsed.get("subject", ""),
                    "best_label": classification.get("best_label", ""),
                    "score": classification.get("score", ""),
                    "not_defined": classification.get("not_defined", ""),
                }
            )

        if export is None:
            return JSONResponse({"files": results})

        export = export.lower().strip()

        if export == "csv":
            buf = io.StringIO()
            fieldnames = ["filename", "title", "best_label", "score", "not_defined"]
            writer = csv.DictWriter(buf, fieldnames=fieldnames)
            writer.writeheader()
            for row in results:
                writer.writerow(row)

            data = buf.getvalue().encode("utf-8-sig")
            return StreamingResponse(
                io.BytesIO(data),
                media_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": 'attachment; filename="classification_results.csv"'},
            )

        if export == "jsonl":
            lines = "\n".join(json.dumps(row, ensure_ascii=False) for row in results) + "\n"
            data = lines.encode("utf-8")
            return StreamingResponse(
                io.BytesIO(data),
                media_type="application/x-ndjson; charset=utf-8",
                headers={"Content-Disposition": 'attachment; filename="classification_results.jsonl"'},
            )

        raise HTTPException(status_code=400, detail="export must be one of: csv, jsonl")

    return router
