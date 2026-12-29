# Changelog

## [Unreleased]

## [0.2.0.dev3] - 2026-12-29

### Added

- Provisional table IR, HTML and Markdown frontends, and a named serializer registry.
- Alternate search and display serializers for `TableFormatter`.

### Changed

- Share the legacy table normalizer between the Markdown and HTML facades (C13).
- `parse_html_table(...).raw_str` contains the exact stripped input HTML.

### Fixed

- Expand HTML spans and retain multi-row headers from `thead`. Emit nested tables as
  separate chunks with nesting depth and a parent reference (C4).
- Preserve rows from every HTML body group and the footer in document order (C18).
- Fall back to the source payload if the expanded table exceeds the grid size limit.

## [0.2.0.dev2] - 2026-12-23

Tagged at `aaa3a40` (hotfix merge), not at a later `main` tip.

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

## [0.2.0.dev1]

The tag `v0.2.0.dev1` points at `5caaf02` and predates the C16 and C17 fixes.
