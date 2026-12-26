"""Realistic sender-prefixed WhatsApp records, with synthetic names and text."""

from whatsapp_wrapped import analyze_chat
from whatsapp_wrapped.colab import Chat
from whatsapp_wrapped.parser import filter_system_messages, parse_chat, parse_whatsapp_export


def test_events_do_not_create_members_years_or_threshold_eligibility(tmp_path):
    path = tmp_path / "Group.txt"
    path.write_text(
        "[24/12/2025, 10:00:00] Group: \u200eYou're now an admin.\n"
        "[24/12/2026, 10:00:00] Group: \u200eYou're no longer an admin.\n"
        "[24/12/2026, 10:01:00] You: \u200eYou pinned a message.\n"
        "[24/12/2026, 10:02:00] Sam: \u200fSam  pinned a message.\n"
        "[24/12/2026, 10:03:00] Sam: \u200eMissed voice call\n"
        "[24/12/2026, 10:04:00] Sam: \u200eThis message was deleted.\n"
        "[24/12/2026, 10:05:00] Sam: \u200eSe eliminó este mensaje.\n"
        "[24/12/2026, 10:06:00] Sam: hello\n"
        "[24/12/2026, 10:07:00] Lee: hello\n"
        "[24/12/2026, 10:08:00] Lee: \u200eimage omitted",
        encoding="utf-8",
    )
    raw, _ = parse_whatsapp_export(path, filter_system=False)
    assert raw["is_system"].to_list() == [True] * 7 + [False] * 3
    chat = Chat.load(path)
    assert chat.counts == {2026: {"Sam": 1, "Lee": 2}}
    assert chat.metadata.total_members == 2
    selected, _ = parse_whatsapp_export(path, min_messages=2)
    assert selected["name"].to_list() == ["Lee", "Lee"]


def test_keep_authored_text_and_remove_only_export_metadata():
    rows = filter_system_messages(
        parse_chat(
            "24/12/2026, 10:00 - You: You pinned a message.\n"
            "24/12/2026, 10:01 - Group: video games\n"
            "24/12/2026, 10:02 - Sam: \u200eI left early\n"
            "24/12/2026, 10:03 - Sam: hello\u200e<This message was edited>\n"
            "24/12/2026, 10:04 - Sam: \u200ePOLL:\nLunch?\nOPTION: pizza (2 votes)\nOPTION: pasta (1 vote)"
        )
    )
    assert rows["message_type"].to_list() == ["text"] * 5
    result = analyze_chat(rows)
    assert result.total_members == 3
    assert result.total_words == sum(user.total_words for user in result.user_stats) == 13
    assert "OPTION:" in rows["message"][-1]


def test_conversation_can_cross_midnight_and_ends_after_over_30_minutes():
    rows = parse_chat(
        "24/12/2026, 23:45 - Lee: one\n"
        "25/12/2026, 00:15 - Sam: two\n"
        "25/12/2026, 00:46 - Lee: three\n"
        "25/12/2026, 00:47 - Sam: four\n"
        "25/12/2026, 00:48 - Lee: five"
    )
    session = analyze_chat(rows.reverse()).longest_conversation
    assert session["messages"] == session["participants"] == 2
    assert session["duration_minutes"] == 30
    assert session["start"].day == 24 and session["end"].day == 25
    assert analyze_chat(rows.head(1)).longest_conversation["duration_minutes"] == 0
