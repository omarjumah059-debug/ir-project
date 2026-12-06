import json
from pathlib import Path

from elasticsearch import Elasticsearch

ROOT = Path(__file__).resolve().parent.parent
MAPPING_FILE = ROOT / "mapping" / "reuters_index.json"
ES_URL = "http://localhost:9200"
INDEX = "reuters"


def get_client():
    return Elasticsearch(ES_URL)


def create_index(es, index=INDEX):
    config = json.loads(MAPPING_FILE.read_text(encoding="utf-8"))
    es.indices.delete(index=index, ignore_unavailable=True)
    es.indices.create(index=index, settings=config["settings"], mappings=config["mappings"])


def show_tokens(es, label, **kwargs):
    res = es.indices.analyze(index=INDEX, **kwargs)
    tokens = [t["token"] for t in res["tokens"]]
    print(f"{label:<20}", tokens)


def main():
    es = get_client()
    print("Elasticsearch", es.info()["version"]["number"])

    create_index(es)
    print("Index created:", INDEX)
    print()

    show_tokens(es, "content", field="content", text="Showers continued throughout the week in <b>Bahia</b>")
    show_tokens(es, "title", field="title", text="BAHIA COCOA REVIEW")
    show_tokens(es, "title.autocomplete", field="title.autocomplete", text="Cocoa")
    show_tokens(es, "autocomplete query", analyzer="autocomplete_search", text="Coc")


if __name__ == "__main__":
    main()