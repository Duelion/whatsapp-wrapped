"""
WhatsApp Chat Charts Module

Generates Plotly charts with a modern dark aesthetic.
"""

from datetime import date, timedelta
from functools import cached_property
from typing import TYPE_CHECKING

import plotly.graph_objects as go
import polars as pl

if TYPE_CHECKING:
    from .analytics import ChatAnalytics

# Modern dark color palette
COLORS = {
    # Backgrounds
    "background": "#09090b",
    "paper": "#18181b",
    "surface": "#1f1f23",
    # Borders & Grid
    "grid": "#27272a",
    "border": "#3f3f46",
    # Text
    "text": "#fafafa",
    "text_secondary": "#a1a1aa",
    "text_muted": "#b0b0bc",
    # Accents
    "blue": "#3b82f6",
    "green": "#22c55e",
    "amber": "#f59e0b",
    "violet": "#8b5cf6",
    "rose": "#f43f5e",
    "cyan": "#06b6d4",
}

# Accent colors for multi-series charts
ACCENT_COLORS = [
    COLORS["blue"],
    COLORS["violet"],
    COLORS["cyan"],
    COLORS["amber"],
    COLORS["green"],
    COLORS["rose"],
]

# Gradient-like color scales
BLUE_GRADIENT = [
    [0, "rgba(59, 130, 246, 0.1)"],
    [0.5, "rgba(59, 130, 246, 0.5)"],
    [1, "rgba(139, 92, 246, 0.9)"],
]


def get_modern_layout(
    title: str = "",
    xaxis_title: str = "",
    yaxis_title: str = "",
    height: int = 400,
    show_legend: bool = True,
) -> dict:
    """Get the base Plotly layout with modern dark aesthetic."""
    return {
        "template": "plotly_dark",
        "paper_bgcolor": COLORS["paper"],
        "plot_bgcolor": COLORS["background"],
        "font": {
            "family": "Geist, -apple-system, BlinkMacSystemFont, sans-serif",
            "color": COLORS["text"],
            "size": 12,
        },
        "title": {
            "text": title if title else "",
            "font": {"size": 14, "color": COLORS["text_secondary"]},
            "x": 0.02,
            "xanchor": "left",
            "y": 0.98,
            "yanchor": "top",
        },
        "xaxis": {
            "title": xaxis_title,
            "gridcolor": COLORS["grid"],
            "linecolor": COLORS["grid"],
            "tickfont": {"color": COLORS["text_muted"], "size": 11},
            "title_font": {"color": COLORS["text_secondary"], "size": 12},
            "showgrid": True,
            "gridwidth": 1,
            "zeroline": False,
        },
        "yaxis": {
            "title": yaxis_title,
            "gridcolor": COLORS["grid"],
            "linecolor": COLORS["grid"],
            "tickfont": {"color": COLORS["text_muted"], "size": 11},
            "title_font": {"color": COLORS["text_secondary"], "size": 12},
            "showgrid": True,
            "gridwidth": 1,
            "zeroline": False,
        },
        "height": height,
        "margin": {"l": 65, "r": 35, "t": 50, "b": 55},
        "showlegend": show_legend,
        "legend": {
            "bgcolor": "rgba(0,0,0,0)",
            "font": {"color": COLORS["text_muted"], "size": 11},
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "left",
            "x": 0,
        },
        "hoverlabel": {
            "bgcolor": COLORS["surface"],
            "bordercolor": COLORS["border"],
            "font": {"color": COLORS["text"], "size": 12},
        },
    }


def chart_to_html(fig: go.Figure, include_plotlyjs: bool = False) -> str:
    """Convert a Plotly figure to an HTML div string."""
    return fig.to_html(
        include_plotlyjs=include_plotlyjs,
        full_html=False,
        div_id=None,
        config={
            "displayModeBar": False,
            "responsive": True,
        },
    )


