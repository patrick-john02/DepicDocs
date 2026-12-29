from __future__ import annotations

import argparse
import json
import sys
from io import TextIOWrapper
from pathlib import Path
from typing import cast

from depicdocs.pipeline import DepicPipeline
from depicdocs.segmenter.segmenter import segment_document
from depicdocs.tables.normalize.profiles import REPAIR_PROFILES
from depicdocs.transforms import linearize_document

if sys.platform == "win32":
    try:
        cast(TextIOWrapper, sys.stdout).reconfigure(encoding="utf-8", errors="replace")
        cast(TextIOWrapper, sys.stderr).reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def cmd_linearize(args: argparse.Namespace) -> None:
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Error: File not found: {args.input}", file=sys.stderr)
        sys.exit(1)

    text = input_path.read_text(encoding="utf-8")
    result = linearize_document(
        text,
        include_header_summary=not args.no_header_summary,
        repair_profile=args.repair_profile,
    )

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(result, encoding="utf-8")
        print(f"Successfully linearized tables -> {args.output}")
    else:
        print(result)


def cmd_process(args: argparse.Namespace) -> None:
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Error: File not found: {args.input}", file=sys.stderr)
        sys.exit(1)

    text = input_path.read_text(encoding="utf-8")
    pipeline = DepicPipeline(
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
        max_table_rows_per_chunk=args.max_table_rows,
        include_header_summary=not args.no_header_summary,
        repair_profile=args.repair_profile,
    )
    chunks = pipeline.process(text)
    data = [chunk.to_dict() for chunk in chunks]

    formatted_json = json.dumps(data, indent=2, ensure_ascii=False)

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(formatted_json, encoding="utf-8")
        print(f"Successfully processed {len(chunks)} chunks -> {args.output}")
    else:
        print(formatted_json)


def cmd_segment(args: argparse.Namespace) -> None:
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Error: File not found: {args.input}", file=sys.stderr)
        sys.exit(1)

    text = input_path.read_text(encoding="utf-8")
    segments = segment_document(text, merge_consecutive_text=False)

    print(f"\n--- Segments found in {args.input} ({len(segments)} total) ---")
    for idx, seg in enumerate(segments, 1):
        heading = seg.metadata.get("heading_path", "")
        heading_display = f" | Heading: {heading}" if heading else ""
        line_info = f"Lines: {seg.start_line:03d}-{seg.end_line:03d}"
        print(f"[{idx:02d}] Type: {seg.type:<12} {line_info}{heading_display}")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="depicdocs",
        description="DepicDocs: Table Linearizer and Document Segmenter for RAG",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    p_lin = subparsers.add_parser(
        "linearize", help="Linearize all tables in Markdown file in-place"
    )
    p_lin.add_argument("input", help="Path to input Markdown/HTML file")
    p_lin.add_argument("-o", "--output", help="Path to output file (default: stdout)")
    p_lin.add_argument(
        "--no-header-summary",
        action="store_true",
        help="Exclude [Columns: ...] header summary",
    )

    p_proc = subparsers.add_parser(
        "process", help="Process document into structured RAG chunks (JSON)"
    )
    p_proc.add_argument("input", help="Path to input Markdown/HTML file")
    p_proc.add_argument("-o", "--output", help="Path to output JSON file (default: stdout)")
    p_proc.add_argument(
        "--chunk-size",
        type=int,
        default=1000,
        help="Max prose chunk size (default: 1000)",
    )
    p_proc.add_argument(
        "--chunk-overlap",
        type=int,
        default=200,
        help="Prose chunk overlap (default: 200)",
    )
    p_proc.add_argument(
        "--max-table-rows",
        type=int,
        default=None,
        help="Max rows per table chunk (default: unlimited)",
    )
    p_proc.add_argument(
        "--no-header-summary",
        action="store_true",
        help="Exclude [Columns: ...] header summary",
    )

    for table_parser in (p_lin, p_proc):
        table_parser.add_argument(
            "--repair-profile",
            choices=REPAIR_PROFILES,
            default="conservative",
            help="Table repairs to apply (default: conservative)",
        )

    p_seg = subparsers.add_parser("segment", help="Inspect and list detected document segments")
    p_seg.add_argument("input", help="Path to input Markdown/HTML file")

    args = parser.parse_args()

    if args.command == "linearize":
        cmd_linearize(args)
    elif args.command == "process":
        cmd_process(args)
    elif args.command == "segment":
        cmd_segment(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
