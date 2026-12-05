import html
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "reuters21578"

REUTERS_RE = re.compile(r"<REUTERS(.*?)>(.*?)</REUTERS>", re.S)
ATTR_RE = re.compile(r'(\w+)="([^"]*)"')
D_RE = re.compile(r"<D>(.*?)</D>", re.S)
CONTROL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
DATE_RE = re.compile(r"(\d{1,2})-([A-Za-z]{3})-(\d{4})\s+(\d+):(\d{2}):(\d{2})")
SIGNATURE_RE = re.compile(r"\s*reuters?\s*$", re.I)


def get_tag(block, tag):
    m = re.search(rf"<{tag}\b[^>]*>(.*?)</{tag}>", block, re.S)
    if m:
        return m.group(1)
    return None


def clean(text):
    if text is None:
        return ""
    text = html.unescape(text)
    text = CONTROL_RE.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_date(raw):
    m = DATE_RE.search(raw or "")
    if not m:
        return None
    day, month, year, hour, minute, second = m.groups()
    month = month.title()
    try:
        d = datetime.strptime(f"{day}-{month}-{year} {hour}:{minute}:{second}", "%d-%b-%Y %H:%M:%S")
    except ValueError:
        d = datetime.strptime(f"{day}-{month}-{year}", "%d-%b-%Y")
    return d.strftime("%Y-%m-%dT%H:%M:%S")


def parse_authors(raw):
    text = clean(raw)
    if not text:
        return []
    text = re.sub(r"^by\s+", "", text, flags=re.I)
    text = re.sub(r",?\s*reuters?\W*\w?$", "", text, flags=re.I)

    authors = []
    for name in re.split(r"\s+and\s+", text):
        if name.isupper() or name.islower():
            name = name.title()
        parts = name.split()
        if not parts:
            continue
        authors.append({
            "first_name": " ".join(parts[:-1]) or None,
            "last_name": parts[-1],
            "email": None,
        })
    return authors


def parse_article(attrs_raw, block, stats):
    attrs = dict(ATTR_RE.findall(attrs_raw))

    m = re.search(r'<TEXT\s*(?:TYPE="(\w+)")?', block)
    doc_type = "NORM"
    if m and m.group(1):
        doc_type = m.group(1)

    title = clean(get_tag(block, "TITLE"))
    body = clean(get_tag(block, "BODY"))
    dateline = clean(get_tag(block, "DATELINE")).rstrip(" -").strip()

    stats["missing_title"] += not title
    stats["missing_body"] += not body
    stats["missing_dateline"] += not dateline
    stats["type_" + doc_type] += 1

    if doc_type == "UNPROC":
        raw_text = html.unescape(get_tag(block, "TEXT") or "")
        lines = [clean(line) for line in raw_text.splitlines()]
        lines = [line for line in lines if line]
        if not title and lines:
            title = lines[0]
        if not body:
            body = " ".join(lines[1:])

    body = SIGNATURE_RE.sub("", body)

    places = [clean(p) for p in D_RE.findall(get_tag(block, "PLACES") or "")]
    topics = [clean(t) for t in D_RE.findall(get_tag(block, "TOPICS") or "")]

    return {
        "id": attrs.get("NEWID"),
        "title": title,
        "content": body,
        "date": parse_date(get_tag(block, "DATE")),
        "dateline": dateline,
        "places": places,
        "topics": topics,
        "authors": parse_authors(get_tag(block, "AUTHOR")),
        "type": doc_type,
    }


def parse_file(path, stats):
    text = path.read_text(encoding="latin-1")
    for attrs_raw, block in REUTERS_RE.findall(text):
        yield parse_article(attrs_raw, block, stats)


def parse_collection(data_dir=DATA_DIR, stats=None):
    if stats is None:
        stats = Counter()
    files = sorted(Path(data_dir).glob("reut2-*.sgm"))
    if not files:
        raise FileNotFoundError(f"no .sgm files in {data_dir}")
    for path in files:
        yield from parse_file(path, stats)


def main():
    stats = Counter()
    articles = list(parse_collection(stats=stats))

    print("Articles read    :", len(articles))
    print("Missing title    :", stats["missing_title"])
    print("Missing body     :", stats["missing_body"])
    print("Missing dateline :", stats["missing_dateline"])
    print("NORM / BRIEF / UNPROC :", stats["type_NORM"], stats["type_BRIEF"], stats["type_UNPROC"])
    print("Without date     :", sum(1 for a in articles if a["date"] is None))
    print("With author      :", sum(1 for a in articles if a["authors"]))

    first = next(a for a in articles if a["id"] == "1")
    first = dict(first, content=first["content"][:80] + " ...")
    print()
    print(json.dumps(first, indent=2))


if __name__ == "__main__":
    main()