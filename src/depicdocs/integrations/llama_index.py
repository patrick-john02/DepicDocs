from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from llama_index.core.schema import TextNode

    from depicdocs.models import ProcessedChunk


DEFAULT_EXCLUDED_EMBED_KEYS = (
    "raw_content",
    "chunk_type",
    "col_count",
    "row_count",
    "sub_chunk_index",
    "parse_status",
    "oversized",
    "table_repairs",
    "table_repair_count",
)


def chunk_to_llama_node(
    chunk: ProcessedChunk,
    excluded_embed_keys: Sequence[str] = DEFAULT_EXCLUDED_EMBED_KEYS,
) -> TextNode:
    """Convert a chunk, keeping raw content in metadata and the LLM view by default."""
    try:
        from llama_index.core.schema import TextNode
    except ImportError as err:
        raise ImportError(
            "llama-index-core is required for LlamaIndex integration. "
            "Install it via `pip install depicdocs[llamaindex]`."
        ) from err

    metadata: dict[str, Any] = dict(chunk.metadata)
    metadata["chunk_type"] = chunk.chunk_type
    metadata["raw_content"] = chunk.raw_content

    return TextNode(
        text=chunk.content,
        metadata=metadata,
        excluded_embed_metadata_keys=list(excluded_embed_keys),
    )


def to_llama_index_nodes(
    chunks: list[ProcessedChunk],
    excluded_embed_keys: Sequence[str] = DEFAULT_EXCLUDED_EMBED_KEYS,
) -> list[TextNode]:
    """Convert chunks using the given embedding metadata exclusions for every node."""
    return [chunk_to_llama_node(chunk, excluded_embed_keys) for chunk in chunks]
