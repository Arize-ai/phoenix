import re
import sys
from argparse import Namespace

import pytest

from phoenix.server import main as main_module
from phoenix.server.cli.commands import serve as serve_module

# Rows of the top-level command list, e.g. "    serve     Start the Phoenix server."
_SERVE_ROW = re.compile(r"^\s+serve\s+Start the Phoenix server\.$", re.MULTILINE)
_DB_ROW = re.compile(r"^\s+db\s+Manage the Phoenix database\.$", re.MULTILINE)

_HIDDEN_SERVE_FLAGS = (
    "--with-trace-fixtures",
    "--with-projects",
    "--force-fixture-ingestion",
    "--scaffold-datasets",
)


@pytest.fixture(autouse=True)
def _skip_global_setup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main_module, "initialize_settings", lambda: None)
    monkeypatch.setattr(main_module, "setup_logging", lambda: None)


def test_no_args_prints_help_and_exits_cleanly(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["phoenix"])
    main_module.main()
    out = capsys.readouterr().out
    assert out.startswith("usage: phoenix")
    assert _SERVE_ROW.search(out)
    assert _DB_ROW.search(out)


def test_help_hides_internal_commands(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["phoenix", "--help"])
    with pytest.raises(SystemExit) as exc_info:
        main_module.main()
    assert exc_info.value.code == 0
    out = capsys.readouterr().out
    assert _SERVE_ROW.search(out)
    assert _DB_ROW.search(out)
    assert "datagen" not in out
    assert "trace-fixture" not in out
    assert "SUPPRESS" not in out


def test_db_help_lists_migrate(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["phoenix", "db", "--help"])
    with pytest.raises(SystemExit) as exc_info:
        main_module.main()
    assert exc_info.value.code == 0
    assert "migrate" in capsys.readouterr().out


def test_db_without_subcommand_prints_help_and_exits_cleanly(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["phoenix", "db"])
    main_module.main()
    out = capsys.readouterr().out
    assert out.startswith("usage: phoenix db")
    assert "migrate" in out


def test_serve_help_hides_internal_flags(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["phoenix", "serve", "--help"])
    with pytest.raises(SystemExit) as exc_info:
        main_module.main()
    assert exc_info.value.code == 0
    out = capsys.readouterr().out
    assert out.startswith("usage: phoenix serve")
    for flag in _HIDDEN_SERVE_FLAGS:
        assert flag not in out


def test_serve_hidden_flags_still_parse(monkeypatch: pytest.MonkeyPatch) -> None:
    parsed: list[Namespace] = []
    monkeypatch.setattr(serve_module, "run", parsed.append)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "phoenix",
            "serve",
            "--with-trace-fixtures",
            "fixture1, fixture2",
            "--with-projects",
            "project1",
            "--force-fixture-ingestion",
            "--scaffold-datasets",
        ],
    )
    main_module.main()
    (args,) = parsed
    assert args.command == "serve"
    assert args.with_trace_fixtures == "fixture1, fixture2"
    assert args.with_projects == "project1"
    assert args.force_fixture_ingestion is True
    assert args.scaffold_datasets is True
