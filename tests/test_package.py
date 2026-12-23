import subprocess
import sys


def test_legacy_import_warns_and_preserves_identity():
    subprocess.run(
        [
            sys.executable,
            "-W",
            "error",
            "-c",
            """
import sys
import warnings
import depicdocs
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always", DeprecationWarning)
    from depicdoc.tables import parse_markdown_table
    import depicdoc
assert len(caught) == 1 and caught[0].category is DeprecationWarning
assert "depicdocs.cli" not in sys.modules
assert parse_markdown_table is depicdocs.parse_markdown_table
assert depicdoc.__version__ == depicdocs.__version__
for name in depicdocs.__all__:
    assert getattr(depicdoc, name) is getattr(depicdocs, name), name
import depicdoc.cli
import depicdocs.cli
assert depicdoc.cli is depicdocs.cli
""",
        ],
        check=True,
    )
