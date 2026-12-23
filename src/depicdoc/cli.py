"""Preserve the legacy CLI module and its module entry point."""

import sys
from importlib import import_module

if __name__ == "__main__":
    from depicdocs.cli import main

    main()
else:
    sys.modules[__name__] = import_module("depicdocs.cli")
