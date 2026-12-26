"""
WhatsApp Wrapped Report Generator

Main entry point for generating interactive and static HTML reports from WhatsApp chat exports.
"""

import argparse
import re
import sys
from pathlib import Path

import polars as pl

from .analytics import analyze_chat
from .parser import ChatMetadata, get_chat_metadata, parse_whatsapp_export
from .report import ReportData, prepare_report, render_report
from .report import get_template_dir as get_template_dir
from .static import generate_static_html


def _generate_report_data(
    chat_file: str | Path,
    year_filter: int | None = None,
    min_messages: int = 2,
    quiet: bool = False,
) -> ReportData:
    """
    Parse chat and generate all analytics, charts, and template data.

    Returns:
        ReportData object containing all report generation data
    """
    chat_file = Path(chat_file)

    if not quiet:
        print(f"[*] Loading chat file: {chat_file.name}")

    # Parse the chat
    df, metadata = parse_whatsapp_export(
        chat_file,
        filter_system=True,
        min_messages=min_messages,
        year_filter=year_filter,
    )

    if not quiet:
        print(f"[+] Parsed {len(df)} messages from {metadata.total_members} members")

    return build_report_data(df, metadata, quiet=quiet)


def build_report_data(df: pl.DataFrame, metadata: ChatMetadata, *, quiet: bool = False) -> ReportData:
    """Prepare charts and statistics for an already filtered chat."""
    if df.is_empty():
        raise ValueError("No messages match the selected year, members or minimum message count.")

    # Run analytics
    if not quiet:
        print("[*] Running analytics...")
    analytics = analyze_chat(df)

    return prepare_report(analytics, metadata, quiet=quiet)


def generate_html_report(
    chat_file: str | Path,
    output_path: str | Path | None = None,
    year_filter: int | None = None,
    min_messages: int = 2,
    report_name: str | None = None,
    quiet: bool = False,
) -> Path:
    """
    Generate an HTML report from a WhatsApp chat export.

    Args:
        chat_file: Path to the WhatsApp export (.zip or .txt)
        output_path: Path for the output HTML file (optional)
        year_filter: Filter messages to a specific year (optional)
        min_messages: Minimum messages per user to include
        report_name: Custom name for the report file (optional, defaults to chat filename)
        quiet: Suppress progress messages

    Returns:
        Path to the generated HTML file
    """
    chat_file = Path(chat_file)

    # Generate all report data
    report_data = _generate_report_data(chat_file, year_filter, min_messages, quiet)

    # Determine output path
    if output_path is None:
        stem = _report_stem(chat_file, report_name)
        output_path = Path.cwd() / f"{stem}_report.html"
    else:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

    return _write_report(report_data, output_path, report_name, False, quiet)


def _report_stem(chat_file: Path, report_name: str | None) -> str:
    return safe_filename(report_name or chat_file.stem).replace(" ", "_")


def safe_filename(name: str) -> str:
    """Keep a display title from changing the requested output directory."""
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", name).strip(" .") or "report"


def _write_report(
    data: ReportData,
    path: Path,
    title: str | None,
    fixed_layout: bool,
    quiet: bool,
    date_format: str = "%B %d, %Y at %I:%M %p",
) -> Path:
    html = render_report(
        data, fixed_layout=fixed_layout, quiet=quiet, report_title=title, date_format=date_format
    )
    path.write_text(html, encoding="utf-8")
    if not quiet:
        print(f"[+] HTML report saved: {path}")
    return path


def write_notebook_report(
    messages: pl.DataFrame, filename: str, year: int, members: list[str], title: str, path: Path
) -> ChatMetadata:
    """Use the notebook's existing layout and date format with the shared renderer."""
    selected = messages.filter(
        (pl.col("timestamp").dt.year() == year) & pl.col("name").is_in(members)
    )
    metadata = get_chat_metadata(selected, filename)
    data = build_report_data(selected, metadata, quiet=True)
    _write_report(data, path, title, True, True, date_format="%Y-%m-%d %H:%M")
    return metadata


