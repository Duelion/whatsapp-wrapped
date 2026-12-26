"""Exact expectations for parsing, metric definitions and repeatable rankings."""

import polars as pl
import pytest

from whatsapp_wrapped import analyze_chat
from whatsapp_wrapped.analytics import (
    calculate_user_stats,
    extract_emojis,
    get_word_count,
)
from whatsapp_wrapped.parser import filter_system_messages, parse_chat


def test_word_metrics_use_caption_words_and_ignore_non_words():
    df = parse_chat(
        "24/01/2026, 10:00 - Sam:   picnic   café\n"
        "sandwiches @username 😂\n"
        "24/01/2026, 10:01 - Sam: https://example.org/path picnic\n"
        "24/01/2026, 10:02 - Sam: https://example.org/path\n"
        "24/01/2026, 10:03 - Sam: <Media omitted>"
    )
    result = analyze_chat(df)
    member = result.user_stats[0]
    assert result.total_words == member.total_words == 4
    assert member.avg_message_length == 2
    assert calculate_user_stats(df, "Sam").avg_message_length == 2
    assert [get_word_count(message) for message in df["message"]] == [3, 1, 0, 0]
    cloud = dict(result.word_frequencies.iter_rows())
    assert cloud["picnic"] == 2
    assert not {"username", "example", "path", "omitted"} & cloud.keys()


def test_emoji_sequences_are_visual_units():
    sequence = "中文 안녕 🧑🏽‍💻🇨🇱❤️1️⃣😂😂"
    assert extract_emojis(sequence) == ["🧑🏽‍💻", "🇨🇱", "❤️", "1️⃣", "😂", "😂"]
    result = analyze_chat(parse_chat(f"24/01/2026, 10:00 - Sam: {sequence}"))
    assert get_word_count("1️⃣") == 0
    assert result.emoji_diversity == 5
    assert result.top_emojis_overall[0] == ("😂", 2)
    assert result.user_stats[0].emoji_count == 6


def test_calendar_days_gaps_streaks_and_cross_year_totals():
    df = parse_chat(
        "31/12/2025, 23:59 - Kai: hello\n"
        "01/01/2026, 00:01 - Kai: happy new year\n"
        "04/01/2026, 00:02 - Kai: back"
    )
    result = analyze_chat(df.reverse())
    assert result.total_days == 5
    assert result.messages_per_day == 0.6
    assert result.messages_by_month.rows() == [("2025-12", 1), ("2026-01", 2)]
    member = result.user_stats[0]
    assert member.daily_activity.to_list() == [1, 1, 0, 0, 1]
    assert member.longest_streak_days == 2
    assert member.longest_silence_days == 2
    assert member.most_active_hour == 0
    assert result.busiest_day == result.quietest_day == ("2025-12-31", 1)


def test_authored_text_is_not_a_group_event():
    df = parse_chat(
        "24/01/2026, 08:00 - Pat joined the group\n"
        "24/01/2026, 08:01 - Sam: I left the keys behind\n"
        "24/01/2026, 08:02 - System: ya salió el sol\n"
        "24/01/2026, 08:03 - Pat: \u200ePat added Drew"
    )
    assert filter_system_messages(df)["name"].to_list() == ["Sam", "System"]


def test_invalid_timestamp_does_not_duplicate_previous_message():
    df = parse_chat(
        "24/01/2026, 10:00 - Kai: hello\n"
        "35/45/2026, 10:00 - example: invalid date\n"
        "24/01/2026, 10:01 - Pat: hi"
    )
    assert df.height == 2
    assert "invalid date" in df["message"][0]


def test_equal_counts_are_ordered_identically_when_input_reversed():
    df = parse_chat("24/01/2026, 11:00 - Zoe: mango 😅\n24/01/2026, 09:00 - Ada: citrus 😃")
    first, second = analyze_chat(df), analyze_chat(df.reverse())
    assert first.top_messagers == second.top_messagers == [("Ada", 1), ("Zoe", 1)]
    assert first.most_active_hour == second.most_active_hour == 9
    assert first.top_emojis_overall == second.top_emojis_overall
    assert first.word_frequencies.equals(second.word_frequencies)
    assert first.hourly_activity_by_user.equals(second.hourly_activity_by_user)
    assert first.message_type_by_user.equals(second.message_type_by_user)


def test_empty_and_media_only_inputs():
    with pytest.raises(ValueError, match="no messages"):
        analyze_chat(pl.DataFrame())
    result = analyze_chat(parse_chat("24/01/2026, 11:00 - Kai: sticker omitted"))
    assert result.total_days == result.total_stickers == 1
    assert result.total_words == result.emoji_diversity == 0
    assert result.user_stats[0].longest_silence_days == 0
    assert result.word_frequencies.is_empty()


def test_normalization_preserves_distinct_senders():
    df = parse_chat(
        "24/01/2026, 10:00 - Alex!: hello\n"
        "24/01/2026, 10:01 - Alex?: hi\n"
        "24/01/2026, 10:02 - 🐱: morning"
    )
    assert df["name"].to_list() == ["Alex!", "Alex?", "🐱"]
    assert analyze_chat(df).total_members == 3


def test_cloud_combines_accent_variants_and_preserves_enye():
    rows = parse_chat(
        "24/01/2026, 10:01 - Pat: miércoles MIERCOLES mie\u0301rcoles "
        "pingüino pinguino caña cana can\u0303a"
    )
    result = analyze_chat(rows)
    cloud = dict(result.word_frequencies.iter_rows())
    assert cloud["miercoles"] == 3
    assert cloud["pinguino"] == 2
    assert cloud["caña"] == 2
    assert cloud["cana"] == 1
    assert result.total_words == 8
