from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class LoadRequest(BaseModel):
    source_path: Optional[str] = Field(None, description="Path to RDF file to load")
    content: Optional[str] = Field(None, description="Raw RDF content to load")
    format: Optional[str] = Field(None, description="Serialization format; e.g., turtle, json-ld, xml")
    replace: bool = Field(True, description="Replace the current graph instead of merging")


class TriplePattern(BaseModel):
    subject: Optional[str] = None
    predicate: Optional[str] = None
    object: Optional[str] = Field(None, alias="objectValue")
    object_type: str = Field("iri", alias="objectType")


class SetTripleRequest(BaseModel):
    subject: str
    predicate: str
    object: str = Field(alias="objectValue")
    object_type: str = Field("iri", alias="objectType")
    datatype: Optional[str] = None
    language: Optional[str] = None


class RemoveTripleRequest(TriplePattern):
    pass


class SparqlRequest(BaseModel):
    query: str


class QueryResult(BaseModel):
    vars: List[str]
    rows: List[dict]
