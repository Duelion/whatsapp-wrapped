"""Presentation layer for turning reusable analytics into an HTML report."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from .analytics import (
    BADGE_DEFINITIONS,
    ChatAnalytics,
    calculate_badges,
    format_hour,
    get_hour_emoji,
)
from .charts import (
    ChartCollection,
    chart_to_html,
    create_user_hourly_sparkline,
    create_user_sparkline,
)
from .parser import ChatMetadata

ATTACHMENTS = {
    "image": "Photos",
    "video": "Videos",
    "sticker": "Stickers",
    "gif": "GIFs",
    "audio": "Audio",
    "document": "Documents",
    "contact": "Contacts",
}

REPORT_CHARTS = (
    "wordcloud",
    "top_users",
    "messages_by_hour",
    "messages_by_weekday",
    "timeline",
    "calendar_heatmap",
)


@dataclass
class ReportData:
    """Container for all data needed to generate a report."""

    metadata: ChatMetadata
    analytics: ChatAnalytics
    charts_html: dict[str, str]
    user_sparklines: dict[str, str]
    user_hourly_sparklines: dict[str, str]
    user_badges: dict[str, list[dict]]
    formatted_hour: str
    hour_emoji: str


def get_template_dir() -> Path:
    """Get the path to the templates directory."""
    return Path(__file__).parent / "templates"


def _observations(a: ChatAnalytics, counts: dict[str, int]) -> dict:
    """Short, factual comparisons shared by both downloadable formats."""
    users = a.user_stats
    notes = {}
    ranking = ""
    if len(users) > 1:
        first, second = users[:2]
        gap = first.total_messages - second.total_messages
        share = (first.total_messages + second.total_messages) / a.total_messages
        lead = f"{gap:,} messages separated" if gap != 1 else "One message separated"
        ranking = (f"{lead} {first.name} and {second.name}." if gap else
                   f"{first.name} and {second.name} tied for first.")
        ranking += f" Together they sent {share:.1%} of all messages."

    longest = max(u.longest_streak_days for u in users)
    for i, user in enumerate(users):
        note = None
        # Prefer a close finish over a generic volume statistic.
        if i + 1 < len(users):
            following = users[i + 1]
            gap = user.total_messages - following.total_messages
            if gap == 0:
                note = f"Tied with {following.name} on message count."
            elif gap <= user.total_messages * .02:
                unit = "message" if gap == 1 else "messages"
                note = f"Finished {gap:,} {unit} ahead of {following.name}."
        if note is None:
            shares = [
                (user.message_types[k] / counts[k], k)
                for k in ATTACHMENTS if counts.get(k) and user.message_types.get(k, 0) >= 5
            ]
            share, kind = max(shares, default=(0, ""))
            if share >= .25:
                label = ATTACHMENTS[kind] if kind == "gif" else ATTACHMENTS[kind].lower()
                note = f"Sent {user.message_types[kind]:,} of {counts[kind]:,} {label} ({share:.1%})."
            elif user.longest_streak_days > 1 and user.longest_streak_days == longest:
                note = f"Kept the chat going for {user.longest_streak_days} consecutive days."
            elif user.message_types.get("image", 0) >= 100:
                note = f'Shared {user.message_types["image"]:,} photos.'
        notes[user.name] = note or f"Peak hour · {format_hour(user.most_active_hour)}"

    session = a.longest_conversation
    seconds = int((session["end"] - session["start"]).total_seconds())
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    duration = " ".join(f"{n}{unit}" for n, unit in [(hours,"h"),(minutes,"m"),(seconds,"s")] if n)
    weekdays = dict(a.messages_by_weekday.iter_rows())
    high = weekdays[a.most_active_day]
    low_day = min(weekdays, key=weekdays.get)
    low = weekdays[low_day]
    rhythm = f"{a.most_active_day} led with {high:,} messages."
    if high == low:
        rhythm = f"Every weekday recorded {high:,} messages."
    elif low and high / low >= 1.05:
        rhythm += f" That’s {high / low:.1f} times the total for {low_day}."
    return {"notes": notes, "ranking": ranking, "duration": duration or "0s",
                "active": a.messages_by_date.height, "weekday_total": high, "rhythm": rhythm,
                "peak": a.messages_by_hour["count"].max(), "session": session,
                "words": a.word_frequencies.head(5).rows()}


def render_report(
    report_data: ReportData,
    fixed_layout: bool = False,
    quiet: bool = False,
    report_title: str | None = None,
    date_format: str = "%B %d, %Y at %I:%M %p",
) -> str:
    """
    Render the report HTML template with the given data.

    Args:
        report_data: ReportData containing all report information
        fixed_layout: Whether to force desktop layout on all devices
        quiet: Whether to suppress progress messages
        report_title: Custom title for the report (optional, defaults to filename)

    Returns:
        Rendered HTML content as string
    """
    # Set up Jinja2 environment
    template_dir = get_template_dir()
    env = Environment(
        loader=FileSystemLoader(template_dir),
        autoescape=True,
    )
    template = env.get_template("report.html")

    # Render template
    if not quiet:
        print("[*] Rendering HTML report...")

    counts = dict(report_data.analytics.message_type_counts.iter_rows())
    return template.render(
        **_observations(report_data.analytics, counts),
        definitions=BADGE_DEFINITIONS.values(),
        attachment_labels={k: v for k, v in ATTACHMENTS.items() if counts.get(k)},
        attachment_counts=counts,
        metadata=report_data.metadata,
        analytics=report_data.analytics,
        charts=report_data.charts_html,
        user_sparklines=report_data.user_sparklines,
        user_hourly_sparklines=report_data.user_hourly_sparklines,
        user_badges=report_data.user_badges,
        generation_date=datetime.now().strftime(date_format),
        fixed_layout=fixed_layout,
        formatted_hour=report_data.formatted_hour,
        hour_emoji=report_data.hour_emoji,
        report_title=report_title,
    )


def prepare_report(
    analytics: ChatAnalytics,
    metadata: ChatMetadata,
    *,
    chart_keys: tuple[str, ...] = REPORT_CHARTS,
    quiet: bool = False,
) -> ReportData:
    """Prepare the view without accessing raw messages or rerunning analysis."""
    # Generate charts
    if not quiet:
        print("[*] Generating charts...")
    charts_html = ChartCollection(analytics).to_html_dict(keys=chart_keys)

    # Generate user sparklines
    if not quiet:
        print("[*] Generating user sparklines...")
    user_sparklines = {}
    user_hourly_sparklines = {}
    for user_stat in analytics.user_stats:
        sparkline_fig = create_user_sparkline(
            user_stat.daily_activity, user_stat.name, analytics.messages_by_date["date"][0]
        )
        user_sparklines[user_stat.name] = chart_to_html(sparkline_fig, include_plotlyjs=False)

        hourly_sparkline_fig = create_user_hourly_sparkline(
            user_stat.hourly_activity, user_stat.name
        )
        user_hourly_sparklines[user_stat.name] = chart_to_html(
            hourly_sparkline_fig, include_plotlyjs=False
        )

    # Calculate user badges
    if not quiet:
        print("[*] Calculating achievement badges...")
    user_badges = calculate_badges(analytics.user_stats)

    # Format peak hour data
    formatted_hour = format_hour(analytics.most_active_hour)
    hour_emoji = get_hour_emoji(analytics.most_active_hour)

    return ReportData(
        metadata=metadata,
        analytics=analytics,
        charts_html=charts_html,
        user_sparklines=user_sparklines,
        user_hourly_sparklines=user_hourly_sparklines,
        user_badges=user_badges,
        formatted_hour=formatted_hour,
        hour_emoji=hour_emoji,
    )
