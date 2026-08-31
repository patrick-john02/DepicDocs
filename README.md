# DepicDocs

> **Table Linearizer, Document Segmenter, and Dual-Payload Normalizer for Modern RAG.**
>
> Transforms complex 2D tables, HTML grids, and document obstacles into high-density, embeddable chunks for Retrieval-Augmented Generation (RAG) pipelines.

[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![Tests](https://img.shields.io/badge/tests-37%20passed-success.svg)]()
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

---

## 📦 Installation

Install DepicDocs using `pip` or `uv`:

```bash
# Core package
pip install depicdocs

# Or with uv
uv add depicdocs

# With LangChain & LlamaIndex integrations
pip install "depicdocs[integrations]"
```

For local development or direct git install:
```bash
uv add "depicdocs @ git+https://github.com/patrick-john02/DepicDocs.git"
```

---

## 💡 Why DepicDocs?

Standard text chunkers treat all documents as continuous linear strings. When applied to real-world documents with tables, this causes major RAG failures:

* ❌ **Tables are cut in half:** Splitting across arbitrary character counts severs rows from their headers.
* ❌ **Embedding models fail on 2D grids:** Embeddings cannot correlate cell values to headers 10 lines above.
* ❌ **Expensive & Slow LLM Table Summarization:** Relying on LLMs to summarize every table adds latency, cost, and hallucinations.

**DepicDocs solves this 100% deterministically with 0 LLM calls, 0ms inference delay, and zero token costs.**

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

## ⚡ Quickstart

### 1. In-Place Table Linearization (1-Line)
Convert all 2D tables inside a Markdown document into embeddable key-value strings in-place:

```python
from depicdoc import linearize_document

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
from depicdoc import DepicPipeline

pipeline = DepicPipeline(
    chunk_size=1000,
    chunk_overlap=200,
    include_header_summary=True,
)

chunks = pipeline.process(markdown_text)

for chunk in chunks:
    print(chunk.chunk_type)   # "table", "text", "diagram", "image"
    print(chunk.content)      # Search payload (for Vector DB)
    print(chunk.raw_content)  # Generation payload (for LLM display)
    print(chunk.metadata)     # {"heading_path": "...", "table_columns": [...], ...}
```

---

### 3. Direct LangChain & LlamaIndex Integration

#### 🦜️🔗 LangChain
```python
from depicdoc import DepicPipeline

pipeline = DepicPipeline()
documents = pipeline.process_to_langchain(markdown_text)

# Pass directly to vector store
await vector_store.aadd_documents(documents)
```

#### 🦙 LlamaIndex
```python
from depicdoc import DepicPipeline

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
python main.py linearize input.md -o output.md

# 2. Process document into structured RAG JSON chunks:
python main.py process input.md -o chunks.json

# 3. Inspect detected segments and heading breadcrumbs:
python main.py segment input.md
```

---

## 🛠️ Features

* **Universal Table Parser:** Seamlessly parses both GitHub Flavored Markdown grids and raw HTML `<table>` elements.
* **Smart Multi-Header Healing:** Automatically merges multi-tier / hierarchical headers
* **Ghost Column Pruning:** Removes empty filler columns (`Column_3`, `Column_4`) produced by PDF extractors.
* **Sparse Shifted Grid Alignment:** Aligns shifted and fragmented rows into clean tabular structures.
* **AST Token Boundary Protection:** Guarantees tables and flowcharts are never sliced across arbitrary character counts.
* **Heading Hierarchy Breadcrumbs:** Tracks document tree (`# Section > ## Subsection`) and attaches context to every chunk.

---

## 🗺️ Roadmap & Upcoming Features

* [ ] **Multimodal Vision-Language Model (VLM) Bridge:**
  * Asynchronous auto-routing for images (`![alt](url)`) and complex visual diagrams (`mermaid`, `plantuml`, architectural charts) to Vision LLMs (`Qwen2-VL`, `GPT-4o-mini`, `Gemini Flash`).
  * Automatic local caption caching to minimize redundant API costs.
* [ ] **LaTeX & Mathematical Formula Normalizer:**
  * Natural language linearization for complex math formulas (`$$...$$` and MathML) to improve semantic vector matching on STEM papers.
* [ ] **Graph-Ready Hierarchical Linking:**
  * Auto-generation of parent-child section IDs and sibling chunk pointers for GraphRAG and hierarchical tree-traversal retrievers.
* [ ] **Streaming Ingestion API:**
  * Incremental table linearization and chunking for live Markdown streams from LLM agents and web crawlers in real-time.
* [ ] **Multi-Currency & International Table Formats:**
  * Enhanced heuristics for European number formatting (`1.200,50 €` vs `$1,200.50`) and right-to-left (RTL) tables.

---

## 🧪 Testing

Run the full unit and real PDF integration test suite:

```bash
uv run pytest
```

---

## 📄 License

MIT License. Copyright (c) 2026 John Patrick A. Dulin.
