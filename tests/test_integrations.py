from __future__ import annotations

import sys

import pytest

from depicdocs.integrations.langchain import (
    chunk_to_langchain_document,
    to_langchain_documents,
)
from depicdocs.integrations.llama_index import (
    chunk_to_llama_node,
    to_llama_index_nodes,
)
from depicdocs.models import ProcessedChunk
from depicdocs.pipeline import DepicPipeline


def test_chunk_to_langchain_document():
    Document = pytest.importorskip("langchain_core.documents").Document
    chunk = ProcessedChunk(
        chunk_type="table",
        content="Col: Val",
        raw_content="| Col |\n| Val |",
        metadata={"heading_path": "Section 1"},
    )

    doc = chunk_to_langchain_document(chunk)
    assert isinstance(doc, Document)
    assert doc.page_content == "Col: Val"
    assert doc.metadata["raw_content"] == "| Col |\n| Val |"
    assert doc.metadata["chunk_type"] == "table"
    assert doc.metadata["heading_path"] == "Section 1"

    doc_method = chunk.to_langchain_document()
    assert isinstance(doc_method, Document)
    assert doc_method.page_content == "Col: Val"

    docs = to_langchain_documents([chunk])
    assert len(docs) == 1
    assert docs[0].page_content == "Col: Val"


def test_pipeline_process_to_langchain():
    Document = pytest.importorskip("langchain_core.documents").Document
    markdown = """# Title
Some text.

| A | B |
|---|---|
| 1 | 2 |
"""
    pipeline = DepicPipeline()
    docs = pipeline.process_to_langchain(markdown)

    assert len(docs) == 3
    assert all(isinstance(d, Document) for d in docs)
    assert docs[0].page_content == "# Title"
    assert docs[1].page_content == "Some text."
    assert "A: 1 | B: 2" in docs[2].page_content
    assert docs[2].metadata["raw_content"].startswith("| A | B |")


def test_llama_index_lazy_import_behavior(monkeypatch):
    monkeypatch.setitem(sys.modules, "llama_index.core.schema", None)
    chunk = ProcessedChunk(
        chunk_type="text",
        content="Text content",
        raw_content="Text content",
        metadata={},
    )
    with pytest.raises(ImportError) as exc_info:
        chunk_to_llama_node(chunk)

    assert "llama-index-core is required" in str(exc_info.value)

    with pytest.raises(ImportError) as exc_info_method:
        chunk.to_llama_node()

    assert "llama-index-core is required" in str(exc_info_method.value)

    with pytest.raises(ImportError) as exc_info_list:
        to_llama_index_nodes([chunk])

    assert "llama-index-core is required" in str(exc_info_list.value)


def test_llama_index_adapter():
    schema = pytest.importorskip("llama_index.core.schema")
    chunk = ProcessedChunk("text", "Search text", "Original text")

    node = chunk_to_llama_node(chunk)
    assert isinstance(node, schema.TextNode)
    assert node.text == "Search text"
    assert node.metadata["raw_content"] == "Original text"
    assert to_llama_index_nodes([chunk])[0].text == node.text


def test_llama_index_embedding_keeps_search_payload_and_excludes_raw_table():
    schema = pytest.importorskip("llama_index.core.schema")
    chunk = ProcessedChunk("table", "Item: Alpha", "| Item |\n|---|\n| Alpha |")
    node = chunk_to_llama_node(chunk)
    embedding = node.get_content(metadata_mode=schema.MetadataMode.EMBED)
    assert "Item: Alpha" in embedding
    assert "| Item |" not in embedding
    assert node.metadata["raw_content"] == chunk.raw_content
    assert "| Item |" in node.get_content(metadata_mode=schema.MetadataMode.LLM)


def test_llama_index_batch_accepts_custom_embedding_exclusions():
    schema = pytest.importorskip("llama_index.core.schema")
    chunk = ProcessedChunk("text", "Search text", "Raw", {"source": "Hidden"})
    exclusions = ["raw_content", "source"]
    node = to_llama_index_nodes([chunk], excluded_embed_keys=exclusions)[0]
    assert node.excluded_embed_metadata_keys == exclusions
    assert "Hidden" not in node.get_content(metadata_mode=schema.MetadataMode.EMBED)
