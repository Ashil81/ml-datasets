from __future__ import annotations

import os
import threading
from typing import Dict, Iterable, List, Optional, Tuple

from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DC, DCTERMS, FOAF, OWL, RDF, RDFS, SKOS, XSD


_SERIALIZE_MIME: Dict[str, str] = {
    "turtle": "text/turtle",
    "ttl": "text/turtle",
    "json-ld": "application/ld+json",
    "jsonld": "application/ld+json",
    "xml": "application/rdf+xml",
    "rdfxml": "application/rdf+xml",
    "nt": "application/n-triples",
    "ntriples": "application/n-triples",
    "trig": "application/trig",
}


class OntologyManager:
    def __init__(self, store_path: str) -> None:
        self.store_path = store_path
        self._graph = Graph()
        self._lock = threading.RLock()
        self._bind_common_namespaces()
        if os.path.exists(self.store_path) and os.path.getsize(self.store_path) > 0:
            # Try to guess format from extension; default to turtle
            fmt = self._guess_format(self.store_path)
            self._graph.parse(self.store_path, format=fmt)
        else:
            # Ensure directory exists
            os.makedirs(os.path.dirname(self.store_path), exist_ok=True)
            # Start with an empty graph
            self._graph = Graph()
            self._bind_common_namespaces()

    def _bind_common_namespaces(self) -> None:
        self._graph.bind("rdf", RDF)
        self._graph.bind("rdfs", RDFS)
        self._graph.bind("owl", OWL)
        self._graph.bind("xsd", XSD)
        self._graph.bind("foaf", FOAF)
        self._graph.bind("dc", DC)
        self._graph.bind("dcterms", DCTERMS)
        self._graph.bind("skos", SKOS)

    def _guess_format(self, path_or_name: str) -> str:
        name = path_or_name.lower()
        if name.endswith(".ttl"):
            return "turtle"
        if name.endswith(".json") or name.endswith(".jsonld"):
            return "json-ld"
        if name.endswith(".xml") or name.endswith(".rdf"):
            return "xml"
        if name.endswith(".nt"):
            return "nt"
        if name.endswith(".trig"):
            return "trig"
        return "turtle"

    @property
    def graph(self) -> Graph:
        return self._graph

    def save(self, fmt: str = "turtle") -> None:
        with self._lock:
            self._graph.serialize(destination=self.store_path, format=fmt)

    def load(self, *, source_path: Optional[str] = None, content: Optional[str] = None, fmt: Optional[str] = None, replace: bool = True) -> int:
        """
        Load triples from a file path or a string. If replace is True, replaces the graph; otherwise merges.
        Returns number of triples after load.
        """
        if not source_path and content is None:
            raise ValueError("Either source_path or content must be provided")
        if fmt is None:
            fmt = self._guess_format(source_path) if source_path else "turtle"
        with self._lock:
            target = Graph() if replace else self._graph
            if source_path:
                target.parse(source_path, format=fmt)
            if content is not None:
                target.parse(data=content, format=fmt)
            if replace:
                self._graph = target
                self._bind_common_namespaces()
            # Persist
            self.save(fmt="turtle")
            return len(self._graph)

    def _to_node(self, value: str, node_type: str = "iri", datatype: Optional[str] = None, lang: Optional[str] = None):
        node_type = (node_type or "iri").lower()
        if node_type in ("iri", "uri"):
            return URIRef(value)
        if node_type in ("bnode", "blank"):
            return BNode(value)
        # literal
        dtype_ref = URIRef(datatype) if datatype else None
        return Literal(value, lang=lang, datatype=dtype_ref)

    def add_triple(self, subject: str, predicate: str, obj_value: str, obj_type: str = "iri", obj_datatype: Optional[str] = None, obj_lang: Optional[str] = None) -> Tuple[str, str, str]:
        s = self._to_node(subject, "iri")
        p = self._to_node(predicate, "iri")
        o = self._to_node(obj_value, obj_type, obj_datatype, obj_lang)
        with self._lock:
            self._graph.add((s, p, o))
            self.save()
        return (str(s), str(p), self._node_to_str(o))

    def remove_triples(self, subject: Optional[str] = None, predicate: Optional[str] = None, obj_value: Optional[str] = None, obj_type: str = "iri") -> int:
        s = URIRef(subject) if subject else None
        p = URIRef(predicate) if predicate else None
        o = self._to_node(obj_value, obj_type) if obj_value is not None else None
        with self._lock:
            to_remove = list(self._graph.triples((s, p, o)))
            for triple in to_remove:
                self._graph.remove(triple)
            if to_remove:
                self.save()
            return len(to_remove)

    def get_triples(self, subject: Optional[str] = None, predicate: Optional[str] = None, obj_value: Optional[str] = None, obj_type: str = "iri") -> List[Dict[str, str]]:
        s = URIRef(subject) if subject else None
        p = URIRef(predicate) if predicate else None
        o = self._to_node(obj_value, obj_type) if obj_value is not None else None
        results: List[Dict[str, str]] = []
        with self._lock:
            for ss, pp, oo in self._graph.triples((s, p, o)):
                results.append({
                    "subject": str(ss),
                    "predicate": str(pp),
                    "object": self._node_to_str(oo),
                    "object_type": self._node_type(oo),
                })
        return results

    def print_graph(self, fmt: str = "turtle") -> Tuple[str, str]:
        fmt = (fmt or "turtle").lower()
        if fmt not in _SERIALIZE_MIME:
            raise ValueError(f"Unsupported format: {fmt}")
        with self._lock:
            data = self._graph.serialize(format=fmt)
        # rdflib returns bytes for some formats on some versions
        if isinstance(data, bytes):
            data = data.decode("utf-8")
        return data, _SERIALIZE_MIME[fmt]

    def sparql(self, query: str):
        with self._lock:
            qres = self._graph.query(query)
        # Handle result types
        if qres.type == "ASK":
            return {"boolean": bool(qres)}
        if qres.type in ("SELECT",):
            # Convert rows to list of dicts with stringified nodes
            vars_order = [str(v) for v in qres.vars]
            rows: List[Dict[str, Optional[str]]] = []
            for row in qres:
                row_dict: Dict[str, Optional[str]] = {}
                for idx, var in enumerate(vars_order):
                    value = row[idx]
                    row_dict[var] = self._node_to_str(value) if value is not None else None
                rows.append(row_dict)
            return {"vars": vars_order, "rows": rows}
        if qres.type in ("CONSTRUCT", "DESCRIBE"):
            g = Graph()
            for t in qres.graph:
                g.add(t)
            text, mime = self._serialize_graph(g, fmt="turtle")
            return {"graph": text, "mime": mime}
        # Fallback
        return {"result": str(qres)}

    def _serialize_graph(self, g: Graph, fmt: str = "turtle") -> Tuple[str, str]:
        data = g.serialize(format=fmt)
        if isinstance(data, bytes):
            data = data.decode("utf-8")
        return data, _SERIALIZE_MIME.get(fmt, "text/plain")

    def _node_type(self, node) -> str:
        if isinstance(node, URIRef):
            return "iri"
        if isinstance(node, BNode):
            return "bnode"
        return "literal"

    def _node_to_str(self, node) -> str:
        if isinstance(node, Literal):
            if node.language:
                return f"{node}"  # language-tag preserved in string
            if node.datatype:
                return f"{node}"
            return str(node)
        return str(node)