def create_messages_by_hour_chart(messages_by_hour: pl.DataFrame) -> go.Figure:
    """Create a bar chart showing message distribution by hour with gradient colors."""
    if len(messages_by_hour) == 0:
        return go.Figure()

    hours = messages_by_hour["hour"].to_list()
    values = messages_by_hour["count"].to_list()

    total = sum(values) if values else 1
    percentages = [(v / total * 100) for v in values]

    # Create gradient from blue (#3b82f6) to cyan (#06b6d4) based on hour position
    n = len(hours)
    colors = []
    for i in range(n):
        ratio = i / max(n - 1, 1)
        # Interpolate: blue (59, 130, 246) -> cyan (6, 182, 212)
        r = int(59 + (6 - 59) * ratio)
        g = int(130 + (182 - 130) * ratio)
        b = int(246 + (212 - 246) * ratio)
        colors.append(f"rgb({r}, {g}, {b})")

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=hours,
            y=values,
            marker={"color": ["#5eead4" if v == max(values) else color
                              for v, color in zip(values, colors, strict=True)],
                    "line": {"width": 0}},
            customdata=percentages,
            hovertemplate="<b>%{x}:00</b>: %{y:,} msgs (%{customdata:.1f}%)<extra></extra>",
        )
    )

    layout = get_modern_layout(
        title="",  # No title - will be added in HTML
        xaxis_title="Hour",
        yaxis_title="Messages",
        show_legend=False,
    )
    layout["xaxis"]["tickmode"] = "array"
    layout["xaxis"]["tickvals"] = list(range(0, 24, 3))
    layout["xaxis"]["ticktext"] = ["12am", "3am", "6am", "9am", "12pm", "3pm", "6pm", "9pm"]
    layout["bargap"] = 0.15

    fig.update_layout(**layout)

    return fig


def create_messages_by_weekday_chart(messages_by_weekday: pl.DataFrame) -> go.Figure:
    """Create a bar chart showing message distribution by day of week with gradient colors."""
    if len(messages_by_weekday) == 0:
        return go.Figure()

    short_days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    values = messages_by_weekday["count"].to_list()

    total = sum(values) if values else 1
    percentages = [(v / total * 100) for v in values]

    # Create gradient from violet (#8b5cf6) to rose (#f43f5e) based on day position
    n = len(short_days)
    colors = []
    for i in range(n):
        ratio = i / max(n - 1, 1)
        # Interpolate: violet (139, 92, 246) -> rose (244, 63, 94)
        r = int(139 + (244 - 139) * ratio)
        g = int(92 + (63 - 92) * ratio)
        b = int(246 + (94 - 246) * ratio)
        colors.append(f"rgb({r}, {g}, {b})")

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=short_days,
            y=values,
            marker={"color": ["#5eead4" if v == max(values) else color
                              for v, color in zip(values, colors, strict=True)],
                    "line": {"width": 0}},
            customdata=percentages,
            hovertemplate="<b>%{x}</b>: %{y:,} msgs (%{customdata:.1f}%)<extra></extra>",
        )
    )

    layout = get_modern_layout(
        title="",  # No title - will be added in HTML
        xaxis_title="Day",
        yaxis_title="Messages",
        show_legend=False,
    )
    layout["bargap"] = 0.25

    fig.update_layout(**layout)

    return fig


