# Benchmarks

## Table retrieval

`table_retrieval.py` checks whether search finds the table row that answers a question, and
whether the chunk it returns still contains the column headers that explain that row.

```bash
uv run benchmarks/table_retrieval.py            # keyword search (BM25)
uv run benchmarks/table_retrieval.py --embed    # adds embedding search
```

The first run downloads about 58 MB to `benchmarks/.cache`. `--embed` needs a local
[Ollama](https://ollama.com) server with `nomic-embed-text`. Raw results are in `results/`.

### Method

- **Data:** the test split of [Open-WikiTable](https://github.com/sean0042/Open_WikiTable)
  (CC BY 4.0), pinned by commit and checksum. It contains Wikipedia tables and human-written
  questions.
- **Questions:** every question whose SQL is a plain lookup that matches exactly one row. Counts,
  sums, comparisons and questions with several matching rows are left out.
- **Search space:** every test-split table with unique headers and rows of equal length,
  searched together.
- **Same conditions:** each method gets the same Markdown tables and chunk size. The page and
  section title is added to every chunk, so no method gains from keeping titles.
- **Chunk overlap:** 20% of the chunk size for both methods that use the LangChain splitter.
  Chonkie's `TableChunker` has no overlap setting.

### Metrics

| Name | Meaning |
| --- | --- |
| `intact` | Some chunk holds the answering row and its headers. No search involved. |
| `row@k` | The answering row is in the top `k` results. |
| `row_with_headers@k` | One of the top `k` results has the answering row and its headers. |

A header counts as present if its words appear anywhere in the chunk, which slightly favors
methods that lose the header row. Confidence intervals are 95% bootstrap intervals that resample
whole tables, because questions about the same table are related.

### Limits

- The tables are clean. This does not measure repair of damaged tables from PDF extractors.
- It measures retrieval, not the quality of an LLM's final answer.
- It covers English Wikipedia tables and one embedding model.
- `DepicPipeline` is not included. It limits table chunks by row count, not by size, so it cannot
  be held to the same chunk size.

## Speed

`smoke.py` times three fixed workloads. Use it to compare two versions on the same machine.
