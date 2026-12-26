"""
WhatsApp Chat Analytics Module

Provides comprehensive analysis functions for WhatsApp chat data.
Generates statistics, patterns, and insights for the report.
"""

import math
from collections import Counter
from dataclasses import dataclass
from datetime import date
from itertools import pairwise

import polars as pl

from .content import with_content_fields
from .text import EMOJI, word_count
from .text import extract_emojis as extract_emojis
from .text import extract_word_frequencies as extract_word_frequencies
from .text import get_word_count as get_word_count


@dataclass
class UserStats:
    """Statistics for a single user."""

    name: str
    total_messages: int
    total_words: int
    avg_message_length: float  # Words per text message or link caption
    top_emojis: list[tuple[str, int]]  # List of (emoji, count) tuples
    emoji_count: int
    longest_silence_days: int
    longest_streak_days: int
    most_active_hour: int
    message_types: dict[str, int]
    link_count: int
    activity_category: str  # "night_owl", "early_bird", "balanced"
    daily_activity: pl.Series  # Daily message counts for sparkline
    hourly_activity: pl.Series  # Hourly message counts (0-23) for daily pattern sparkline


@dataclass
class ChatAnalytics:
    """Complete analytics for a WhatsApp chat."""

    # Overview stats
    total_messages: int
    total_members: int
    total_words: int
    total_days: int
    messages_per_day: float
    most_active_day: str
    most_active_hour: int

    # User rankings
    user_stats: list[UserStats]
    top_messagers: list[tuple[str, int]]

    # Time-based data (stored as DataFrames with keys and counts for compatibility with charts)
    messages_by_hour: pl.DataFrame  # columns: hour, count
    messages_by_weekday: pl.DataFrame  # columns: weekday, count
    messages_by_date: pl.DataFrame  # columns: date, count
    messages_by_month: pl.DataFrame  # columns: month, count

    # Hourly activity per user (for heatmap)
    hourly_activity_by_user: pl.DataFrame

    # Message type breakdown
    message_type_counts: pl.DataFrame  # columns: message_type, count
    message_type_by_user: pl.DataFrame

    # Emoji stats
    top_emojis_overall: list[tuple[str, int]]
    emoji_diversity: int  # unique emojis used

    # Special stats
    busiest_day: tuple[str, int]  # (date_str, count)
    quietest_day: tuple[str, int]
    longest_conversation: dict  # Longest active session by elapsed time
    total_attachments: int
    total_links: int
    total_stickers: int  # total stickers sent

    # Word cloud data
    word_frequencies: pl.DataFrame  # Word frequencies for word cloud (columns: word, count)


def _prepare(df: pl.DataFrame) -> pl.DataFrame:
    return with_content_fields(df).select(
        "name",
        "link_count",
        "attachment_type",
        "message_type",
        pl.col("timestamp").dt.date().alias("date"),
        pl.col("timestamp").dt.hour().alias("hour"),
        word_count(),
        pl.col("metric_text").str.extract_all(EMOJI).alias("emojis"),
    )


def _activity(dates: list[date]) -> tuple[int, int]:
    """Longest run of active dates and longest gap of complete inactive dates."""
    best = current = int(bool(dates))
    silence = 0
    for before, after in pairwise(dates):
        gap = (after - before).days
        current = current + 1 if gap == 1 else 1
        best = max(best, current)
        silence = max(silence, gap - 1)
    return best, silence


def _rank(counts: Counter, limit: int) -> list[tuple[str, int]]:
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]


