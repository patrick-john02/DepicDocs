# Changelog

## [Unreleased]

### Fixed

- Skip Markdown tokens without a source line map to avoid duplicating document content (C15).
- Omit empty chunks and mark preserved table fallbacks with `parse_status="failed"` (C12).