def generate_full_report(
    chat_file: str | Path,
    output_dir: str | Path | None = None,
    year_filter: int | None = None,
    min_messages: int = 2,
    report_name: str | None = None,
    generate_static: bool = False,
    fixed_layout: bool = False,
    quiet: bool = False,
) -> tuple[Path, Path | None]:
    """
    Generate HTML and optionally static reports from a WhatsApp chat export.

    Args:
        chat_file: Path to the WhatsApp export (.zip or .txt)
        output_dir: Output directory or explicit HTML path (default: current directory)
        year_filter: Filter messages to a specific year (optional)
        min_messages: Minimum messages per user to include
        report_name: Custom name for the report file (optional, defaults to chat filename)
        generate_static: Whether to also generate static HTML (no JavaScript)
        fixed_layout: Force desktop layout on all devices
        quiet: Suppress progress messages

    Returns:
        Tuple of (html_path, static_path or None)
    """
    chat_file = Path(chat_file)

    # Generate all report data
    report_data = _generate_report_data(chat_file, year_filter, min_messages, quiet)

    destination = Path(output_dir) if output_dir is not None else Path.cwd()
    if not destination.is_dir() and destination.suffix.lower() in {".html", ".htm"}:
        html_path = destination
    else:
        html_path = destination / f"{_report_stem(chat_file, report_name)}_report.html"
    html_path.parent.mkdir(parents=True, exist_ok=True)
    static_path = html_path.with_name(f"{html_path.stem}_static.html") if generate_static else None

    _write_report(report_data, html_path, report_name, fixed_layout, quiet)
    del report_data

    # Generate static HTML if requested
    if generate_static and static_path:
        try:
            generate_static_html(html_path, static_path, quiet=quiet)
        except ImportError:
            if not quiet:
                print("[!] Skipping static HTML generation (Playwright not available)")
                print("[!] Install with: uv pip install playwright && uv run playwright install webkit")
            static_path = None
        except Exception as e:
            if not quiet:
                print(f"[!] Static HTML generation failed: {e}")
            static_path = None

    return html_path, static_path


def main():
    """Command-line interface for the report generator."""
    from . import __version__

    parser = argparse.ArgumentParser(
        description="Generate WhatsApp Wrapped reports",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  whatsapp-wrapped chat.zip
  whatsapp-wrapped chat.txt --output reports/
  whatsapp-wrapped chat.zip --static --year 2024
  whatsapp-wrapped chat.zip --name "My Group 2024" --year 2024
  whatsapp-wrapped chat.zip --quiet
        """,
    )

    parser.add_argument(
        "chat_file",
        help="Path to WhatsApp chat export (.zip or .txt)",
    )

    parser.add_argument(
        "-o",
        "--output",
        help="Output directory or file path (default: current directory)",
        default=None,
    )

    parser.add_argument(
        "--static",
        action="store_true",
        help="Generate static HTML with pre-rendered charts (no JavaScript required)",
    )

    parser.add_argument(
        "--year",
        type=int,
        help="Filter messages to a specific year",
        default=None,
    )

    parser.add_argument(
        "--min-messages",
        type=int,
        help="Minimum messages per user to include (default: 2)",
        default=2,
    )

    parser.add_argument(
        "--name",
        help="Custom name for the report file AND the main title displayed in the report (default: chat filename)",
        default=None,
    )

    parser.add_argument(
        "--fixed-layout",
        action="store_true",
        help="Force desktop layout on all devices (no responsive scaling)",
    )

    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Suppress progress messages",
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"whatsapp-wrapped {__version__}",
        help="Show version number and exit",
    )

    args = parser.parse_args()

    if args.min_messages < 1:
        parser.error("--min-messages must be at least 1")

    # Check if chat file exists
    chat_file = Path(args.chat_file)
    if not chat_file.exists():
        print(f"[!] Error: Chat file not found: {chat_file}")
        sys.exit(1)

    if not args.quiet:
        print()
        print("=" * 60)
        print("  WHATSAPP WRAPPED - REPORT GENERATOR")
        print("=" * 60)
        print()

    try:
        html_path, static_path = generate_full_report(
            chat_file=chat_file,
            output_dir=args.output,
            year_filter=args.year,
            min_messages=args.min_messages,
            report_name=args.name,
            generate_static=args.static,
            fixed_layout=args.fixed_layout,
            quiet=args.quiet,
        )

        if args.static and static_path is None:
            print(
                f"Static report failed. Only {html_path} was generated. "
                "Any existing static file is from a previous run.",
                file=sys.stderr,
            )
            sys.exit(1)

        if not args.quiet:
            print()
            print("=" * 60)
            print("  GENERATION COMPLETE")
            print("=" * 60)
            print()
            print(f"  HTML: {html_path}")
            if static_path:
                print(f"  Static HTML: {static_path}")
            print()

    except Exception as e:
        print(f"\n[!] Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
