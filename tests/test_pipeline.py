from __future__ import annotations

import pytest

from depicdocs.pipeline import DepicPipeline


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