def create_timeline_chart(messages_by_date: pl.DataFrame) -> go.Figure:
    """Create an area chart showing daily message counts over time."""
    if len(messages_by_date) == 0:
        return go.Figure()

    messages_by_date = messages_by_date.upsample(time_column="date", every="1d").fill_null(0)

    dates = messages_by_date["date"].to_list()
    values = messages_by_date["count"].to_list()

    fig = go.Figure()

    # Raw daily values with area fill
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=values,
            fill="tozeroy",
            fillcolor="rgba(59, 130, 246, 0.1)",
            line={"color": "#5477aa", "width": 1},
            mode="lines" if len(dates) > 1 else "markers",
            name="Messages",
            hovertemplate="<b>%{x|%b %d}</b>: %{y:,} msgs<extra></extra>",
        )
    )

    layout = get_modern_layout(
        title="",  # No title - will be added in HTML
        xaxis_title="",  # Remove axis title - months are self-explanatory
        yaxis_title="Messages",
        height=350,
        show_legend=False,  # Single trace, no legend needed
    )

    trend = messages_by_date["count"].rolling_mean(7, min_samples=1)
    fig.add_scatter(
        x=dates, y=trend.to_list(), mode="lines", name="7-day average",
        line={"color": "#5eead4", "width": 2.5},
        hovertemplate="%{x|%b %d} · 7-day average %{y:.1f}<extra></extra>",
    )
    peaks = []
    for day, count in messages_by_date.sort("count", descending=True, maintain_order=True).iter_rows():
        if not peaks or (count and all(abs((day - d).days) > len(dates) / 7 for d in peaks)):
            peaks.append(day)
            fig.add_annotation(
                x=day, y=count, text=f"{day:%b %d} · {count:,}",
                font={"color": "white"}, bgcolor="#334155", borderpad=4,
                ax=45 if day <= dates[len(dates)//2] else -45, ay=-28,
            )
            if len(peaks) == 2:
                break
    layout["margin"]["t"] = 55
    # Generate month ticks for the date range using Polars
    if dates:
        min_date = min(dates)
        max_date = max(dates)

        # Create first day of month for min_date
        if isinstance(min_date, date):
            first_of_month = date(min_date.year, min_date.month, 1)
        else:
            first_of_month = min_date.replace(day=1)

        # Use Polars date_range to generate month starts
        month_range = pl.date_range(
            first_of_month,
            max_date,
            interval="1mo",
            eager=True
        )
        month_ticks = month_range.cast(pl.Date).to_list()

        # Format as abbreviated month names (Jan, Feb, etc.)
        tick_labels = [d.strftime("%b") for d in month_ticks]

        # Update x-axis with month ticks, slanted for readability
        layout["xaxis"]["tickmode"] = "array"
        layout["xaxis"]["tickvals"] = month_ticks
        layout["xaxis"]["ticktext"] = tick_labels
        layout["xaxis"]["tickangle"] = -45  # Slant for better fit
        layout["margin"]["b"] = 70  # Extra bottom margin for slanted labels

    fig.update_layout(**layout)

    return fig


def create_top_users_chart(top_messagers: list[tuple[str, int]]) -> go.Figure:
    """Create a stylish horizontal bar chart with gradient colors."""
    if len(top_messagers) == 0:
        return go.Figure()

    users = [u[0] for u in top_messagers]
    counts = [u[1] for u in top_messagers]

    total = sum(counts) if counts else 1
    percentages = [(c / total * 100) for c in counts]

    # Reverse for horizontal bar (bottom to top)
    users = users[::-1]
    counts = counts[::-1]
    percentages = percentages[::-1]

    n = len(users)

    # Create gradient colors from blue to violet based on position
    colors = []
    for i in range(n):
        ratio = i / max(n - 1, 1)
        # Interpolate between blue (#3b82f6) and violet (#8b5cf6)
        r = int(59 + (139 - 59) * ratio)
        g = int(130 + (92 - 130) * ratio)
        b = 246  # Both colors have same blue component
        colors.append(f"rgb({r}, {g}, {b})")

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=counts,
            y=users,
            orientation="h",
            marker={
                "color": colors,
                "line": {"width": 0},
            },

            customdata=percentages,
            hovertemplate="<b>%{y}</b>: %{x:,} msgs (%{customdata:.1f}%)<extra></extra>",
        )
    )

    layout = get_modern_layout(
        title="",  # No title - will be added in HTML
        xaxis_title="Messages",
        yaxis_title="",
        height=50 + 45 * len(users),
        show_legend=False,
    )
    layout["margin"]["l"] = 140
    layout["margin"]["r"] = 168
    layout["yaxis"].update(type="category", automargin=True)
    for user, count, share in zip(users, counts, percentages, strict=True):
        for offset, label in [(82, f"{count:,}"), (152, f"{share:.1f}%")]:
            fig.add_annotation(
                xref="paper", x=1, xshift=offset, xanchor="right", y=user,
                text=label, showarrow=False, font={"size": 14, "color": "#fafafa"},
            )
    layout["bargap"] = 0.3

    fig.update_layout(**layout)

    return fig


