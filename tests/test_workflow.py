"""Regression tests for Colab and CLI entry points."""

import json
from pathlib import Path

import pytest

from whatsapp_wrapped import generator
from whatsapp_wrapped.colab import Chat, default_title, summary


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("WhatsApp Chat - Hiking.zip", "Hiking 2026"),
        ("1-WhatsApp-Chat-Road-Trip.zip", "Road Trip 2026"),
        ("_chat.txt", "Group chat 2026"),
        ("WhatsApp Chat with Casey.txt", "Casey 2026"),
    ],
)
def test_default_title(filename, expected):
    assert default_title(filename, 2026) == expected


def test_selection_summary():
    assert summary(1, 1) == "1 message · 1 member"
    assert summary(1234, 2) == "1,234 messages · 2 members"


def test_year_selection_and_reuse(tmp_path, monkeypatch):
    path = tmp_path / "example.txt"
    path.write_text(
        "20/12/2024, 14:00 - Alex: Previous year\n"
        "20/01/2025, 14:00 - Sam: Coffee\n"
        "21/01/2025, 14:00 - Morgan: Tea\n"
        "22/01/2025, 14:00 - Sam: Coffee again\n",
        encoding="utf8",
    )
    chat = Chat.load(path)
    assert list(chat.counts) == [2025, 2024]
    assert chat.members(2025) == ["Morgan", "Sam"]
    assert chat.members(2025, by_count=True) == ["Sam", "Morgan"]
    path.unlink()  # Rendering must not re-read the export.
    target = tmp_path / "example.html"
    info = generator.write_notebook_report(chat.messages, path.name, 2025, ["Sam"], "Demo", target)
    assert info.total_messages == 2
    assert info.member_names == ["Sam"]
    assert "<title>WhatsApp Wrapped — Demo</title>" in target.read_text("utf8")


def test_empty_filter_has_actionable_error(chat_file_path, tmp_path):
    with pytest.raises(ValueError, match="No messages match"):
        generator.generate_full_report(chat_file_path, tmp_path, year_filter=1998)
    assert not list(tmp_path.iterdir())


def test_no_static_support_keeps_desktop(chat_file_path, tmp_path, monkeypatch, capsys):
    def unavailable(*args, **kwargs):
        raise ImportError("No Playwright")

    monkeypatch.setattr(generator, "generate_static_html", unavailable)
    desktop, mobile = generator.generate_full_report(
        chat_file_path, tmp_path, report_name="../Demo", generate_static=True, quiet=True
    )
    assert desktop == tmp_path / "Demo_report.html"
    assert desktop.is_file()
    assert mobile is None
    assert not capsys.readouterr().out


def test_notebook_setup_stops_on_failure(monkeypatch):
    import subprocess
    import sys
    from types import SimpleNamespace

    notebook = Path(__file__).parents[1] / "whatsapp_wrapped.ipynb"
    cells = json.loads(notebook.read_text(encoding="utf8"))["cells"]
    setup, upload, configure = [
        compile("".join(cell["source"]), notebook.name, "exec")
        for cell in cells
        if cell["cell_type"] == "code"
    ]

    def fail(command, *, check, timeout):
        assert check and timeout > 0
        raise subprocess.CalledProcessError(1, command)

    monkeypatch.setitem(sys.modules, "IPython.display", SimpleNamespace(clear_output=lambda: None))
    monkeypatch.setattr(subprocess, "run", fail)
    state = {"ready": True, "chat": object()}
    with pytest.raises(subprocess.CalledProcessError):
        exec(setup, state)
    assert not state["ready"]
    exec(upload, state)
    exec(configure, state)
    assert state["chat"] is None
