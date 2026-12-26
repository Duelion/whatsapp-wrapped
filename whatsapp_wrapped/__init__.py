"""
WhatsApp Wrapped - A visualization project for WhatsApp group chats

Generate beautiful terminal-aesthetic reports from WhatsApp chat exports.
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("whatsapp-wrapped")
except PackageNotFoundError:
    __version__ = "uninstalled"

# Keep parsing and notebook startup independent of the chart stack.
_EXPORTS = {
    "parser": ("ChatMetadata", "parse_whatsapp_export"),
    "analytics": ("ChatAnalytics", "UserStats", "analyze_chat"),
    "charts": ("ChartCollection",),
    "generator": ("generate_full_report", "generate_html_report"),
    "report": ("ReportData", "prepare_report", "render_report"),
}
__all__ = [item for names in _EXPORTS.values() for item in names]


def __getattr__(name):
    from importlib import import_module

    for module, names in _EXPORTS.items():
        if name in names:
            value = getattr(import_module(f".{module}", __name__), name)
            globals()[name] = value
            return value
    raise AttributeError(name)
