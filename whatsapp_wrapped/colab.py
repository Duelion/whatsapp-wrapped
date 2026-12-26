"""Colab controls. Keep notebook-only dependencies out of the local CLI."""

import re
from dataclasses import dataclass
from pathlib import Path

import polars as pl

from .parser import (
    ChatMetadata,
    filter_bot_users,
    filter_system_messages,
    get_chat_metadata,
    load_chat_file,
    parse_chat,
)


def default_title(filename: str, year: int) -> str:
    """Suggest a short display name without export prefixes or extensions."""
    name = re.sub(r"\.(zip|txt)$", "", filename, flags=re.I)
    name = re.sub(r"^(?:\d+-)?whatsapp[ _-]+chat[ _-]+(?:with[ _-]+)?", "", name, flags=re.I)
    # Colab duplicate suffixes and numbered WhatsApp attachment copies.
    name = re.sub(r"\s*\(\d+\)$", "", name)
    if re.match(r"^\d+-WhatsApp-Chat-", filename, re.I):
        name = re.sub(r"-\d{1,2}$", "", name)
    name = re.sub(r"[_-]+", " ", name).strip()
    if name.lower() in ("", "chat", "whatsapp chat"):
        name = "Group chat"
    return f"{name[:70]} {year}"


def summary(messages: int, members: int) -> str:
    return (
        f"{messages:,} message{'s' if messages != 1 else ''} · "
        f"{members} member{'s' if members != 1 else ''}"
    )


@dataclass
class Chat:
    messages: pl.DataFrame
    metadata: ChatMetadata
    counts: dict[int, dict[str, int]]

    quality: dict[int, dict]

    @classmethod
    def load(cls, path: Path) -> "Chat":
        raw = parse_chat(load_chat_file(path))
        messages = filter_bot_users(filter_system_messages(raw))
        metadata = get_chat_metadata(messages, path.name)
        if messages.is_empty():
            raise ValueError("No user messages found in this export.")
        groups = messages.group_by(pl.col("timestamp").dt.year().alias("year"), "name").len()
        counts = {}
        for year, name, n in groups.iter_rows():
            counts.setdefault(year, {})[name] = n
        yearly = raw.group_by(pl.col("timestamp").dt.year().alias("year")).agg(
            pl.len().alias("records"), pl.col("is_empty").sum().alias("empty")
        )
        dates = messages.group_by(pl.col("timestamp").dt.year().alias("year")).agg(
            pl.col("timestamp").min().dt.date().cast(pl.String).alias("start"),
            pl.col("timestamp").max().dt.date().cast(pl.String).alias("end"),
        )
        quality = {row["year"]: row for row in dates.join(yearly, on="year").to_dicts()}
        return cls(messages, metadata, dict(sorted(counts.items(), reverse=True)), quality)

    def members(self, year: int, by_count: bool = False) -> list[str]:
        counts = self.counts[year]
        names = sorted(counts)
        return sorted(names, key=counts.get, reverse=True) if by_count else names

    def selection(
        self, year: int, aliases: dict[str, str], anonymous: bool = False
    ) -> pl.DataFrame:
        """Apply the display-name mapping only to a new selection."""
        if not aliases or not set(aliases) <= self.counts[year].keys():
            raise ValueError("Choose members from the current year.")
        labels = {name: (alias.strip() or name) for name, alias in aliases.items()}
        if anonymous:
            ids = {
                label: f"Member {i:02}" for i, label in enumerate(sorted(set(labels.values())), 1)
            }
            labels = {name: ids[label] for name, label in labels.items()}
        return (
            self.messages.lazy()
            .filter((pl.col("timestamp").dt.year() == year) & pl.col("name").is_in(list(labels)))
            .with_columns(pl.col("name").replace_strict(labels).alias("name"))
            .drop("name_original")
            .collect()
        )