def _member_stats(
    rows: pl.DataFrame, name: str, dates: list[date] | None, emojis: Counter
) -> UserStats:
    daily = Counter(rows["date"])
    active_dates = sorted(daily)
    streak, silence = _activity(active_dates)
    hourly = Counter(rows["hour"])
    hours = [hourly[h] for h in range(24)]
    night, morning, afternoon, evening = (sum(hours[i : i + 6]) for i in range(0, 24, 6))
    if night + evening > morning + afternoon:
        category = "night_owl"
    elif morning > evening:
        category = "early_bird"
    else:
        category = "balanced"

    types = Counter(rows["message_type"])
    words = rows["word_count"].sum()
    # Use the same units as the member card. Pure links have no caption.
    captions = rows.filter((pl.col("message_type") != "text") & (pl.col("word_count") > 0)).height
    return UserStats(
        name=name,
        total_messages=rows.height,
        total_words=words,
        avg_message_length=round(words / max(types["text"] + captions, 1), 1),
        top_emojis=_rank(emojis, 7),
        emoji_count=emojis.total(),
        longest_silence_days=silence,
        longest_streak_days=streak,
        most_active_hour=hours.index(max(hours)) if rows.height else 12,
        message_types=dict(types),
        link_count=rows["link_count"].sum(),
        activity_category=category,
        daily_activity=pl.Series(
            "len", [daily[d] for d in (active_dates if dates is None else dates)], dtype=pl.UInt32
        ),
        hourly_activity=pl.Series("len", hours, dtype=pl.UInt32),
    )


def calculate_user_stats(
    df: pl.DataFrame, user_name: str, date_range: list[date] | None = None
) -> UserStats:
    """Compute the same metrics as analyze_chat for just one member."""
    rows = _prepare(df.filter(pl.col("name") == user_name))
    return _member_stats(
        rows, user_name, date_range, Counter(rows["emojis"].explode().drop_nulls())
    )