def create_message_types_chart(message_type_counts: pl.DataFrame) -> go.Figure:
    """Create a modern donut chart of message type distribution."""
    if len(message_type_counts) == 0:
        return go.Figure()

    # Sort by count descending
    data = message_type_counts.sort("count", descending=True)

    labels = [label.title() for label in data["message_type"].to_list()]
    values = data["count"].to_list()
    total = sum(values)

    # Calculate percentages for conditional display
    percentages = [(v / total * 100) for v in values]

    # Create a vibrant color palette for different message types
    n = len(labels)
    colors = [
        COLORS["blue"],
        COLORS["violet"],
        COLORS["cyan"],
        COLORS["amber"],
        COLORS["green"],
        COLORS["rose"],
    ]
    # Extend color list if needed
    while len(colors) < n:
        colors.extend(ACCENT_COLORS)
    colors = colors[:n]

    # Pull effect for largest slice (emphasis)
    pull = [0.03 if i == 0 else 0 for i in range(n)]

    # Custom text: only show percentage for slices > 5%
    text_labels = [f"{p:.1f}%" if p >= 5 else "" for p in percentages]

    fig = go.Figure()

    fig.add_trace(
        go.Pie(
            labels=labels,
            values=values,
            hole=0.45,  # Slightly smaller donut hole
            pull=pull,
            marker_colors=colors,
            marker_line_color=COLORS["background"],
            marker_line_width=2,
            textposition="inside",
            textinfo="text",
            text=text_labels,
            insidetextorientation="radial",
            textfont={"color": COLORS["text"], "size": 12, "family": "Geist, sans-serif"},
            hovertemplate="<b>%{label}</b>: %{value:,} (%{percent})<extra></extra>",
        )
    )

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor=COLORS["paper"],
        plot_bgcolor=COLORS["background"],
        font={
            "family": "Geist, -apple-system, BlinkMacSystemFont, sans-serif",
            "color": COLORS["text"],
            "size": 12,
        },
        height=400,
        margin={"l": 35, "r": 120, "t": 30, "b": 35},
        showlegend=True,
        legend={
            "bgcolor": "rgba(0,0,0,0)",
            "font": {"color": COLORS["text_muted"], "size": 11},
            "orientation": "v",
            "yanchor": "middle",
            "y": 0.5,
            "xanchor": "left",
            "x": 1.02,
        },
        hoverlabel={
            "bgcolor": COLORS["surface"],
            "bordercolor": COLORS["border"],
            "font": {"color": COLORS["text"], "size": 12},
        },
    )

    return fig


def create_hourly_heatmap(hourly_activity_by_user: pl.DataFrame, max_users: int = 15) -> go.Figure:
    """Create a heatmap showing activity by user and hour."""
    if len(hourly_activity_by_user) == 0:
        return go.Figure()

    # Select top users by total messages
    # Sum across hour columns (all columns except 'name')
    hour_cols = [c for c in hourly_activity_by_user.columns if c != "name"]
    user_totals = hourly_activity_by_user.with_columns(
        pl.sum_horizontal(hour_cols).alias("total")
    ).sort("total", descending=True)

    top_users_df = user_totals.head(max_users)
    top_user_names = top_users_df["name"].to_list()

    # Filter to top users
    data = hourly_activity_by_user.filter(pl.col("name").is_in(top_user_names))

    # Get hour data as numpy array for heatmap
    data_values = data.select(hour_cols).to_numpy()

    # Normalize per user for better visualization
    row_maxes = data_values.max(axis=1, keepdims=True)
    row_maxes[row_maxes == 0] = 1  # Avoid division by zero
    data_normalized = data_values / row_maxes

    # Create customdata with absolute values
    customdata = data_values

    fig = go.Figure()

    fig.add_trace(
        go.Heatmap(
            z=data_normalized,
            x=list(range(24)),
            y=top_user_names,
            colorscale=[
                [0, "#343440"],
                [0.3, "rgba(59, 130, 246, 0.3)"],
                [0.6, "rgba(59, 130, 246, 0.6)"],
                [1, COLORS["violet"]],
            ],
            showscale=False,
            customdata=customdata,
            hovertemplate="<b>%{y}</b> @ %{x}:00: %{customdata} msgs<extra></extra>",
            xgap=3,  # Add gap between cells
            ygap=3,
        )
    )

    # Calculate height to maintain square cells
    # 24 hours * cell_size, where cell_size should match y-axis spacing
    height = max(300, 80 + 30 * len(top_user_names))  # Increased cell height for squares

    layout = get_modern_layout(
        title="Activity by User & Hour",
        xaxis_title="Hour",
        yaxis_title="",
        height=height,
        show_legend=False,
    )
    layout["xaxis"]["tickmode"] = "array"
    layout["xaxis"]["tickvals"] = list(range(0, 24, 3))
    layout["xaxis"]["ticktext"] = ["12am", "3am", "6am", "9am", "12pm", "3pm", "6pm", "9pm"]
    layout["margin"]["l"] = 120

    # Force square cells
    layout["yaxis"]["scaleanchor"] = "x"
    layout["yaxis"]["scaleratio"] = 1

    fig.update_layout(**layout)

    return fig


