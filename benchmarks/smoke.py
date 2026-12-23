"""Time three fixed-size document workloads and print the fastest of five runs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from time import perf_counter

from depicdocs import DepicPipeline


def workloads(corpus: Path) -> dict[str, str]:
    headers = [f"Field {column}" for column in range(20)]
    rows = [[str(row * 20 + column) for column in range(20)] for row in range(1000)]
    markdown = "\n".join(
        "| " + " | ".join(row) + " |" for row in [headers, ["---"] * len(headers), *rows]
    )
    html_header = "<tr>" + "".join(f"<th>{header}</th>" for header in headers) + "</tr>"
    html_body = "".join(
        "<tr>" + "".join(f"<td>{value}</td>" for value in row) + "</tr>" for row in rows
    )
    html = f"<table><thead>{html_header}</thead><tbody>{html_body}</tbody></table>"
    block = "\n\n".join(path.read_text(encoding="utf-8") for path in sorted(corpus.glob("*.md")))
    if not block:
        raise ValueError(f"No Markdown fixtures found in {corpus}")
    unit = block + "\n\n"
    mixed = unit * max(1, 1_000_000 // len(unit.encode("utf-8")))
    return {"markdown_1000x20": markdown, "html_1000x20": html, "mixed": mixed}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=Path("tests/fixtures/corpus"))
    args = parser.parse_args()

    pipeline = DepicPipeline()
    results = {}
    for name, document in workloads(args.corpus).items():
        durations = []
        for _ in range(5):
            start = perf_counter()
            pipeline.process(document)
            durations.append(perf_counter() - start)
        results[name] = {
            "bytes": len(document.encode("utf-8")),
            "best_seconds": round(min(durations), 6),
        }
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
