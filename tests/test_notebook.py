import base64
from datetime import datetime
from unittest.mock import Mock
from zipfile import ZipFile

import pytest

from whatsapp_wrapped.notebook import Session
from whatsapp_wrapped.parser import parse_chat

EXPORT = (
    b"24/01/2026, 10:00 - Lee: Hello Sam\n"
    b"24/01/2026, 10:01 - Sam: coffee\n"
    b"25/01/2026, 11:00 - Sam: banana\n"
)


def test_upload_merge_cache_cleanup_and_existing_file(tmp_path):
    app = Session(tmp_path, "test", 2, Mock())
    other = tmp_path / "other.txt"
    other.write_bytes(EXPORT)
    assert app.options()["existing"] == ["other.txt"]
    app.start("1-WhatsApp-Chat-Travel-3.zip", len(EXPORT))
    app.append(0, base64.b64encode(EXPORT))
    with pytest.raises(ValueError):
        app.load()
    app.start("1-WhatsApp-Chat-Travel-3.txt", len(EXPORT))
    app.append(0, base64.b64encode(EXPORT))
    data = app.load()
    assert data["years"][0]["title"] == "Travel 2026"
    assert data["years"][0]["members"] == [["Sam", 2], ["Lee", 1]]
    assert app.chat.selection(2026, {"Lee": "A", "Sam": "A"}, True)["name"].unique().to_list() == [
        "Member 01"
    ]
    opts = (2026, [[0, "Sam"], [1, "Lee"]], "Demo", True)
    assert not app.analyze(*opts)["cached"]
    app.desktop()
    assert app.analyze(*opts)["cached"]
    desktop = app.outputs["desktop"]
    assert b"Member 01" in desktop.read_bytes()
    assert "sam" not in app.stats.word_frequencies["word"]
    downloaded = bytearray()
    while chunk := base64.b64decode(app.read("desktop", len(downloaded))["data"]):
        downloaded.extend(chunk)
    assert downloaded == desktop.read_bytes()
    app.outputs["static"] = desktop.with_name("static.html")
    app.outputs["static"].write_text("test")
    assert app.result()["messages"] == 3
    with ZipFile(app.outputs["zip"]) as z:
        assert len(z.namelist()) == 2
    assert not app.analyze(2026, [[0, ""]], "Demo", False)["cached"]
    assert not desktop.exists()
    assert app.stats.total_messages == 2
    app.load(0)
    app.clear()
    assert other.read_bytes() == EXPORT
    assert not list(app.folder.iterdir())
    assert app.chat is None


def test_year_zero_is_malformed_and_century_matches_python():
    rows = parse_chat("24/01/2026, 14:00 - Lee: hi\n24/01/0000, 14:00 - Pat: bad")
    assert rows.height == 1 and rows["message"][0].endswith("Pat: bad")
    rows = parse_chat("24/01/68, 14:00 - Lee: hi\n24/01/69, 14:01 - Sam: hey")
    assert rows["timestamp"].to_list() == [
        datetime(1969, 1, 24, 14, 1),
        datetime(2068, 1, 24, 14, 0),
    ]


def test_mixed_timestamps_preserve_invalid_continuations():
    rows = parse_chat(
        "[24/01/2026, 14:00] Lee: hi\n[bad] Sam: continuation\nmore\n[24/01/2026, 2:05 PM] Pat: hello"
    )
    assert rows.height == 2
    assert rows["message"][0] == "hi\n[bad] Sam: continuation\nmore"
    assert rows["timestamp"][1] == datetime(2026, 1, 24, 14, 5)


def test_setup_progress_reports_actual_stages_and_percentages(monkeypatch):
    from whatsapp_wrapped import browser_setup as setup

    probe = Mock(side_effect=[RuntimeError("not installed"), None])
    install = Mock()
    monkeypatch.setattr(setup, "_installed", probe)
    monkeypatch.setattr(setup.BrowserSetup, "_install", install)
    job = setup.BrowserSetup([["Import ready", 1]])
    job.worker.join(timeout=2)
    report = job.snapshot()
    assert report["status"] == "ready"
    assert [name for name, _ in report["stages"]] == [
        "Import ready",
        "Install Linux libraries",
        "Download WebKit",
        "Verify browser launch",
    ]
    assert setup.installer_event("|====|  40% of 98.3 MiB").endswith("40% of 98.3 MiB")
    assert setup.installer_event("arbitrary output") is None
    assert probe.call_count == 2


def test_ready_browser_skips_installation(monkeypatch):
    from whatsapp_wrapped import browser_setup as setup

    monkeypatch.setattr(setup, "_installed", lambda: None)
    install = Mock()
    monkeypatch.setattr(setup.BrowserSetup, "_install", install)
    job = setup.BrowserSetup([])
    job.worker.join(timeout=2)
    assert job.status == "ready"
    install.assert_not_called()


def test_custom_cloud_exclusions_and_cache(tmp_path):
    app = Session(tmp_path, "test", 0, Mock())
    source = tmp_path / "chat.txt"
    source.write_text("24/01/2026, 10:00 - Jaime: Jaime Jaimecito café coffee", encoding="utf8")
    app.options()
    app.load(0)
    opts = (2026, [[0, ""]], "Demo", False)
    app.analyze(*opts)
    original = app.stats
    app.desktop()
    assert app.analyze(*opts)["cached"]
    assert not app.analyze(*opts, "JAIME, Café\ncoffee, jaime")["cached"]
    assert app.stats.word_frequencies["word"].to_list() == ["jaimecito"]
    assert original.total_words == app.stats.total_words == 4
    app.analyze(*opts, "jaime jaimecito café coffee")
    assert app.stats.word_frequencies.is_empty()
    app.analyze(*opts)
    assert app.stats.word_frequencies.equals(original.word_frequencies)
