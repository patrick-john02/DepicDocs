from dataclasses import asdict
from pathlib import Path

import pytest
from syrupy.extensions.json import JSONSnapshotExtension

from depicdocs import DepicPipeline, linearize_document, segment_document

CORPUS = Path(__file__).parent / "fixtures" / "corpus"
FIXTURES = sorted(CORPUS.glob("*.md"))


@pytest.fixture
def snapshot_json(snapshot):
    return snapshot.use_extension(JSONSnapshotExtension)


@pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.stem)
def test_document_characterization(path, snapshot_json):
    text = path.read_text(encoding="utf-8")
    payload = {
        "segments": [
            asdict(segment) for segment in segment_document(text, merge_consecutive_text=False)
        ],
        "linearized": linearize_document(text),
        "chunks": [chunk.to_dict() for chunk in DepicPipeline().process(text)],
        "row_limited_chunks": [
            chunk.to_dict() for chunk in DepicPipeline(max_table_rows_per_chunk=3).process(text)
        ],
    }
    assert payload == snapshot_json
