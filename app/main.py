from __future__ import annotations

import logging
from typing import Optional

from fastapi import Body, FastAPI, HTTPException, Query, Response
from fastapi.responses import PlainTextResponse, JSONResponse

from .config import get_store_path
from .models import (
    LoadRequest,
    RemoveTripleRequest,
    SetTripleRequest,
    SparqlRequest,
)
from .ontology_manager import OntologyManager


logger = logging.getLogger(__name__)
app = FastAPI(title="Ontology Information Management Platform")

manager = OntologyManager(store_path=get_store_path())


@app.get("/healthz")
def healthz():
    return {"status": "ok", "triples": len(manager.graph)}


@app.post("/load")
def load(req: LoadRequest):
    try:
        total = manager.load(
            source_path=req.source_path,
            content=req.content,
            fmt=req.format,
            replace=req.replace,
        )
        return {"triples": total}
    except Exception as exc:  # noqa: BLE001
        logger.exception("Load failed")
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/print")
def print_graph(format: str = Query("turtle", alias="format")):
    try:
        text, mime = manager.print_graph(format)
        if mime == "application/ld+json":
            return JSONResponse(content=text)
        return Response(content=text, media_type=mime)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/get")
def get_triples(
    subject: Optional[str] = None,
    predicate: Optional[str] = None,
    objectValue: Optional[str] = None,
    objectType: str = "iri",
):
    try:
        triples = manager.get_triples(subject, predicate, objectValue, objectType)
        return {"count": len(triples), "triples": triples}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/set")
def set_triple(req: SetTripleRequest):
    try:
        s, p, o = manager.add_triple(
            subject=req.subject,
            predicate=req.predicate,
            obj_value=req.object,
            obj_type=req.object_type,
            obj_datatype=req.datatype,
            obj_lang=req.language,
        )
        return {"subject": s, "predicate": p, "object": o}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/remove")
def remove_triples(req: RemoveTripleRequest):
    try:
        removed = manager.remove_triples(
            subject=req.subject,
            predicate=req.predicate,
            obj_value=req.object,
            obj_type=req.object_type,
        )
        return {"removed": removed}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/sparql")
def sparql(req: SparqlRequest):
    try:
        result = manager.sparql(req.query)
        return result
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
