"""Regression checks for export selection, offline rendering and notebook recovery."""

import base64
from unittest.mock import Mock, patch
from zipfile import ZipFile

import pytest

from whatsapp_wrapped import ChartCollection, analyze_chat
from whatsapp_wrapped.generator import main
from whatsapp_wrapped.notebook import Session
from whatsapp_wrapped.parser import parse_chat, parse_whatsapp_export


def test_dates_come_from_the_dominant_export_headers():
    rows = parse_chat(
        "01/02/2025, 12:00 - A: version 19.10.20\n"
        "[13/12/2025, 12:01] B: copied\n"
        "01/13/2025, 13:00 - C: yes"
    )
    assert rows["name"].to_list() == ["A", "C"]
    assert rows["timestamp"].dt.day().to_list() == [2, 13]
    assert "B: copied" in rows["message"][0]


def test_bom_and_encryption_questions_survive_import(tmp_path):
    text = (
        "[13/12/2025, 12:00] A: Messages and calls are end-to-end encrypted?\n"
        "[13/12/2025, 12:01] B: Los mensajes y las llamadas están cifrados en mi app\n"
        "[13/12/2025, 12:02] Group: \u200eMessages and calls are end-to-end encrypted."
    )
    path = tmp_path / "example.txt"
    path.write_text(text, encoding="utf-8-sig")
    with ZipFile(path.with_suffix(".zip"), "w") as archive:
        archive.write(path, "_chat.txt")
    for source in [path, path.with_suffix(".zip")]:
        assert parse_whatsapp_export(source)[0]["name"].to_list() == ["A", "B"]


def test_caption_boundaries_and_authored_locations():
    rows = parse_chat(
        "13/12/2025, 12:00 - A: location: home tonight\n"
        "13/12/2025, 12:01 - A: <Media omitted>\nsunset with Ana\n"
        "13/12/2025, 12:02 - A: sunset with Ana\nimage omitted\n"
        "13/12/2025, 12:03 - A: Location: https://maps.google.com/?q=123"
    )
    assert rows["message_type"].to_list() == ["text", "image", "image", "location"]
    assert rows["metric_text"].to_list() == [
        "location: home tonight",
        "sunset with Ana",
        "sunset with Ana",
        "",
    ]
    assert analyze_chat(rows).total_words == 9


def test_static_failure_signals_partial_success(chat_file_path, tmp_path, capsys):
    target = tmp_path / "out" / "review.html"
    static = target.with_name("review_static.html")
    static.parent.mkdir()
    static.write_text("old report")
    argv = ["whatsapp-wrapped", str(chat_file_path), "--static", "--quiet", "-o", str(target)]
    with (
        patch("sys.argv", argv),
        patch("whatsapp_wrapped.generator.generate_static_html", side_effect=RuntimeError()),
        pytest.raises(SystemExit) as error,
    ):
        main()
    assert error.value.code != 0 and target.is_file()
    assert static.read_text() == "old report"
    assert "Static report failed" in capsys.readouterr().err


def test_short_ranking_and_long_calendar():
    stats = analyze_chat(parse_chat("01/01/2018, 10:01 - Pat: Hello\n20/12/2026, 10:01 - Pat: Hey"))
    views = ChartCollection(stats)
    rank = views.top_users.layout
    assert rank.height - rank.margin.t - rank.margin.b >= 45
    calendar = views.calendar_heatmap
    assert len(calendar.layout.xaxis.ticktext) == 12
    assert "2018" in calendar.layout.yaxis.ticktext[0]
    assert "2026" in calendar.layout.yaxis.ticktext[-1]
    assert sum(v or 0 for v in calendar.data[0].z) == 2
    assert "%Y" in views.timeline.layout.xaxis.tickformat


def test_default_private_title_and_clear(tmp_path):
    app = Session(tmp_path, "test", 0, Mock())
    data = b"24/01/2026, 10:00 - Lee: coffee"
    app.start("WhatsApp Chat with Lee.txt", len(data))
    app.append(0, base64.b64encode(data))
    title = app.load()["years"][0]["title"]
    app.analyze(2026, [[0, ""]], title, True)
    app.desktop()
    assert app.title == "Chat 2026"
    assert "Lee" not in app.outputs["desktop"].name
    app.analyze(2026, [[0, ""]], "My choice", True)
    assert app.title == "My choice"
    app.clear()
    assert app.label is app.metadata is app.suggested is app.title is app.stem is None


def test_static_worker_reconnect_and_retry(tmp_path, monkeypatch):
    app = Session(tmp_path, "test", 0, Mock())
    app.stem = "Demo"
    app.outputs["desktop"] = app.folder / "demo.html"
    process = Mock()
    process.poll.return_value = None
    start = Mock(return_value=process)
    monkeypatch.setattr("whatsapp_wrapped.notebook.subprocess.Popen", start)
    assert app.static() == app.static() == "running"
    start.assert_called_once()
    process.poll.return_value = 1
    assert app.static_status() == "failed"
    assert "static" not in app.outputs
    process.poll.return_value = None
    assert app.static() == "running"
    app.target.write_text("static")
    process.poll.return_value = 0
    assert app.static_status() == "ready"
    assert app.static() == "ready"
    assert start.call_count == 2
    app.clear()
