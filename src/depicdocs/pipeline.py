from __future__ import annotations

import inspect
import warnings
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING

from depicdocs.models import DocumentSegment, ProcessedChunk
from depicdocs.segmenter.segmenter import DocumentSegmenter
from depicdocs.tables.formatter import TableFormatter
from depicdocs.tables.normalize.profiles import RepairProfile

if TYPE_CHECKING:
    from langchain_core.documents import Document
    from llama_index.core.schema import TextNode


class DepicPipeline:
    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        max_table_rows_per_chunk: int | None = None,
        include_header_summary: bool = True,
        diagram_languages: set[str] | None = None,
        vlm_handler: Callable[[str], str | Awaitable[str]] | None = None,
        *,
        repair_profile: RepairProfile = "conservative",
    ) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.max_table_rows_per_chunk = max_table_rows_per_chunk
        self.include_header_summary = include_header_summary
        self.vlm_handler = vlm_handler

        self.segmenter = DocumentSegmenter(
            diagram_languages=diagram_languages,
            merge_consecutive_text=False,
            track_headings=True,
        )
        self.table_formatter = TableFormatter(
            include_header_summary=include_header_summary,
            max_rows_per_chunk=max_table_rows_per_chunk,
            repair_profile=repair_profile,
        )

    def _split_text_block(self, text: str) -> list[str]:
        stripped = text.strip()
        if not stripped:
            return []

        if len(stripped) <= self.chunk_size:
            return [stripped]

        chunks: list[str] = []
        paragraphs = stripped.split("\n\n")
        current_chunk: list[str] = []
        current_len = 0

        for p in paragraphs:
            p_len = len(p)
            if current_len + p_len + 2 > self.chunk_size and current_chunk:
                chunks.append("\n\n".join(current_chunk))
                if self.chunk_overlap > 0 and len(current_chunk) > 1:
                    current_chunk = [current_chunk[-1], p]
                    current_len = len(current_chunk[0]) + p_len + 2
                else:
                    current_chunk = [p]
                    current_len = p_len
            else:
                current_chunk.append(p)
                current_len += p_len + 2

        if current_chunk:
            chunks.append("\n\n".join(current_chunk))

        return chunks

    def _text_chunks(self, segment: DocumentSegment) -> list[ProcessedChunk]:
        metadata = {"heading_path": "", **segment.metadata}
        if metadata.get("element") == "code_block":
            if len(segment.raw_text) > self.chunk_size:
                metadata["oversized"] = True
            splits = [segment.raw_text]
        else:
            splits = self._split_text_block(segment.raw_text)

        return [ProcessedChunk("text", split, split, dict(metadata)) for split in splits]

    def process(self, text: str) -> list[ProcessedChunk]:
        if not text or not text.strip():
            return []

        segments = self.segmenter.segment(text)
        results: list[ProcessedChunk] = []
        handler = self.vlm_handler
        handler_is_async = inspect.iscoroutinefunction(handler)
        async_handler_skipped = False

        def get_caption(source: str) -> str | None:
            nonlocal async_handler_skipped
            if handler is None:
                return None
            if handler_is_async:
                async_handler_skipped = True
                return None

            caption = handler(source)
            if isinstance(caption, str):
                return caption
            if inspect.iscoroutine(caption):
                caption.close()
            if inspect.isawaitable(caption):
                async_handler_skipped = True
            return None

        for seg in segments:
            heading_meta = {"heading_path": seg.metadata.get("heading_path", "")}

            if seg.type in ("table", "html_table"):
                table_chunks = self.table_formatter.format_chunk(
                    seg.raw_text,
                    metadata=heading_meta,
                )
                results.extend(table_chunks)

            elif seg.type == "diagram":
                lang = seg.metadata.get("language", "code")
                content = f"[Diagram ({lang})]:\n{seg.raw_text}"
                caption = get_caption(seg.raw_text)
                if caption is not None:
                    content = f"[Diagram ({lang})]: {caption}"

                meta = {**heading_meta, **seg.metadata}
                results.append(
                    ProcessedChunk(
                        chunk_type="diagram",
                        content=content,
                        raw_content=seg.raw_text,
                        metadata=meta,
                    )
                )

            elif seg.type == "image":
                alt = seg.metadata.get("alt", "")
                src = seg.metadata.get("src", "")
                content = f"[Image: {alt or 'Visual Asset'}] (Source: {src})"
                caption = get_caption(src or seg.raw_text)
                if caption is not None:
                    content = f"[Image: {alt}]: {caption}"

                meta = {**heading_meta, **seg.metadata}
                results.append(
                    ProcessedChunk(
                        chunk_type="image",
                        content=content,
                        raw_content=seg.raw_text,
                        metadata=meta,
                    )
                )

            else:
                results.extend(self._text_chunks(seg))

        if async_handler_skipped:
            warnings.warn(
                "vlm_handler is async; use aprocess() to generate visual captions.",
                RuntimeWarning,
                stacklevel=2,
            )
        return [chunk for chunk in results if chunk.content.strip()]

    async def aprocess(self, text: str) -> list[ProcessedChunk]:
        if not text or not text.strip():
            return []

        segments = self.segmenter.segment(text)
        results: list[ProcessedChunk] = []

        for seg in segments:
            heading_meta = {"heading_path": seg.metadata.get("heading_path", "")}

            if seg.type in ("table", "html_table"):
                table_chunks = self.table_formatter.format_chunk(
                    seg.raw_text,
                    metadata=heading_meta,
                )
                results.extend(table_chunks)

            elif seg.type == "diagram":
                lang = seg.metadata.get("language", "code")
                content = f"[Diagram ({lang})]:\n{seg.raw_text}"
                if self.vlm_handler:
                    res = self.vlm_handler(seg.raw_text)
                    caption = await res if inspect.isawaitable(res) else res
                    if isinstance(caption, str):
                        content = f"[Diagram ({lang})]: {caption}"

                meta = {**heading_meta, **seg.metadata}
                results.append(
                    ProcessedChunk(
                        chunk_type="diagram",
                        content=content,
                        raw_content=seg.raw_text,
                        metadata=meta,
                    )
                )

            elif seg.type == "image":
                alt = seg.metadata.get("alt", "")
                src = seg.metadata.get("src", "")
                content = f"[Image: {alt or 'Visual Asset'}] (Source: {src})"
                if self.vlm_handler:
                    res = self.vlm_handler(src or seg.raw_text)
                    caption = await res if inspect.isawaitable(res) else res
                    if isinstance(caption, str):
                        content = f"[Image: {alt}]: {caption}"

                meta = {**heading_meta, **seg.metadata}
                results.append(
                    ProcessedChunk(
                        chunk_type="image",
                        content=content,
                        raw_content=seg.raw_text,
                        metadata=meta,
                    )
                )

            else:
                results.extend(self._text_chunks(seg))

        return [chunk for chunk in results if chunk.content.strip()]

    def process_to_langchain(self, text: str) -> list[Document]:
        from depicdocs.integrations.langchain import to_langchain_documents

        chunks = self.process(text)
        return to_langchain_documents(chunks)

    def process_to_llama_index(self, text: str) -> list[TextNode]:
        from depicdocs.integrations.llama_index import to_llama_index_nodes

        chunks = self.process(text)
        return to_llama_index_nodes(chunks)

    async def aprocess_to_langchain(self, text: str) -> list[Document]:
        from depicdocs.integrations.langchain import to_langchain_documents

        chunks = await self.aprocess(text)
        return to_langchain_documents(chunks)

    async def aprocess_to_llama_index(self, text: str) -> list[TextNode]:
        from depicdocs.integrations.llama_index import to_llama_index_nodes

        chunks = await self.aprocess(text)
        return to_llama_index_nodes(chunks)
