import json
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


print("Health:", client.get("/healthz").json())

# Print initial graph
resp = client.get("/print", params={"format": "turtle"})
print("Print TTL status:", resp.status_code)
assert resp.status_code == 200

# Get triples for ex:alice
alice_iri = "http://example.org/alice"
hasName = "http://example.org/hasName"

resp = client.get("/get", params={"subject": alice_iri})
print("Alice triples count:", resp.json().get("count"))

# Set a new triple
resp = client.post(
    "/set",
    json={
        "subject": alice_iri,
        "predicate": hasName,
        "objectValue": "Alice A.",
        "objectType": "literal",
    },
)
print("Set response:", resp.json())
assert resp.status_code == 200

# Query via SPARQL
query = """
PREFIX ex: <http://example.org/>
SELECT ?s ?o WHERE { ex:alice ex:hasName ?o . BIND(ex:alice AS ?s) }
"""
resp = client.post("/sparql", json={"query": query})
print("SPARQL rows:", json.dumps(resp.json(), indent=2))

# Remove one triple
resp = client.post(
    "/remove",
    json={
        "subject": alice_iri,
        "predicate": hasName,
        "objectValue": "Alice A.",
        "objectType": "literal",
    },
)
print("Removed:", resp.json())
