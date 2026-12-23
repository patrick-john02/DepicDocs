from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from llama_index.core.schema import TextNode

    from depicdocs.models import ProcessedChunk


def chunk_to_llama_node(chunk: ProcessedChunk) -> TextNode:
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
    )


def to_llama_index_nodes(chunks: list[ProcessedChunk]) -> list[TextNode]:
    return [chunk_to_llama_node(chunk) for chunk in chunks]
