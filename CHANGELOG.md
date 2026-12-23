# Changelog

## [Unreleased]

### Fixed

- Skip Markdown tokens without a source line map to avoid duplicating document content (C15).
- Omit empty chunks and mark preserved table fallbacks with `parse_status="failed"` (C12).
- Keep code blocks intact and flag chunks that exceed the character budget (C3).
- Warn once when synchronous processing skips an asynchronous visual caption handler (C11).
- Exclude raw table payload and processing metadata from LlamaIndex embeddings by default (C10).
- Preserve separate HTML tables and surrounding text, including tables with blank lines (C5).
