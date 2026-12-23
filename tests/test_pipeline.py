from __future__ import annotations

import pytest

from depicdocs.models import ProcessedChunk
from depicdocs.pipeline import DepicPipeline


@pytest.mark.asyncio
async def test_pipeline_filters_empty_chunks_in_both_modes(monkeypatch):
    pipeline = DepicPipeline()
    monkeypatch.setattr(
        pipeline.table_formatter,
        "format_chunk",
        lambda *args, **kwargs: [ProcessedChunk("table", " ", " ")],
    )
    text = "| Item |\n|---|\n| Alpha |"
    assert pipeline.process(text) == []
    assert await pipeline.aprocess(text) == []


def test_pipeline_synchronous_processing():
    doc = """# System Architecture

This is an introductory overview.

| Service | Port | Protocol |
| --- | --- | --- |
| Web | 80 | HTTP |
| DB | 5432 | TCP |

```mermaid
graph TD
A --> B
```

![Overview](https://example.com/system.png)

Final remarks paragraph.
"""
    pipeline = DepicPipeline()
    chunks = pipeline.process(doc)

    assert len(chunks) == 6

    assert chunks[0].chunk_type == "text"
    assert chunks[0].content == "# System Architecture"

    assert chunks[1].chunk_type == "text"
    assert chunks[1].content == "This is an introductory overview."

    assert chunks[2].chunk_type == "table"
    assert "Service: Web | Port: 80 | Protocol: HTTP" in chunks[2].content
    assert "| Service | Port | Protocol |" in chunks[2].raw_content
    assert chunks[2].metadata["heading_path"] == "System Architecture"

    assert chunks[3].chunk_type == "diagram"
    assert "[Diagram (mermaid)]:" in chunks[3].content

    assert chunks[4].chunk_type == "image"
    assert "[Image: Overview]" in chunks[4].content

    assert chunks[5].chunk_type == "text"
    assert chunks[5].content == "Final remarks paragraph."


@pytest.mark.asyncio
async def test_pipeline_asynchronous_with_vlm_mock():
    doc = """# Multimodal Page

![Architecture](https://example.com/arch.png)

```mermaid
graph LR
Client --> Server
```
"""

    async def mock_vlm(input_data: str) -> str:
        if "arch.png" in input_data:
            return "A client-server cloud infrastructure diagram."
        return "A flowchart displaying client to server communication."

    pipeline = DepicPipeline(vlm_handler=mock_vlm)
    chunks = await pipeline.aprocess(doc)

    assert len(chunks) == 3

    assert chunks[1].chunk_type == "image"
    assert "A client-server cloud infrastructure diagram." in chunks[1].content

    assert chunks[2].chunk_type == "diagram"
    assert "A flowchart displaying client to server communication." in chunks[2].content


def test_pipeline_empty_input():
    pipeline = DepicPipeline()
    assert pipeline.process("") == []
    assert pipeline.process("   \n\n  ") == []


@pytest.mark.asyncio
async def test_oversized_fence_is_one_text_chunk_in_both_modes():
    text = "```python\n" + "a" * 750 + "\n\n" + "b" * 750 + "\n```"
    pipeline = DepicPipeline(chunk_size=1000)
    for chunks in (pipeline.process(text), await pipeline.aprocess(text)):
        assert len(chunks) == 1
        assert chunks[0].chunk_type == "text"
        assert chunks[0].content == chunks[0].raw_content == text
        assert chunks[0].metadata["oversized"] is True


async def async_caption(_source):
    return "Generated caption"


class AsyncCaption:
    async def __call__(self, source):
        return await async_caption(source)


@pytest.mark.parametrize("handler", [async_caption, AsyncCaption()])
def test_sync_pipeline_warns_once_and_preserves_visual_fallbacks(handler):
    document = "![Example](scan.png)\n\n```mermaid\ngraph TD\n```"
    expected = DepicPipeline().process(document)
    with pytest.warns(RuntimeWarning, match=r"vlm_handler is async; use aprocess\(\)") as caught:
        actual = DepicPipeline(vlm_handler=handler).process(document)
    assert len(caught) == 1
    assert actual == expected