def create_monthly_chart(messages_by_month: pl.DataFrame) -> go.Figure:
    """Create a bar chart showing messages by month."""
    if len(messages_by_month) == 0:
        return go.Figure()

    months = messages_by_month["month"].to_list()
    values = messages_by_month["count"].to_list()

    total = sum(values) if values else 1
    percentages = [(v / total * 100) for v in values]

    # Create gradient based on values
    max_val = max(values) if values else 1
    colors = [f"rgba(139, 92, 246, {0.4 + 0.6 * (v / max_val)})" for v in values]

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=months,
            y=values,
            marker_color=colors,
            marker_line_width=0,
            customdata=percentages,
            hovertemplate="<b>%{x}</b>: %{y:,} msgs (%{customdata:.1f}%)<extra></extra>",
        )
    )

    layout = get_modern_layout(
        title="Monthly Volume",
        xaxis_title="Month",
        yaxis_title="Messages",
        height=300,
        show_legend=False,
    )
    layout["bargap"] = 0.2

    fig.update_layout(**layout)

    return fig


def create_calendar_heatmap(messages_by_date: pl.DataFrame) -> go.Figure:
    """Create a calendar heatmap showing daily message activity in a calendar grid format.

    Uses pure Plotly with Polars - no pandas or plotly-calplot dependency needed.
    This avoids numpy binary incompatibility issues in Google Colab.
    """

    if len(messages_by_date) == 0:
        # Return empty figure if no data
        fig = go.Figure()
        fig.update_layout(**get_modern_layout(title="", height=290))
        return fig

    # Get dates and counts from the DataFrame
    dates = messages_by_date["date"].to_list()
    counts = messages_by_date["count"].to_list()

    # Create a dict for quick lookup
    date_counts = dict(zip(dates, counts, strict=False))

    # Determine date range
    min_date = min(dates)
    max_date = max(dates)

    # Find the first Sunday on or before min_date (week starts on Sunday for calendar)
    # weekday(): Monday=0, Sunday=6
    days_since_sunday = (min_date.weekday() + 1) % 7
    start_date = min_date - timedelta(days=days_since_sunday)

    # Find the last Saturday on or after max_date
    days_until_saturday = (5 - max_date.weekday()) % 7
    end_date = max_date + timedelta(days=days_until_saturday)

    # Build the calendar grid
    # x = week number, y = day of week (0=Sun, 6=Sat)
    x_weeks = []
    y_days = []
    z_values = []
    hover_texts = []
    actual_dates = []

    current_date = min_date
    week_num = 0

    while current_date <= max_date:
        day_of_week = (current_date.weekday() + 1) % 7  # Convert to Sun=0, Sat=6

        x_weeks.append(week_num)
        y_days.append(day_of_week)

        count = date_counts.get(current_date, 0)
        z_values.append(count)
        actual_dates.append(current_date)

        # Format hover text
        date_str = current_date.strftime("%b %d, %Y")
        hover_texts.append(f"<b>{date_str}</b>: {count:,} msgs")

        # Move to next day
        current_date += timedelta(days=1)
        if day_of_week == 6:  # Saturday, start new week
            week_num += 1

    # Create heatmap
    fig = go.Figure()

    fig.add_trace(
        go.Heatmap(
            x=x_weeks,
            y=y_days,
            z=z_values, zmin=0, zmax=max(counts), hoverongaps=False,
            colorscale=[
                [0, "#343440"],
                [0.1, "rgba(59, 130, 246, 0.2)"],
                [0.3, "rgba(59, 130, 246, 0.5)"],
                [0.6, "rgba(59, 130, 246, 0.8)"],
                [0.8, COLORS["blue"]],
                [1, COLORS["violet"]],
            ],
            showscale=True,
            colorbar={"thickness": 10, "len": 1, "tickfont": {"color": "#e4e4e7"},
                          "tickvals": sorted({round(max(counts)*i/4) for i in range(5)})},
            hovertext=hover_texts,
            hovertemplate="%{hovertext}<extra></extra>",
            xgap=4,
            ygap=4,
        )
    )

    # Generate month labels for x-axis - place labels at the week containing the 15th
    # This provides a more centered and intuitive month label position
    month_ticks = []
    month_labels = []
    seen_months = set()

    current_date = start_date
    week_num = 0

    while current_date <= end_date:
        # Check if this is around mid-month (10th-20th) for better label placement
        month_key = (current_date.year, current_date.month)
        # Only add if this week hasn't been labeled yet
        if (month_key not in seen_months and 10 <= current_date.day <= 20
                and (not month_ticks or month_ticks[-1] != week_num)):
            month_ticks.append(week_num)
            month_labels.append(current_date.strftime("%b"))
            seen_months.add(month_key)

        # Move to next day and track week transitions
        day_of_week = (current_date.weekday() + 1) % 7  # Sun=0
        if day_of_week == 6:  # Saturday = end of week
            week_num += 1
        current_date += timedelta(days=1)

    # Day labels (Sun to Sat, but only show Mon, Wed, Fri for compactness)
    day_labels = ["", "Mon", "", "Wed", "", "Fri", ""]

    fig.update_layout(
        paper_bgcolor=COLORS["paper"],
        plot_bgcolor=COLORS["background"],
        font={
            "family": "Geist, -apple-system, BlinkMacSystemFont, sans-serif",
            "color": COLORS["text"],
            "size": 12,
        },
        title="",
        height=220,
        margin={"l": 50, "r": 20, "t": 30, "b": 40},
        xaxis={
            "tickmode": "array",
            "tickvals": month_ticks,
            "ticktext": month_labels,
            "tickfont": {"color": COLORS["text_secondary"], "size": 10},
            "showgrid": False,
            "zeroline": False,
            "side": "top",
            "constrain": "domain",
        },
        yaxis={
            "tickmode": "array",
            "tickvals": list(range(7)),
            "ticktext": day_labels,
            "tickfont": {"color": COLORS["text_secondary"], "size": 10},
            "showgrid": False,
            "zeroline": False,
            "autorange": "reversed",  # Sun at top, Sat at bottom
            "scaleanchor": "x",
            "scaleratio": 1,
            "constrain": "domain",
        },
        hoverlabel={
            "bgcolor": COLORS["surface"],
            "bordercolor": COLORS["border"],
            "font": {"color": COLORS["text"], "size": 12},
        },
    )

    return fig


