"""Presentation layer for turning reusable analytics into an HTML report."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from .analytics import ChatAnalytics, calculate_badges, format_hour, get_hour_emoji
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
        sparkline_fig = create_user_sparkline(user_stat.daily_activity, user_stat.name)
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
