# Changelog

## [Unreleased]

## [0.2.0.dev6] - 2026-12-29

### Added

- Repair profiles: `off`, `conservative` (default), and `aggressive`. Select one with
  `repair_profile=` or the CLI option `--repair-profile`.
- `TableData.repairs`, and `table_repairs` and `table_repair_count` in chunk metadata, record
  the rows, columns, headers and values that normalization changed.
- A table retrieval benchmark on Open-WikiTable, with results in the README.

### Changed

- **Default table output changes.** The `conservative` profile no longer realigns sparse grids,
  guesses that a plain row is a header, or drops short label rows. Badly shifted PDF tables keep
  their generic `ColN` labels. Use `repair_profile="aggressive"` for the previous output.

### Fixed

- Keep the original headers and every parsed cell value in its own column (C6).
- Keep `Total`, `Notes` and similar rows that have no other values (C7).
- Carry a spanning parent header over the generic headers to its right when merging a bold
  sub-header row (C8).
- Keep underscores inside header names such as `user_id`.

## [0.2.0.dev4] and [0.2.0.dev5]

Do not use. Both tags point at `25591f9`, which installs as `0.2.0.dev3` and failed the release
guard. `0.2.0.dev6` replaces them.

## [0.2.0.dev3] - 2026-12-29

Tagged at `0d274c6`. It does not include the repair profiles.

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
