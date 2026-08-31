from __future__ import annotations

from depicdoc.integrations import (
    chunk_to_langchain_document,
    chunk_to_llama_node,
    to_langchain_documents,
    to_llama_index_nodes,
)
from depicdoc.models import (
    ChunkType,
    DocumentSegment,
    ProcessedChunk,
    TableData,
)
from depicdoc.pipeline import (
    DepicPipeline,
)
from depicdoc.segmenter import (
    DocumentSegmenter,
    segment_document,
)
from depicdoc.tables import (
    HTMLTableParser,
    MarkdownTableParser,
    TableFormatter,
    TableLinearizer,
    format_table_chunks,
    linearize_table,
    parse_html_table,
    parse_markdown_table,
)
from depicdoc.transforms import (
    linearize_document,
)

__version__ = "0.1.0"

__all__ = [
    "ChunkType",
    "DepicPipeline",
    "DocumentSegment",
    "DocumentSegmenter",
    "HTMLTableParser",
    "MarkdownTableParser",
    "ProcessedChunk",
    "TableData",
    "TableFormatter",
    "TableLinearizer",
    "chunk_to_langchain_document",
    "chunk_to_llama_node",
    "format_table_chunks",
    "linearize_document",
    "linearize_table",
    "parse_html_table",
    "parse_markdown_table",
    "segment_document",
    "to_langchain_documents",
    "to_llama_index_nodes",
]