def create_emoji_chart(top_emojis: list[tuple[str, int]], max_emojis: int = 10) -> go.Figure:
    """Create a horizontal bar chart of top emojis with colored ranking labels."""
    if len(top_emojis) == 0:
        return go.Figure()

    emojis = [e[0] for e in top_emojis[:max_emojis]]
    counts = [e[1] for e in top_emojis[:max_emojis]]

    # Colors for ranking numbers (matching medal theme + gradient for rest)
    rank_colors_map = {
        1: "#FFD700",  # Gold
        2: "#C0C0C0",  # Silver
        3: "#CD7F32",  # Bronze
        4: "#f43f5e",  # Rose
        5: "#f59e0b",  # Amber
        6: "#22c55e",  # Green
        7: "#06b6d4",  # Cyan
        8: "#8b5cf6",  # Violet
        9: "#ec4899",  # Pink
        10: "#14b8a6",  # Teal
    }

    # Create ranking labels with medals for top 3
    rankings = []
    rank_medals = []
    rank_colors = []
    for i in range(1, len(emojis) + 1):
        if i == 1:
            rank = "1st"
            medal = "🥇"
        elif i == 2:
            rank = "2nd"
            medal = "🥈"
        elif i == 3:
            rank = "3rd"
            medal = "🥉"
        else:
            rank = f"{i}th"
            medal = f"#{i}"
        rankings.append(rank)
        rank_medals.append(medal)
        rank_colors.append(rank_colors_map.get(i, COLORS["text_muted"]))

    # Reverse for horizontal bar (bottom to top = 10th to 1st)
    emojis = emojis[::-1]
    counts = counts[::-1]
    rankings = rankings[::-1]
    rank_medals = rank_medals[::-1]
    rank_colors = rank_colors[::-1]

    # Create gradient based on position (lighter at bottom, brighter at top)
    n = len(emojis)
    colors = [f"rgba(245, 158, 11, {0.4 + 0.6 * (i / max(n - 1, 1))})" for i in range(n)]

    # Create y-axis labels with just emojis (ranks will be added via annotations)
    y_labels = list(range(n))  # Use numeric positions for precise annotation placement

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=counts,
            y=y_labels,
            orientation="h",
            marker_color=colors,
            marker_line_width=0,
            text=[f"{c:,}" for c in counts],
            textposition="outside",
            textfont={"color": COLORS["text_muted"], "size": 11},
            hovertemplate="%{customdata[1]} %{customdata[0]}: %{x:,} uses<extra></extra>",
            customdata=[[rank, emoji] for rank, emoji in zip(rankings, emojis, strict=False)],
        )
    )

    # Add colored annotations for rankings
    annotations = []
    for i, (medal, emoji, color) in enumerate(zip(rank_medals, emojis, rank_colors, strict=False)):
        annotations.append(
            {
                "x": 0,
                "y": i,
                "xref": "paper",
                "yref": "y",
                "text": f"<b>{medal}</b> {emoji}",
                "showarrow": False,
                "font": {"size": 16, "color": color},
                "xanchor": "right",
                "xshift": -10,
            }
        )

    layout = get_modern_layout(
        title="",  # No title - will be added in HTML
        xaxis_title="Count",
        yaxis_title="",
        height=50 + 38 * len(emojis),
        show_legend=False,
    )
    layout["yaxis"]["tickfont"] = {"size": 16}
    layout["yaxis"]["showticklabels"] = False  # Hide numeric y labels
    layout["margin"]["l"] = 90
    layout["margin"]["t"] = 30
    layout["annotations"] = annotations

    fig.update_layout(**layout)

    return fig


