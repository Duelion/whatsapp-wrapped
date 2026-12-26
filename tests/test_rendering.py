"""Rendering contracts shared by the CLI and notebook."""

import asyncio

import pytest

from whatsapp_wrapped import ChartCollection, analyze_chat, charts, prepare_report, render_report
from whatsapp_wrapped import static as snapshot
from whatsapp_wrapped.parser import get_chat_metadata, parse_chat


def test_view_reuse_escapes_titles_and_builds_only_visible_charts(monkeypatch):
    messages = parse_chat("24/01/2026, 10:01 - Pat: sticker omitted")
    stats = analyze_chat(messages)
    metadata = get_chat_metadata(messages)

    def unexpected(*args):
        pytest.fail("Rendered an unused chart")

    monkeypatch.setattr(charts, "create_monthly_chart", unexpected)
    monkeypatch.setattr(charts, "create_hourly_heatmap", unexpected)
    monkeypatch.setattr(charts, "create_message_types_chart", unexpected)
    data = prepare_report(stats, metadata, quiet=True)
    assert data.analytics is stats
    desktop = render_report(data, report_title="A & <B>", quiet=True)
    fixed = render_report(data, report_title="Second", fixed_layout=True, quiet=True)
    assert "A &amp; &lt;B&gt;" in desktop
    assert "Second" in fixed
    for html in (desktop, fixed):
        assert '<script src="https://cdn.plot.ly/' not in html
        assert html.count("plotly.js v") == 1
        assert ".svg-container > svg.main-svg" in html
        assert html.count('class="plotly-graph-div"') == 7


def test_chart_collection_includes_script_on_first_requested_figure():
    collection = ChartCollection(analyze_chat(parse_chat("24/01/2026, 10:01 - Pat: hello")))
    keys = ("emojis", "monthly", "top_users")
    parts = collection.to_html_dict(keys=keys)
    assert parts["emojis"] == ""
    assert "plotly.js v" in parts["monthly"]
    assert "plotly.js v" not in parts["top_users"]
    assert collection.monthly is collection.monthly


@pytest.mark.parametrize("notebook", [False, True])
def test_static_export_uses_an_independent_loop(tmp_path, notebook, monkeypatch):
    source = tmp_path / "original.html"
    source.write_text("original", encoding="utf8")

    async def snapshot_report(path):
        assert path == source
        assert asyncio.get_running_loop() is not parent
        return "static"

    monkeypatch.setattr(snapshot, "_snapshot", snapshot_report)
    parent = None

    async def in_notebook():
        nonlocal parent
        parent = asyncio.get_running_loop()
        result = snapshot.generate_static_html(source)
        assert asyncio.get_running_loop() is parent
        return result

    target = asyncio.run(in_notebook()) if notebook else snapshot.generate_static_html(source)
    assert target.read_text(encoding="utf8") == "static"
    with pytest.raises(ValueError, match="different"):
        snapshot.generate_static_html(source, source)
    assert source.read_text(encoding="utf8") == "original"


def test_stickers_share_attachment_summary_and_profile_counts():
    rows = parse_chat(
        "24/01/2026, 10:01 - Pat: sticker omitted\n"
        "24/01/2026, 10:02 - Pat: sticker omitted\n"
        "24/01/2026, 10:03 - Lee: nice sticker\n"
        "24/01/2026, 10:04 - Lee: photo omitted"
    )
    data = prepare_report(analyze_chat(rows), get_chat_metadata(rows), quiet=True)
    html = render_report(data, fixed_layout=True, quiet=True)
    assert "Total Stickers" not in html
    assert html.count('class="media-counts"') == 3
    assert html.count("Stickers <b>2</b>") == 2
    assert html.count("Stickers <b>0</b>") == 1
    assert html.count("Photos <b>1</b>") == 2
    assert "Videos <b>" not in html
    assert data.analytics.total_attachments == 3


def test_calendar_and_trend_keep_only_in_range_quiet_days():
    rows = parse_chat(
        "24/01/2026, 10:01 - Kim: Hey\n"
        "26/01/2026, 10:01 - Pat: Hello\n"
        "26/01/2026, 10:03 - Kim: Nice"
    )
    stats = analyze_chat(rows)
    figures = ChartCollection(stats)
    assert list(figures.timeline.data[0].y) == [1, 0, 2]
    assert list(figures.timeline.data[1].y) == [1, 0.5, 1]
    assert list(figures.calendar_heatmap.data[0].z) == [1, 0, 2]
    assert len(figures.top_users.layout.annotations) == 4
    data = prepare_report(stats, get_chat_metadata(rows), quiet=True)
    html = render_report(data, quiet=True)
    assert "2 of 3 days" in html
    assert "2m</div>" in html
    assert "Short &amp; Sweet" in html
    assert "Fastest average response time" not in html
    assert "Centered 3-day average" in html
