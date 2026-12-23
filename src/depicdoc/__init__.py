"""Compatibility alias for the legacy import name."""

import sys
import warnings
from importlib import import_module

warnings.warn(
    "'depicdoc' is deprecated; import 'depicdocs' instead. The alias will be removed in 0.3.",
    DeprecationWarning,
    stacklevel=2,
)

from depicdocs import *  # noqa: E402,F403
from depicdocs import __all__ as __all__  # noqa: E402
from depicdocs import __version__ as __version__  # noqa: E402

for _name in (
    "models",
    "pipeline",
    "transforms",
    "cli",
    "segmenter",
    "segmenter.segmenter",
    "tables",
    "tables.formatter",
    "tables.html_parser",
    "tables.linearizer",
    "tables.markdown_parser",
    "integrations",
    "integrations.langchain",
    "integrations.llama_index",
):
    _module = import_module(f"depicdocs.{_name}")
    sys.modules[f"{__name__}.{_name}"] = _module
    if "." not in _name:
        globals()[_name] = _module