def create_user_sparkline(daily_activity: pl.Series, user_name: str, start: date | None = None) -> go.Figure:
    """Create a minimal sparkline chart for user activity over time."""
    # Fill missing dates with 0
    if len(daily_activity) == 0:
        return go.Figure()

    # daily_activity is a polars Series with counts (dates are implicit from date range)
    values = daily_activity.to_list()
    dates = [start + timedelta(days=i) if start else i + 1 for i in range(len(values))]

    # Apply 3-day rolling average for smoothing
    rolling_avg_series = pl.Series(values).rolling_mean(window_size=3, min_samples=1, center=True)
    rolling_avg = rolling_avg_series.fill_null(strategy="forward").fill_null(strategy="backward").to_list()

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=dates,
            y=rolling_avg,
            mode="lines",
            line={
                "color": COLORS["blue"],
                "width": 2,
            },
            fill="tozeroy",
            fillcolor="rgba(59, 130, 246, 0.1)",
            customdata=values,
            hovertemplate=("<b>%{x|%b %d, %Y}</b>" if start else "Day %{x}")
            + " · %{customdata} messages<br>Centered 3-day average %{y:.1f}<extra></extra>",
        )
    )

    # Get start and end for minimal x-axis labels
    start_label = dates[0].strftime("%b %d") if start else "Start"
    end_label = dates[-1].strftime("%b %d") if start else "End"
    min_x = min(dates) if dates else 0
    max_x = max(dates) if dates else 1

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=65,  # Very minimal height like a stock ticker
        margin={"l": 24, "r": 24, "t": 2, "b": 20},
        xaxis={
            "visible": True,
            "showgrid": False,
            "zeroline": False,
            "showticklabels": True,
            "tickmode": "array",
            "tickvals": [min_x, max_x],
            "ticktext": [start_label, end_label],
            "tickfont": {"color": COLORS["text_muted"], "size": 11},
            "side": "bottom",
        },
        yaxis={
            "visible": False,
            "showgrid": False,
            "zeroline": False,
        },
        showlegend=False,
        hovermode="closest",
    )

    return fig


def create_user_hourly_sparkline(hourly_activity: pl.Series, user_name: str) -> go.Figure:
    """Create a minimal bar sparkline chart showing hourly activity pattern (0-23)."""
    if len(hourly_activity) == 0:
        return go.Figure()

    hours = list(range(24))
    values = hourly_activity.to_list()

    # Create gradient-like effect with varying opacity
    max_val = max(values) if max(values) > 0 else 1
    colors = [f"rgba(139, 92, 246, {0.3 + 0.7 * (v / max_val)})" for v in values]

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=hours,
            y=values,
            marker_color=colors,
            marker_line_width=0,
            hovertemplate="<b>%{x}:00</b>: %{y} msgs<extra></extra>",
        )
    )

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=65,
        margin={"l": 24, "r": 24, "t": 2, "b": 20},
        xaxis={
            "visible": True,
            "showgrid": False,
            "zeroline": False,
            "showticklabels": True,
            "tickmode": "array",
            "tickvals": [0, 6, 12, 18, 23],
            "ticktext": ["12am", "6am", "Noon", "6pm", "11pm"],
            "tickfont": {"color": COLORS["text_muted"], "size": 11},
            "side": "bottom",
        },
        yaxis={
            "visible": False,
            "showgrid": False,
            "zeroline": False,
        },
        showlegend=False,
        bargap=0.1,
    )

    return fig


