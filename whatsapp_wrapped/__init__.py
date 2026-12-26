"""
WhatsApp Wrapped - A visualization project for WhatsApp group chats

Generate beautiful terminal-aesthetic reports from WhatsApp chat exports.
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("whatsapp-wrapped")
except PackageNotFoundError:
    __version__ = "uninstalled"

from .analytics import ChatAnalytics, UserStats, analyze_chat
from .charts import ChartCollection
from .generator import generate_full_report, generate_html_report
from .parser import ChatMetadata, parse_whatsapp_export
from .report import ReportData, prepare_report, render_report

__all__ = [
    "ReportData",
    "prepare_report",
    "render_report",
    "parse_whatsapp_export",
    "ChatMetadata",
    "analyze_chat",
    "ChatAnalytics",
    "UserStats",
    "ChartCollection",
    "generate_html_report",
    "generate_full_report",
]
