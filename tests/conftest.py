"""
Pytest configuration and fixtures for WhatsApp Wrapped tests.
"""

import sys
from datetime import timedelta

import pytest

from whatsapp_wrapped.parser import parse_whatsapp_export

# Fix Windows console encoding
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")


@pytest.fixture(scope="session")
def chat_file_path(tmp_path_factory):
    """Run every test on a small, reproducible export, even on a clean clone."""
    from datetime import datetime
    from zipfile import ZipFile

    path = tmp_path_factory.mktemp("exports") / "Example.zip"
    start = datetime(2024, 12, 20, 9)
    lines = ["20/12/2024, 08:00 - Alex: created group Example"]
    for i in range(150):
        when = start + timedelta(days=i, hours=i % 4)
        name = "Alex" if i % 3 else "Sam"
        lines.append(f"{when:%d/%m/%Y, %H:%M} - {name}: Weekend coffee plans ☕")
    with ZipFile(path, "w") as archive:
        archive.writestr("_chat.txt", "\n".join(lines))
    return path


@pytest.fixture(scope="session")
def full_chat_data(chat_file_path):
    """Parse the full WhatsApp chat export (session-scoped for performance)."""
    df, metadata = parse_whatsapp_export(chat_file_path, filter_system=True)
    return df, metadata


@pytest.fixture(scope="session")
def chat_data_3months(full_chat_data):
    """Filter to last 3 months for faster tests."""
    import polars as pl
    df, metadata = full_chat_data
    end_date = df["timestamp"].max()
    start_date = end_date - timedelta(days=90)
    df_filtered = df.filter(pl.col("timestamp") >= start_date)
    return df_filtered, metadata