def create_wordcloud_chart(
    word_frequencies: "pl.DataFrame",
    width: int = 1200,
    height: int = 500,
    max_words: int = 150,
    random_seed: int | None = 42,
) -> str:
    """
    Create a word cloud visualization as a base64-encoded PNG.

    Uses the project's dark aesthetic with accent colors.

    Args:
        word_frequencies: pl.DataFrame with columns 'word' and 'count'
        width: Image width in pixels
        height: Image height in pixels
        max_words: Maximum number of words to display
        random_seed: Random seed for reproducible word clouds (default: None)

    Returns:
        Base64-encoded PNG string (data URI format) or empty string if no data
    """
    import base64
    import random
    from io import BytesIO

    from wordcloud import WordCloud

    if word_frequencies is None or len(word_frequencies) == 0:
        return ""

    # Convert DataFrame to dict for wordcloud
    top_words = word_frequencies.head(max_words * 2)  # Get extra for filtering
    freq_dict = dict(zip(top_words["word"].to_list(), top_words["count"].to_list(), strict=True))

    if not freq_dict:
        return ""

    colors = random.Random(random_seed)

    # Accent colors from the theme (matching ACCENT_COLORS)
    wordcloud_colors = [
        "#3b82f6",  # blue
        "#8b5cf6",  # violet
        "#06b6d4",  # cyan
        "#f59e0b",  # amber
        "#22c55e",  # green
        "#f43f5e",  # rose
    ]

    def color_func(word, font_size, position, orientation, random_state=None, **kwargs):
        """Custom color function using theme accent colors."""
        return colors.choice(wordcloud_colors)

    # Create word cloud with dark background
    wc = WordCloud(
        width=width,
        height=height,
        background_color=COLORS["background"],  # #09090b
        color_func=color_func,
        max_words=max_words,
        min_font_size=12,
        max_font_size=120,
        prefer_horizontal=0.97,
        relative_scaling=0.5,
        margin=10,
        mode="RGB",
        random_state=random_seed,  # Pass seed to WordCloud for reproducibility
    )

    # Generate the word cloud
    wc.generate_from_frequencies(freq_dict)

    # Convert to base64 PNG
    buffer = BytesIO()
    wc.to_image().save(buffer, format="PNG", optimize=True)
    buffer.seek(0)
    img_base64 = base64.b64encode(buffer.read()).decode("utf-8")

    return f"data:image/png;base64,{img_base64}"


class ChartCollection:
    """Build each requested figure once. Standalone callers can still request every chart."""

    def __init__(self, analytics: "ChatAnalytics"):
        self.analytics = analytics

    @cached_property
    def top_users(self) -> go.Figure:
        return create_top_users_chart(self.analytics.top_messagers)

    @cached_property
    def messages_by_hour(self) -> go.Figure:
        return create_messages_by_hour_chart(self.analytics.messages_by_hour)

    @cached_property
    def messages_by_weekday(self) -> go.Figure:
        return create_messages_by_weekday_chart(self.analytics.messages_by_weekday)

    @cached_property
    def timeline(self) -> go.Figure:
        return create_timeline_chart(self.analytics.messages_by_date)

    @cached_property
    def message_types(self) -> go.Figure:
        return create_message_types_chart(self.analytics.message_type_counts)

    @cached_property
    def hourly_heatmap(self) -> go.Figure:
        return create_hourly_heatmap(self.analytics.hourly_activity_by_user)

    @cached_property
    def monthly(self) -> go.Figure:
        return create_monthly_chart(self.analytics.messages_by_month)

    @cached_property
    def calendar_heatmap(self) -> go.Figure:
        return create_calendar_heatmap(self.analytics.messages_by_date)

    @cached_property
    def emojis(self) -> go.Figure | None:
        if not self.analytics.top_emojis_overall:
            return None
        return create_emoji_chart(self.analytics.top_emojis_overall)

    @cached_property
    def wordcloud(self) -> str:
        return create_wordcloud_chart(self.analytics.word_frequencies)

    def to_html_dict(
        self, include_plotlyjs_first: bool = True, *, keys: tuple[str, ...] | None = None
    ) -> dict[str, str]:
        """Load Plotly only on the first actual figure, in document order."""
        available = ('top_users','messages_by_hour','messages_by_weekday','timeline','message_types','hourly_heatmap','monthly','calendar_heatmap','emojis','wordcloud')
        charts = {}
        for key in available if keys is None else keys:
            if key not in available:
                raise ValueError(f"Unknown chart: {key}")
            value = getattr(self, key)
            if value is None or (isinstance(value, str) and not value):
                charts[key] = ""
            elif key == "wordcloud":
                charts[key] = (
                    f'<img src="{value}" alt="Word Cloud" '
                    'style="width: 100%; height: auto; border-radius: var(--radius-md);">'
                )
            else:
                charts[key] = chart_to_html(value, include_plotlyjs_first)
                include_plotlyjs_first = False
        return charts
