import os


def get_store_path() -> str:
    return os.environ.get("ONTOLOGY_STORE_PATH", "/workspace/data/ontology.ttl")
