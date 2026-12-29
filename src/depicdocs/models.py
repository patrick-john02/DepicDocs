from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:
    from langchain_core.documents import Document
    from llama_index.core.schema import TextNode

    from depicdocs.ir.repair import Repair

ChunkType = Literal["text", "table", "image", "diagram"]


@dataclass
class ProcessedChunk:
    chunk_type: ChunkType
    content: str
    raw_content: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunk_type": self.chunk_type,
            "content": self.content,
            "raw_content": self.raw_content,
            "metadata": self.metadata,
        }

    def to_langchain_document(self) -> Document:
        from depicdocs.integrations.langchain import chunk_to_langchain_document

        return chunk_to_langchain_document(self)

    def to_llama_node(self) -> TextNode:
        from depicdocs.integrations.llama_index import chunk_to_llama_node

        return chunk_to_llama_node(self)


@dataclass
class TableData:
    headers: list[str]
    rows: list[list[str]]
    raw_str: str
    repairs: tuple[Repair, ...] = field(default=(), compare=False)

    @property
    def col_count(self) -> int:
        return len(self.headers)

    @property
    def column_count(self) -> int:
        return len(self.headers)

    @property
    def row_count(self) -> int:
        return len(self.rows)


@dataclass
class DocumentSegment:
    type: str
    raw_text: str
    start_line: int
    end_line: int
    metadata: dict[str, Any] = field(default_factory=dict)
