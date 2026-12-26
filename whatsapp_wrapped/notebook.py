"""One Colab session. Only files created by this app can be removed by it."""

import base64
import tempfile
from pathlib import Path
from time import perf_counter
from zipfile import ZIP_DEFLATED, ZipFile

from .colab import Chat, default_title

LIMIT = 256 * 1024**2
CHUNK = 768 * 1024


class Session:
    def __init__(self, root: Path, revision: str, setup: float, webkit):
        self.root = root
        self.revision = revision
        self.setup = setup
        self.webkit = webkit
        self.workspace = tempfile.TemporaryDirectory(prefix="wrapped-", dir=root)
        self.folder = Path(self.workspace.name)
        self.chat = self.input = self.pending = self.key = self.stats = None
        self.outputs = {}
        self.times = {}

    def options(self):
        # Explicit selection only. Never accept arbitrary runtime paths from the client.
        self.existing = sorted(
            p
            for p in self.root.iterdir()
            if p.is_file()
            and not p.is_symlink()
            and p.suffix.lower() in {".zip", ".txt"}
            and not p.name.endswith(" - Reports.zip")
        )
        return {
            "existing": [p.name for p in self.existing],
            "revision": self.revision,
            "setup": round(self.setup, 2),
            "browser": self.webkit.snapshot(),
        }

    def start(self, name, size):
        if Path(name).suffix.lower() not in {".txt", ".zip"} or not 0 < size <= LIMIT:
            raise ValueError("Select one ZIP or TXT up to 256 MiB. Export without media.")
        self.cancel()
        self.pending = self.folder / ("upload" + Path(name).suffix.lower())
        self.pending.write_bytes(b"")
        self.expected = size
        self.label = Path(name).name

    def cancel(self):
        if self.pending:
            self.pending.unlink(missing_ok=True)
            self.pending = None

    def append(self, offset, data):
        block = base64.b64decode(data, validate=True)
        if (
            not self.pending
            or self.pending.stat().st_size != offset
            or len(block) > CHUNK
            or offset + len(block) > self.expected
        ):
            raise ValueError("Upload interrupted. Choose the file again.")
        with self.pending.open("ab") as f:
            f.write(block)

    def load(self, index=None):
        t = perf_counter()
        if index is None:
            if not self.pending or self.pending.stat().st_size != self.expected:
                raise ValueError("Upload incomplete. Choose the file again.")
            path, label = self.pending, self.label
        else:
            path = self.existing[index]
            label = path.name
        if path.is_symlink() or path.stat().st_size > LIMIT:
            raise ValueError("Choose a ZIP or TXT export without media, up to 256 MiB.")
        try:
            chat = Chat.load(path)
        except Exception as exc:
            self.cancel()
            raise ValueError(
                "No readable messages. Choose the original WhatsApp ZIP or chat TXT."
            ) from exc
        self.delete_reports()
        if self.input:
            self.input.unlink(missing_ok=True)
            self.input = None
        if index is None:
            self.input = path.replace(self.folder / ("chat" + path.suffix))
            self.pending = None
        self.chat = chat
        self.times = {"Import": round(perf_counter() - t, 3)}
        return {
            "filename": label,
            "owned": self.input is not None,
            "times": self.times,
            "years": [
                dict(
                    **chat.quality[y],
                    title=default_title(label, y),
                    members=[[n, counts[n]] for n in chat.members(y, True)],
                )
                for y, counts in chat.counts.items()
            ],
        }

    def delete_reports(self):
        self.outputs.clear()
        self.key = self.stats = None
        for f in self.folder.iterdir():
            if f.suffix in {".html", ".jpg"} or f.name == "reports.zip":
                f.unlink(missing_ok=True)
        self.times = {k: v for k, v in self.times.items() if k == "Import"}

    def clear(self):
        self.delete_reports()
        self.cancel()
        if self.input:
            self.input.unlink(missing_ok=True)
        self.chat = self.input = None
        self.times.clear()
        return self.options()

    def analyze(self, year, selected, title, anonymous, ignored_words=""):
        t = perf_counter()
        from .analytics import analyze_chat
        from .parser import get_chat_metadata

        if not self.chat:
            raise ValueError("Import a chat first.")
        title = title.strip()[:90] or f"Chat {year}"
        members = self.chat.members(year, True)
        mapping = {members[i]: alias[:80] for i, alias in selected}
        key = (year, tuple(sorted(mapping.items())), title, anonymous, ignored_words)
        if key == self.key and "desktop" in self.outputs:
            return {"cached": True, "static": "static" in self.outputs}
        self.delete_reports()
        rows = self.chat.selection(year, mapping, anonymous)
        self.title = title
        self.metadata = get_chat_metadata(rows, title)
        self.stats = analyze_chat(rows)
        if anonymous or ignored_words.strip():
            import polars as pl

            from .text import word_tokens

            exclusions = [ignored_words]
            if anonymous:
                exclusions.extend(members)
                exclusions.extend(mapping.values())
                exclusions.extend(self.chat.messages["name_original"].unique().to_list())
            tokens = pl.select(word_tokens(pl.lit(exclusions).explode())).to_series().explode()
            self.stats.word_frequencies = self.stats.word_frequencies.filter(
                ~pl.col("word").is_in(tokens.drop_nulls().unique().to_list())
            )
        self.key = key
        self.times["Analysis"] = round(perf_counter() - t, 3)
        return {"cached": False}

    def desktop(self):
        t = perf_counter()
        from .generator import _write_report, safe_filename
        from .report import prepare_report

        if not self.stats:
            raise ValueError("Select your members again.")
        data = prepare_report(self.stats, self.metadata, quiet=True)
        self.stem = safe_filename(self.title)[:60]
        path = self.folder / f"{self.stem} - Wrapped Report.html"
        _write_report(data, path, self.title, True, True, date_format="%Y-%m-%d %H:%M")
        self.outputs["desktop"] = path
        self.times["Interactive"] = round(perf_counter() - t, 3)

    def static(self):
        from .static import generate_static_html

        t = perf_counter()
        target = self.folder / f"{self.stem} - Wrapped Report (Static).html"
        preview = self.folder / "preview.jpg"
        generate_static_html(self.outputs["desktop"], target, quiet=True, preview=preview)
        self.outputs["static"] = target
        self.times["Static + preview"] = round(perf_counter() - t, 3)

    def result(self):
        a = self.stats
        if "desktop" not in self.outputs:
            raise ValueError("Generate a report first.")
        if "static" in self.outputs and "zip" not in self.outputs:
            with ZipFile(self.folder / "reports.zip", "w", ZIP_DEFLATED) as z:
                for p in self.outputs.values():
                    z.write(p, p.name)
            self.outputs["zip"] = self.folder / "reports.zip"
        preview = self.folder / "preview.jpg"
        return {
            "title": self.title,
            "messages": a.total_messages,
            "people": a.total_members,
            "words": a.total_words,
            "daily": a.messages_per_day,
            "media": a.total_attachments,
            "emojis": sum(u.emoji_count for u in a.user_stats),
            "preview": base64.b64encode(preview.read_bytes()).decode() if preview.exists() else "",
            "files": {
                k: {
                    "name": p.name if k != "zip" else self.stem + " - Reports.zip",
                    "size": p.stat().st_size,
                }
                for k, p in self.outputs.items()
            },
            "times": self.times,
        }

    def read(self, key, offset):
        with self.outputs[key].open("rb") as f:
            f.seek(offset)
            return {"data": base64.b64encode(f.read(CHUNK)).decode()}

    def dispatch(self, action, *args):
        if action == "browser":
            return self.webkit.snapshot()
        if action not in {
            "options",
            "start",
            "append",
            "cancel",
            "load",
            "clear",
            "analyze",
            "desktop",
            "static",
            "result",
            "read",
            "delete_reports",
        }:
            raise ValueError("Unknown action.")
        return getattr(self, action)(*args)


def launch(revision, setup, webkit):
    """Register a fresh, narrowly scoped callback for this notebook output."""
    from google.colab import output
    from IPython.display import HTML, JSON, display

    session = Session(Path("/content"), revision, setup, webkit)

    def invoke(action, *args):
        try:
            return JSON({"value": session.dispatch(action, *args)})
        except Exception as exc:
            # No exception payloads or raw chat text in the notebook output.
            message = (
                str(exc)
                if isinstance(exc, ValueError) and action in {"start", "load", "append"}
                else "Could not finish this step. Retry or restart the runtime."
            )
            return JSON({"error": message, "kind": type(exc).__name__})

    output.register_callback("wrapped.run", invoke)
    template = Path(__file__).with_name("templates") / "notebook.html"
    display(HTML(template.read_text(encoding="utf8")))
    return session
