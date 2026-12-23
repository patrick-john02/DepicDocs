# Changelog

## [Unreleased]

## [0.2.0.dev1]

### Changed

- Use `depicdocs` as the primary import and CLI name.
- Offer separate `langchain` and `llamaindex` extras. The `integrations` extra includes both.
- Return no chunks for empty table input. Nonempty table fallbacks include `parse_status="failed"`.

### Fixed

- Preserve content after form feeds and other separators that Markdown does not treat as line breaks (C16).
- Separate HTML cell text at line breaks and block elements (C17).

- Skip Markdown tokens without a source line map to avoid duplicating document content (C15).
- Omit empty chunks and mark preserved table fallbacks with `parse_status="failed"` (C12).
- Keep code blocks intact and flag chunks that exceed the character budget (C3).
- Warn once when synchronous processing skips an asynchronous visual caption handler (C11).
- Exclude raw table payload and processing metadata from LlamaIndex embeddings by default (C10).
- Preserve separate HTML tables and surrounding text, including tables with blank lines (C5).

### Deprecated

- The `depicdoc` import name emits a deprecation warning and is scheduled for removal in 0.3.
