# DepicDocs

> **Table Linearizer, Document Segmenter, and Dual-Payload Normalizer for Modern RAG.**
>
> Transforms complex 2D tables, HTML grids, and document obstacles into high-density, embeddable chunks for Retrieval-Augmented Generation (RAG) pipelines.

[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![CI](https://github.com/patrick-john02/DepicDocs/actions/workflows/ci.yml/badge.svg)](https://github.com/patrick-john02/DepicDocs/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

---

## 📦 Installation

Install DepicDocs using `pip` or `uv`:

For local development or direct git install:
```bash
uv add "depicdocs @ git+https://github.com/patrick-john02/DepicDocs.git"
```

Use `import depicdocs` in Python. The legacy `import depicdoc` emits a deprecation warning
and is supported through the 0.2 series.

Optional adapters are available through the `langchain` and `llamaindex` installation extras.
The `integrations` extra installs both.

---

## 💡 Why DepicDocs?

Standard text chunkers treat all documents as continuous linear strings. When applied to real-world documents with tables, this causes major RAG failures:

* ❌ **Tables are cut in half:** Splitting across arbitrary character counts severs rows from their headers.
* ❌ **Later chunks lose their meaning:** A row such as `| 2024 | 450 | 140 |` says little once its headers are in another chunk.
* ❌ **Expensive & Slow LLM Table Summarization:** Relying on LLMs to summarize every table adds latency, cost, and hallucinations.

DepicDocs segments documents and linearizes tables deterministically. These operations make no LLM calls.

```
[ Raw Markdown / HTML with 2D Tables ]
                 │
                 ▼
         [ DepicDocs Engine ]
                 │
     ┌───────────┴───────────┐
     ▼                       ▼
[ Search Payload ]     [ LLM Payload ]
Key-Value Rows         Clean Markdown
For Vector Embeddings   For Answering LLM
```

---

## 📊 Benchmark

Can search find the table row that answers a question, **and** does the returned chunk still
include that row's column headers? Tested on 3,644 questions over 2,262 Wikipedia tables from
[Open-WikiTable](https://github.com/sean0042/Open_WikiTable), with 1,000-character chunks.

| Method | Keyword, top 1 | Keyword, top 5 | Embedding, top 1 | Embedding, top 5 | Index size |
| --- | --- | --- | --- | --- | --- |
| LangChain recursive splitter | 68.5% | 77.7% | 70.9% | 79.4% | 1.0x |
| Chonkie `TableChunker` | 74.2% | 96.6% | **83.2%** | **99.4%** | 1.0x |
| DepicDocs + LangChain recursive splitter | **77.6%** | **97.2%** | 68.4% | 98.2% | 1.7x |

* **Compared with plain splitting:** when a table is too long for one chunk, DepicDocs returns the
  row with its headers in the top 5 for 96% of questions, up from 53% (keyword) and 55% (embedding).
* **Compared with a header-repeating chunker:** DepicDocs ranks the right row first more often with
  keyword search, and less often with embedding search. The top 5 results are close.
* **Cost:** repeating the header beside every value makes the index about 1.7 times larger.

These tables are clean, so this does not measure repair of damaged PDF tables. Keyword search uses
BM25 and embedding search uses `nomic-embed-text`. Measured at commit `a7a8637`. See
[the method, limits and raw results](benchmarks/README.md), or run it yourself:

```bash
uv run benchmarks/table_retrieval.py --embed
```

---

## ⚡ Quickstart

### 1. In-Place Table Linearization (1-Line)
Convert all 2D tables inside a Markdown document into embeddable key-value strings in-place:

```python
from depicdocs import linearize_document

# Input: Markdown with 2D tables (from AnyDoc, Firecrawl, or PyMuPDF)
linearized_markdown = linearize_document(raw_markdown)

# Output: Ready for your standard text splitter
```

**Before:**
```markdown
| Year | Region | Revenue |
| --- | --- | --- |
| 2024 | APAC | $450M |
| 2024 | EMEA | $320M |
```

**After DepicDocs:**
```text
[Columns: Year, Region, Revenue]
Year: 2024 | Region: APAC | Revenue: $450M
Year: 2024 | Region: EMEA | Revenue: $320M
```

---

### 2. Full Unified Pipeline (`DepicPipeline`)
Segment the document and generate dual-payload RAG chunks:

```python
from depicdocs import DepicPipeline

pipeline = DepicPipeline(
    chunk_size=1000,
    chunk_overlap=200,
    include_header_summary=True,
)

chunks = pipeline.process(markdown_text)

for chunk in chunks:
    print(chunk.chunk_type)  # "table", "text", "diagram", "image"
    print(chunk.content)  # Search payload (for Vector DB)
    print(chunk.raw_content)  # Generation payload (for LLM display)
    print(chunk.metadata)  # {"heading_path": "...", "table_columns": [...], ...}
```

---

### 3. Direct LangChain & LlamaIndex Integration

#### 🦜️🔗 LangChain
```python
from depicdocs import DepicPipeline

pipeline = DepicPipeline()
documents = pipeline.process_to_langchain(markdown_text)

# Pass directly to vector store
await vector_store.aadd_documents(documents)
```

#### 🦙 LlamaIndex
```python
from depicdocs import DepicPipeline

pipeline = DepicPipeline()
nodes = pipeline.process_to_llama_index(markdown_text)

# Create index directly
index = VectorStoreIndex(nodes=nodes)
```

---

## 🖥️ Command Line Interface (CLI)

DepicDocs includes a built-in CLI to inspect and process documents directly from your terminal:

```bash
# 1. Linearize all tables in a file:
depicdocs linearize input.md -o output.md

# 2. Process document into structured RAG JSON chunks:
depicdocs process input.md -o chunks.json

# 3. Inspect detected segments and heading breadcrumbs:
depicdocs segment input.md
```

---

## 🛠️ Features

* **Table Parsing:** Supports GitHub Flavored Markdown and HTML `<table>` elements, including merged HTML cells.
* **Header Healing:** Merges a bold sub-header row into the headers above it.
* **Ghost Column Pruning:** Removes empty filler columns (`Column_3`, `Column_4`) produced by PDF extractors.
* **Repair Profiles:** Keeps parsed values in their source columns by default and logs structural repairs.
* **Sparse Shifted Grid Alignment (opt-in):** Guesses the layout of shifted PDF tables with `repair_profile="aggressive"`. It can drop or relabel values.
* **Structure Preservation:** Keeps tables, diagrams, and code blocks intact at character chunk boundaries. Tables can optionally be split by row with headers repeated in each chunk.
* **Heading Hierarchy Breadcrumbs:** Tracks document tree (`# Section > ## Subsection`) and attaches context to every chunk.

---

## 🔧 Repair Profiles

PDF extractors often produce tables with empty columns, generic headers, or shifted cells.
`repair_profile` controls how much DepicDocs changes them.

| Profile | What it does |
| --- | --- |
| `off` | Pads short rows, cleans header markup, and names blank headers. |
| `conservative` (default) | Also drops empty rows and empty generic columns, and merges a bold sub-header row. |
| `aggressive` | Also guesses header rows, realigns sparse grids, and drops fragment rows. It can lose or relabel data. |

```python
pipeline = DepicPipeline(repair_profile="conservative")
for chunk in pipeline.process(markdown_text):
    for repair in chunk.metadata.get("table_repairs", []):
        print(repair["kind"], repair["location"], repair["before"], repair["after"])
```

When a table is split by rows, every chunk has `table_repair_count` and the first chunk has
`table_repairs`. `linearize_document` returns only text, so use `DepicPipeline` to inspect repairs.

Markdown parsing follows GFM, which discards cells beyond the header width. The repair log does
not record those cells yet.

---

## 🗺️ Roadmap & Upcoming Features

* [ ] **Table Fidelity:** Extend multi-level header support and benchmark table normalization and retrieval quality.
* [ ] **LaTeX & Mathematical Formula Normalizer:**
  * Natural language linearization for complex math formulas (`$$...$$` and MathML) to improve semantic vector matching on STEM papers.
* [ ] **Graph-Ready Hierarchical Linking:**
  * Auto-generation of parent-child section IDs and sibling chunk pointers for GraphRAG and hierarchical tree-traversal retrievers.
* [ ] **Multi-Currency & International Table Formats:**
  * Enhanced heuristics for European number formatting (`1.200,50 €` vs `$1,200.50`) and right-to-left (RTL) tables.

---

## 🧪 Testing

Run the full unit and real PDF integration test suite:

```bash
uv run --locked --all-extras --group pdf pytest
```

---

## 📄 License

MIT License. Copyright (c) 2026 John Patrick A. Dulin.

## Table IR and serializers (provisional)

Use `table_from_markdown` or `table_from_html` to inspect a source table's cells, header
paths, and expanded grid. The HTML frontend exposes merged cells, row headers,
nested tables, and repairs. Markdown returns the first table. The existing
`parse_markdown_table` facade retains its behavior for inputs containing several tables.

```python
from depicdocs import get_serializer, table_from_html

table = table_from_html("<table><tr><th>Item</th></tr><tr><td>Canvas</td></tr></table>")
if table is not None:
    display = get_serializer("html").serialize(table)
```

Built-in serializers include `kv_row`, `markdown`, `html`, `triplet`, and `column_major`.
Triplets express data cells as `row key, column label = value`. Column-major output groups
those pairs by column. Select alternate search and display serializers with
`TableFormatter(table_format=..., display_format=...)`. Its HTML display output uses the
normalized flat table. Serialize the source IR directly to render spans.

These APIs are provisional until 1.0.
