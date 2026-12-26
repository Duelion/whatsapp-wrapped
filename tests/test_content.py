"""Synthetic equivalents of the independent export audit cases."""

import polars as pl

from whatsapp_wrapped import analyze_chat
from whatsapp_wrapped.parser import parse_chat, parse_whatsapp_export
from whatsapp_wrapped.text import get_word_count


def test_album_header_is_auditable_and_repeated_media_survive(tmp_path):
    path = tmp_path / "album.txt"
    path.write_text(
        "[24/12/2026, 10:00:00] Lee: \n"
        "[24/12/2026, 10:00:01] Lee: \u200eimage omitted\n"
        "[24/12/2026, 10:00:01] Lee: \u200eimage omitted\n"
        "[24/12/2026, 10:01:01] Sam: \u200e\n"
        "[24/12/2026, 10:01:02] Sam: hello",
        encoding="utf-8",
    )
    raw, _ = parse_whatsapp_export(path, filter_system=False)
    assert raw["is_empty"].to_list() == [True, False, False, True, False]
    kept, data = parse_whatsapp_export(path, min_messages=2)
    assert (data.total_members, data.total_messages) == (1, 2)
    assert kept["attachment_type"].to_list() == ["image", "image"]


def test_captions_attachments_and_urls_are_independent():
    rows = parse_chat(
        "24/12/2026, 10:00 - Pat: mountain 🗻 https://example.com www.example.cl \u200eimage omitted\n"
        "24/12/2026, 10:01 - Pat: little\nkitten \u200eGIF omitted\n"
        "24/12/2026, 10:02 - Pat: \u200evideo omitted\n"
        "24/12/2026, 10:03 - Pat: notes.pdf • \u200e3 pages \u200edocument omitted\n"
        "24/12/2026, 10:04 - Pat: \u200eLocation: https://example.org/map\n"
        "24/12/2026, 10:05 - Pat: veo \u200eimagen omitida"
    )
    result = analyze_chat(rows)
    assert result.total_attachments == 5
    assert result.total_messages == result.message_type_counts["count"].sum() == 6
    assert result.total_words == 4
    assert result.total_links == result.user_stats[0].link_count == 2
    assert result.user_stats[0].avg_message_length == 1.3
    assert result.user_stats[0].emoji_count == 1
    assert rows["attachment_type"].to_list() == ["image", "gif", "video", "document", None, "image"]
    assert rows["content"][1] == "little\nkitten"
    assert rows["message"][1].endswith("GIF omitted")
    cloud = set(result.word_frequencies["word"])
    assert "mountain" in cloud
    assert not cloud.intersection({"pages", "notes", "omitted", "pdf", "example"})


def test_unicode_mentions_email_addresses_and_domain_policy():
    body = (
        "hello @\u2068First Last\u2069 @\u2060\u2068\u2060P\u2060at\u2060\u2069 "
        "@team a.b+test@example.com example.cl/path www.example.xyz https://a.org/@user/post "
        "keep notes.pdf"
    )
    assert get_word_count(body) == 4
    rows = parse_chat(f"24/12/2026, 10:00 - Lee: {body}")
    assert rows["link_count"][0] == 3
    assert analyze_chat(rows).total_words == 4
    assert get_word_count("the image omitted") == 3
    assert get_word_count("great <Media omitted>") == 1
    assert get_word_count("notes.pdf • \u200e1 page \u200edocument omitted") == 0
    assert not rows.filter(pl.col("is_empty")).height
