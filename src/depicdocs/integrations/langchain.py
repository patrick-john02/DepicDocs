from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from langchain_core.documents import Document

    from depicdocs.models import ProcessedChunk


def chunk_to_langchain_document(chunk: ProcessedChunk) -> Document:
    try:
        from langchain_core.documents import Document
    except ImportError as err:
        raise ImportError(
            "langchain-core is required for LangChain integration. "
            "Install it via `pip install depicdocs[langchain]` or `pip install depicdocs[integrations]`."
        ) from err

    metadata: dict[str, Any] = dict(chunk.metadata)
    metadata["chunk_type"] = chunk.chunk_type
    metadata["raw_content"] = chunk.raw_content

    return Document(
        page_content=chunk.content,
        metadata=metadata,
    )


def to_langchain_documents(chunks: list[ProcessedChunk]) -> list[Document]:
    return [chunk_to_langchain_document(chunk) for chunk in chunks]
