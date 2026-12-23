from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

from depicdocs.frontends.html import table_from_html
from depicdocs.frontends.markdown import table_from_markdown
from depicdocs.integrations import (
    chunk_to_langchain_document,
    chunk_to_llama_node,
    to_langchain_documents,
    to_llama_index_nodes,
)
from depicdocs.models import (
    ChunkType,
    DocumentSegment,
    ProcessedChunk,
    TableData,
)
from depicdocs.pipeline import (
    DepicPipeline,
)
from depicdocs.segmenter import (
    DocumentSegmenter,
    segment_document,
)
from depicdocs.tables import (
    HTMLTableParser,
    MarkdownTableParser,
    TableFormatter,
    TableLinearizer,
    format_table_chunks,
    linearize_table,
    parse_html_table,
    parse_markdown_table,
)
from depicdocs.tables.serialize import get_serializer, register_serializer
from depicdocs.transforms import (
    linearize_document,
)

try:
    __version__ = version("depicdocs")
except PackageNotFoundError:
    __version__ = "0.0.0+unknown"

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
    "get_serializer",
    "register_serializer",
    "table_from_html",
    "table_from_markdown",
    "segment_document",
    "to_langchain_documents",
    "to_llama_index_nodes",
]
