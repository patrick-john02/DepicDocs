# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "depicdocs",
#   "bm25s==0.3.18",
#   "chonkie==1.7.0",
#   "langchain-text-splitters==1.2.0",
#   "numpy>=2",
# ]
# [tool.uv.sources]
# depicdocs = { path = "..", editable = true }
# ///
"""Compare table chunking methods on Open-WikiTable questions.

Run ``uv run benchmarks/table_retrieval.py``. Add ``--embed`` to also score dense
retrieval with a local Ollama server. See benchmarks/README.md for the method.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import subprocess
import tarfile
from collections.abc import Callable
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from urllib.request import Request, urlopen

import bm25s
import numpy as np
from chonkie import TableChunker
from langchain_text_splitters import RecursiveCharacterTextSplitter

from depicdocs import linearize_document

HERE = Path(__file__).parent
DATA_URL = (
    "https://raw.githubusercontent.com/sean0042/Open_WikiTable/"
    "39a5a379503c2fc431e27dcac6f9d297b4ee6d65/data/data.tar.gz"
)
DATA_SHA256 = "ebf10a68a5c06f77a4f3bcd39ff0347a7ac51cb8d6d9e21b00fd843f6e1f52b1"
OLLAMA_URL = "http://localhost:11434/api/embed"
EMBED_MODEL = "nomic-embed-text"
SEED = 13
TOP_K = 5
LOOKUP_SQL = re.compile(r"SELECT (\w+) FROM \w+ WHERE (.+)")
CONDITION = re.compile(r"(\w+) = '((?:[^']|'')*)'")


@dataclass(frozen=True)
class Question:
    text: str
    table: str
    headers: tuple[str, ...]  # The answer column and every condition column.
    cells: tuple[str, ...]  # Their values in the single row that answers the question.


@dataclass(frozen=True)
class Chunk:
    table: str
    title: str
    body: str

    @property
    def text(self) -> str:
        return f"{self.title}\n\n{self.body}"


def squash(text: str) -> str:
    return " ".join(text.replace("\\|", "|").split()).casefold()


def load(cache: Path) -> tuple[dict, dict]:
    archive = cache / "open_wikitable.tar.gz"
    if not archive.exists():
        cache.mkdir(parents=True, exist_ok=True)
        with urlopen(DATA_URL, timeout=120) as response:
            archive.write_bytes(response.read())
    if hashlib.sha256(archive.read_bytes()).hexdigest() != DATA_SHA256:
        raise RuntimeError(f"Checksum mismatch for {archive}; delete it and retry.")
    with tarfile.open(archive) as tar:
        questions, tables = (json.load(tar.extractfile(f"{n}.json")) for n in ("test", "tables"))
    return questions, tables


def column_records(columns: dict) -> list[dict]:
    keys = next(iter(columns.values()))
    return [{name: values[key] for name, values in columns.items()} for key in keys]


def label(name: str) -> str:
    return " ".join(name.replace("_", " ").split())


def build_dataset(
    cache: Path, limit: int | None
) -> tuple[dict[str, tuple[str, str]], list[Question]]:
    """Return Markdown tables by ID and questions answered by exactly one table row."""
    raw_questions, raw_tables = load(cache)
    source = {}
    for table in column_records(raw_tables):
        rows = [[" ".join(str(cell).split()) for cell in row] for row in table["rows"]]
        source[table["original_table_id"]] = (table, table["header"], rows)

    questions, tables = [], {}
    for item in column_records(raw_questions):
        if item["original_table_id"] not in source:
            continue
        table, header, rows = source[item["original_table_id"]]
        if len(set(header)) != len(header) or any(len(row) != len(header) for row in rows):
            continue
        lines = [[label(name) for name in header], ["---"] * len(header)]
        lines += [[cell.replace("|", "\\|") for cell in row] for row in rows]
        titles = dict.fromkeys([table["page_title"], table["section_title"]])
        tables[item["original_table_id"]] = (
            " > ".join(str(title) for title in titles if title),
            "\n".join("| " + " | ".join(line) + " |" for line in lines),
        )

        lookup = LOOKUP_SQL.fullmatch(item["sql"] or "")
        conditions = CONDITION.findall(lookup[2]) if lookup else []
        if not conditions or " AND ".join(f"{c} = '{v}'" for c, v in conditions) != lookup[2]:
            continue
        names = [lookup[1], *(column for column, _ in conditions)]
        if any(name not in header for name in names):
            continue
        positions = [header.index(name) for name in names]
        wanted = [squash(value.replace("''", "'")) for _, value in conditions]
        matches = [r for r in rows if [squash(r[p]) for p in positions[1:]] == wanted]
        if len(matches) != 1 or not matches[0][positions[0]]:
            continue
        questions.append(
            Question(
                item["question"],
                item["original_table_id"],
                tuple(squash(label(name)) for name in names),
                tuple(squash(matches[0][p]) for p in positions),
            )
        )
    random.Random(SEED).shuffle(questions)
    return tables, questions[:limit]


def methods(size: int, overlap: int) -> dict[str, Callable[[str], list[str]]]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=size, chunk_overlap=overlap)
    chonkie = TableChunker(tokenizer="character", chunk_size=size)
    return {
        "LangChain recursive": splitter.split_text,
        "Chonkie TableChunker": lambda text: [chunk.text for chunk in chonkie.chunk(text)],
        "DepicDocs + LangChain recursive": lambda text: splitter.split_text(
            linearize_document(text)
        ),
    }


def evidence(question: Question, chunk: Chunk) -> tuple[bool, bool]:
    """Return whether the answering row is present, and whether its headers are too."""
    if question.table != chunk.table:
        return False, False
    row = any(
        all(cell in line for cell in question.cells) for line in map(squash, chunk.body.split("\n"))
    )
    body = squash(chunk.body)
    headers = all(re.search(rf"(?<!\w){re.escape(h)}(?!\w)", body) for h in question.headers)
    return row, row and headers


def tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def rank_bm25(questions: list[Question], chunks: list[Chunk]) -> np.ndarray:
    index = bm25s.BM25()
    index.index([tokens(chunk.text) for chunk in chunks], show_progress=False)
    queries = [tokens(question.text) for question in questions]
    return index.retrieve(queries, k=TOP_K, show_progress=False).documents


def embed(texts: list[str], prefix: str) -> np.ndarray:
    vectors = []
    for start in range(0, len(texts), 128):
        body = {
            "model": EMBED_MODEL,
            "input": [prefix + text for text in texts[start : start + 128]],
        }
        request = Request(
            OLLAMA_URL, json.dumps(body).encode(), {"Content-Type": "application/json"}
        )
        with urlopen(request, timeout=300) as response:
            vectors.extend(json.load(response)["embeddings"])
    matrix = np.asarray(vectors, dtype=np.float32)
    return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)


def rank_dense(questions: list[Question], chunks: list[Chunk]) -> np.ndarray:
    documents = embed([chunk.text for chunk in chunks], "search_document: ")
    queries = embed([question.text for question in questions], "search_query: ")
    return np.argsort(-(queries @ documents.T), axis=1, kind="stable")[:, :TOP_K]


def score(questions: list[Question], chunks: list[Chunk], ranking: np.ndarray) -> dict:
    found = np.array(
        [[evidence(q, chunks[i]) for i in row] for q, row in zip(questions, ranking, strict=True)]
    )
    return {
        "row@1": found[:, 0, 0],
        "row@5": found[:, :, 0].any(axis=1),
        "row_with_headers@1": found[:, 0, 1],
        "row_with_headers@5": found[:, :, 1].any(axis=1),
    }


def interval(values: np.ndarray, groups: np.ndarray) -> list[float]:
    """Return a 95% bootstrap interval in points, resampling whole tables."""
    groups = np.unique(groups, return_inverse=True)[1]
    counts = np.bincount(groups)
    sums = np.bincount(groups, weights=values.astype(float))
    draws = np.random.default_rng(SEED).integers(0, len(counts), (2000, len(counts)))
    means = sums[draws].sum(axis=1) / counts[draws].sum(axis=1)
    return [round(100 * float(x), 1) for x in np.percentile(means, [2.5, 97.5])]


def run(tables: dict, questions: list[Question], size: int, overlap: int, dense: bool) -> dict:
    groups = np.unique([question.table for question in questions], return_inverse=True)[1]
    long = np.array([len(tables[question.table][1]) > size for question in questions])
    scores, report = {}, {}
    for name, split in methods(size, overlap).items():
        chunks = [
            Chunk(table, title, body)
            for table, (title, markdown) in tables.items()
            for body in split(markdown)
        ]
        by_table: dict[str, list[Chunk]] = {}
        for chunk in chunks:
            by_table.setdefault(chunk.table, []).append(chunk)
        intact = np.array([any(evidence(q, c)[1] for c in by_table[q.table]) for q in questions])
        scores[name] = {"intact": intact}
        rankers = {"bm25": rank_bm25} | ({"dense": rank_dense} if dense else {})
        for ranker, rank in rankers.items():
            for metric, values in score(questions, chunks, rank(questions, chunks)).items():
                scores[name][f"{ranker}_{metric}"] = values
        lengths = [len(chunk.body) for chunk in chunks]
        report[name] = {
            "chunks": len(chunks),
            "characters": sum(lengths),
            "longest_chunk": max(lengths),
            "all": {m: round(100 * float(v.mean()), 1) for m, v in scores[name].items()},
            "long_tables": {
                m: round(100 * float(v[long].mean()), 1) for m, v in scores[name].items()
            },
        }
    ours = scores["DepicDocs + LangChain recursive"]
    for name in scores:
        if scores[name] is not ours:
            gains = {m: ours[m].astype(int) - v.astype(int) for m, v in scores[name].items()}
            report[name]["depicdocs_gain_ci95"] = {
                "all": {m: interval(gain, groups) for m, gain in gains.items()},
                "long_tables": {m: interval(gain[long], groups[long]) for m, gain in gains.items()},
            }
    return {
        "chunk_size": size,
        "chunk_overlap": overlap,
        "long_table_questions": int(long.sum()),
    } | {"methods": report}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=HERE / ".cache")
    parser.add_argument("--questions", type=int, help="Sample size (default: every question)")
    parser.add_argument("--chunk-sizes", type=int, nargs="+", default=[1000])
    parser.add_argument("--embed", action="store_true", help="Also score dense retrieval (Ollama)")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    tables, questions = build_dataset(args.cache, args.questions)
    packages = ("depicdocs", "langchain-text-splitters", "chonkie", "bm25s")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip()
    result = {
        "depicdocs_commit": commit,
        "dataset": "Open-WikiTable test split",
        "tables": len(tables),
        "questions": len(questions),
        "embedding_model": EMBED_MODEL if args.embed else None,
        "versions": {package: version(package) for package in packages},
        "runs": [run(tables, questions, s, s // 5, args.embed) for s in args.chunk_sizes],
    }
    text = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