def _time_counts(daily: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    weekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    totals = [0] * 7
    months = Counter()
    for day, count in daily.iter_rows():
        totals[day.weekday()] += count
        months[day.strftime("%Y-%m")] += count
    return (
        pl.DataFrame({"weekday": weekdays, "count": totals}, schema_overrides={"count": pl.UInt32}),
        pl.DataFrame(
            {"month": list(months), "count": list(months.values())},
            schema_overrides={"count": pl.UInt32},
        ),
    )


def _longest_conversation(df: pl.DataFrame) -> dict:
    """Prefer exchanges with multiple senders. A gap over 30 minutes ends a session."""
    sessions = (
        df.select("timestamp", "name")
        .sort("timestamp")
        .with_columns(
            (pl.col("timestamp").diff() > pl.duration(minutes=30))
            .fill_null(False)
            .cast(pl.UInt32)
            .cum_sum()
            .alias("session")
        )
        .group_by("session")
        .agg(
            pl.col("timestamp").min().alias("start"),
            pl.col("timestamp").max().alias("end"),
            pl.len().alias("messages"),
            pl.col("name").n_unique().alias("participants"),
        )
        .with_columns(
            (pl.col("end") - pl.col("start")).alias("duration"),
            (pl.col("participants") > 1).alias("exchange"),
        )
    )
    best = sessions.sort(
        ["exchange", "duration", "messages", "start"], descending=[True, True, True, False]
    ).row(0, named=True)
    busiest = sessions.sort(
        ["exchange", "messages", "start"], descending=[True, True, False]
    ).row(0, named=True)
    start, end = best["start"], best["end"]
    label = start.strftime("%B %d, %Y")
    if end.date() != start.date():
        label += end.strftime(" – %B %d, %Y")
    return {
        "date": label,
        "most_messages": busiest["messages"],
        "busiest_start": busiest["start"],
        "messages": best["messages"],
        "participants": best["participants"],
        "start": start,
        "end": end,
        "duration_minutes": int(best["duration"].total_seconds() // 60),
    }


def analyze_chat(df: pl.DataFrame) -> ChatAnalytics:
    """Analyze a selection once. Include both calendar endpoints and zero-fill gaps."""
    if df.is_empty():
        raise ValueError("Cannot analyze a chat with no messages.")
    rows = _prepare(df)
    messages_by_date = rows.group_by("date").len(name="count").sort("date")
    days = pl.date_range(
        messages_by_date["date"][0], messages_by_date["date"][-1], eager=True
    ).to_list()
    messages_by_weekday, messages_by_month = _time_counts(messages_by_date)

    # Partition once instead of filtering the entire conversation for every name.
    users = []
    overall = Counter()
    for group in rows.partition_by("name", maintain_order=False):
        emojis = Counter(group["emojis"].explode().drop_nulls())
        overall.update(emojis)
        users.append(_member_stats(group, group["name"][0], days, emojis))
    users.sort(key=lambda u: (-u.total_messages, u.name))

    names = [u.name for u in users]
    hourly_by_user = pl.DataFrame(
        {"name": names, **{str(h): [u.hourly_activity[h] for u in users] for h in range(24)}}
    )
    hourly_totals = [
        sum(column) for column in zip(*(u.hourly_activity.to_list() for u in users), strict=True)
    ]
    messages_by_hour = pl.DataFrame(
        {"hour": range(24), "count": hourly_totals}, schema_overrides={"count": pl.UInt32}
    )
    most_active_hour = messages_by_hour["count"].arg_max()
    most_active_day = messages_by_weekday["weekday"][messages_by_weekday["count"].arg_max()]

    types = Counter(rows["message_type"])
    message_type_counts = pl.DataFrame(
        _rank(types, len(types)),
        schema={"message_type": pl.String, "count": pl.UInt32},
        orient="row",
    )
    message_type_by_user = pl.DataFrame(
        {
            "name": names,
            **{kind: [u.message_types.get(kind, 0) for u in users] for kind in sorted(types)},
        }
    )
    busiest = messages_by_date.row(messages_by_date["count"].arg_max(), named=True)
    quietest = messages_by_date.row(messages_by_date["count"].arg_min(), named=True)
    return ChatAnalytics(
        total_messages=rows.height,
        total_members=len(users),
        total_words=rows["word_count"].sum(),
        total_days=len(days),
        messages_per_day=round(rows.height / len(days), 1),
        most_active_day=most_active_day,
        most_active_hour=most_active_hour,
        user_stats=users,
        top_messagers=[(u.name, u.total_messages) for u in users],
        messages_by_hour=messages_by_hour,
        messages_by_weekday=messages_by_weekday,
        messages_by_date=messages_by_date,
        messages_by_month=messages_by_month,
        hourly_activity_by_user=hourly_by_user,
        message_type_counts=message_type_counts,
        message_type_by_user=message_type_by_user,
        top_emojis_overall=_rank(overall, 10),
        emoji_diversity=len(overall),
        busiest_day=(str(busiest["date"]), busiest["count"]),
        quietest_day=(str(quietest["date"]), quietest["count"]),
        longest_conversation=_longest_conversation(df),
        total_attachments=rows["attachment_type"].count(),
        total_links=rows["link_count"].sum(),
        total_stickers=types["sticker"],
        word_frequencies=extract_word_frequencies(df),
    )


def format_duration(days: int) -> str:
    """Format a duration in days to a human-readable string."""
    if days == 0:
        return "< 1 day"
    elif days == 1:
        return "1 day"
    elif days < 7:
        return f"{days} days"
    elif days < 30:
        weeks = days // 7
        return f"{weeks} week{'s' if weeks > 1 else ''}"
    elif days < 365:
        months = days // 30
        return f"{months} month{'s' if months > 1 else ''}"
    else:
        years = days // 365
        return f"{years} year{'s' if years > 1 else ''}"


def format_hour(hour: int) -> str:
    """Format an hour (0-23) to a readable time string."""
    if hour == 0:
        return "12:00 AM"
    elif hour < 12:
        return f"{hour}:00 AM"
    elif hour == 12:
        return "12:00 PM"
    else:
        return f"{hour - 12}:00 PM"


def get_hour_emoji(hour: int) -> str:
    """Get an emoji representing the time of day for a given hour (0-23)."""
    if 0 <= hour < 6:
        return "🌙"  # Night / Late night
    elif 6 <= hour < 12:
        return "🌅"  # Morning / Sunrise
    elif 12 <= hour < 18:
        return "☀️"  # Afternoon / Day
    else:
        return "🌆"  # Evening / Sunset


def get_activity_emoji(category: str) -> str:
    """Get an ASCII art representation for activity category."""
    if category == "night_owl":
        return "🦉"
    elif category == "early_bird":
        return "🐦"
    else:
        return "⚖️"


# Badge definitions for user achievements
BADGE_DEFINITIONS = {
    "streak_master": {
        "emoji": "🔥",
        "label": "Streak Master",
        "description": "Longest consecutive days active",
    },
    "ghost": {
        "emoji": "👻",
        "label": "Ghost",
        "description": "Most full days between active dates",
    },
    "night_owl": {
        "emoji": "🦉",
        "label": "Night Owl",
        "description": "Highest share from 6 pm to 5:59 am",
    },
    "early_bird": {
        "emoji": "🐦",
        "label": "Early Bird",
        "description": "Highest share from 6 am to 11:59 am",
    },
    "emoji_king": {
        "emoji": "😂",
        "label": "Emoji King",
        "description": "Most emojis used",
    },
    "shutterbug": {
        "emoji": "📸",
        "label": "Shutterbug",
        "description": "Most images shared",
    },
    "director": {
        "emoji": "🎬",
        "label": "Director",
        "description": "Most videos shared",
    },
    "sticker_maniac": {
        "emoji": "🎭",
        "label": "Sticker Maniac",
        "description": "Most stickers used",
    },
    "voice_actor": {
        "emoji": "🎤",
        "label": "Voice Actor",
        "description": "Most audio messages",
    },
    "link_sharer": {
        "emoji": "🔗",
        "label": "Link Sharer",
        "description": "Most links shared",
    },
    "novelist": {
        "emoji": "📝",
        "label": "Novelist",
        "description": "Most words per text or link caption",
    },
    "speedster": {
        "emoji": "⚡",
        "label": "Short & Sweet",
        "description": "Fewest words per text or link caption",
    },
}


def _is_valid_badge_value(val, threshold):
    """Check if value is valid (not None, not NaN, above threshold)."""
    if val is None:
        return False
    if isinstance(val, float) and math.isnan(val):
        return False
    return val > threshold


def _award_max_badge(
    badge_id: str,
    user_stats: list[UserStats],
    badges_by_user: dict[str, list[dict]],
    metric_func,
    detail_func=None,
    min_value=0,
):
    """Award badge to user(s) with maximum value for a metric."""
    values = [(user, metric_func(user)) for user in user_stats]
    # Filter out NaN values and values below threshold
    values = [(user, val) for user, val in values if _is_valid_badge_value(val, min_value)]

    if not values:
        return

    max_value = max(val for _, val in values)
    winners = [user for user, val in values if val == max_value]

    badge_def = BADGE_DEFINITIONS[badge_id]
    for winner in winners:
        detail = detail_func(winner, max_value) if detail_func else f"{max_value}"
        badges_by_user[winner.name].append(
            {
                "badge_id": badge_id,
                "emoji": badge_def["emoji"],
                "label": badge_def["label"],
                "detail": detail,
            }
        )


def _award_min_badge(
    badge_id: str,
    user_stats: list[UserStats],
    badges_by_user: dict[str, list[dict]],
    metric_func,
    detail_func=None,
    threshold=0,
):
    """Award badge to user(s) with minimum value for a metric."""
    values = [(user, metric_func(user)) for user in user_stats]
    # Filter out NaN values and values at or below threshold
    values = [(user, val) for user, val in values if _is_valid_badge_value(val, threshold)]

    if not values:
        return

    min_val = min(val for _, val in values)
    winners = [user for user, val in values if val == min_val]

    badge_def = BADGE_DEFINITIONS[badge_id]
    for winner in winners:
        detail = detail_func(winner, min_val) if detail_func else f"{min_val}"
        badges_by_user[winner.name].append(
            {
                "badge_id": badge_id,
                "emoji": badge_def["emoji"],
                "label": badge_def["label"],
                "detail": detail,
            }
        )


def calculate_badges(user_stats: list[UserStats]) -> dict[str, list[dict]]:
    """
    Calculate achievement badges for users based on their stats.

    Returns a dict mapping username to list of badge dicts with:
    - badge_id: the badge identifier
    - emoji: the badge emoji
    - label: the badge label
    - detail: specific achievement detail

    Args:
        user_stats: List of UserStats objects

    Returns:
        Dict mapping username to list of earned badges
    """
    if not user_stats:
        return {}

    badges_by_user = {user.name: [] for user in user_stats}

    # Streak Master - longest consecutive days active
    _award_max_badge(
        "streak_master",
        user_stats,
        badges_by_user,
        lambda u: u.longest_streak_days,
        lambda u, v: f"{int(v)} consecutive days",
        min_value=0,
    )

    # Ghost - longest silence between messages
    _award_max_badge(
        "ghost",
        user_stats,
        badges_by_user,
        lambda u: u.longest_silence_days,
        lambda u, v: f"{int(v)} days silent",
        min_value=0,
    )

    # Night Owl - highest percentage of messages during night hours (0-6, 18-24)
    def night_percentage(user):
        # hourly_activity is a Series of length 24 (indices 0-23)
        night_indices = list(range(0, 6)) + list(range(18, 24))
        night_hours = user.hourly_activity.gather(night_indices).sum()
        total = user.hourly_activity.sum()
        return (night_hours / total * 100) if total > 0 else 0

    _award_max_badge(
        "night_owl",
        user_stats,
        badges_by_user,
        night_percentage,
        lambda u, v: f"{int(v)}% night messages",
        min_value=0,
    )

    # Early Bird - highest percentage of messages during morning hours (6-12)
    def morning_percentage(user):
        # hourly_activity is a Series of length 24 (indices 0-23)
        morning_indices = list(range(6, 12))
        morning_hours = user.hourly_activity.gather(morning_indices).sum()
        total = user.hourly_activity.sum()
        return (morning_hours / total * 100) if total > 0 else 0

    _award_max_badge(
        "early_bird",
        user_stats,
        badges_by_user,
        morning_percentage,
        lambda u, v: f"{int(v)}% morning messages",
        min_value=0,
    )

    # Emoji King - most emojis used
    _award_max_badge(
        "emoji_king",
        user_stats,
        badges_by_user,
        lambda u: u.emoji_count,
        lambda u, v: f"{int(v):,} emojis used",
        min_value=0,
    )

    # Shutterbug - most images shared
    _award_max_badge(
        "shutterbug",
        user_stats,
        badges_by_user,
        lambda u: u.message_types.get("image", 0),
        lambda u, v: f"{int(v):,} images shared",
        min_value=0,
    )

    # Director - most videos shared
    _award_max_badge(
        "director",
        user_stats,
        badges_by_user,
        lambda u: u.message_types.get("video", 0),
        lambda u, v: f"{int(v):,} videos shared",
        min_value=0,
    )

    # Sticker Maniac - most stickers sent
    _award_max_badge(
        "sticker_maniac",
        user_stats,
        badges_by_user,
        lambda u: u.message_types.get("sticker", 0),
        lambda u, v: f"{int(v):,} stickers sent",
        min_value=0,
    )

    # Voice Actor - most audio/voice messages
    _award_max_badge(
        "voice_actor",
        user_stats,
        badges_by_user,
        lambda u: u.message_types.get("audio", 0),
        lambda u, v: f"{int(v):,} voice messages",
        min_value=0,
    )

    # Link Sharer - most links shared
    _award_max_badge(
        "link_sharer",
        user_stats,
        badges_by_user,
        lambda u: u.link_count,
        lambda u, v: f"{int(v):,} links shared",
        min_value=0,
    )

    # Novelist - longest average message length
    _award_max_badge(
        "novelist",
        user_stats,
        badges_by_user,
        lambda u: u.avg_message_length,
        lambda u, v: f"{v:g} words/message",
        min_value=0,
    )

    # Short & Sweet - shortest average message length
    _award_min_badge(
        "speedster",
        user_stats,
        badges_by_user,
        lambda u: u.avg_message_length,
        lambda u, v: f"{v:g} words/message",
        threshold=0,
    )

    return badges_by_user
