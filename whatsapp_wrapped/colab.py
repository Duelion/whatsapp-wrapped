"""Colab controls. Keep notebook-only dependencies out of the local CLI."""

from dataclasses import dataclass
from pathlib import Path
from zipfile import BadZipFile

import polars as pl

from .generator import generate_static_html, safe_filename, write_notebook_report
from .parser import ChatMetadata, parse_whatsapp_export


@dataclass
class Chat:
    messages: pl.DataFrame
    metadata: ChatMetadata
    counts: dict[int, dict[str, int]]

    @classmethod
    def load(cls, path: Path) -> "Chat":
        messages, metadata = parse_whatsapp_export(path)
        if messages.is_empty():
            raise ValueError("No user messages found in this export.")
        groups = messages.group_by(pl.col("timestamp").dt.year().alias("year"), "name").len()
        counts = {}
        for year, name, n in groups.iter_rows():
            counts.setdefault(year, {})[name] = n
        return cls(messages, metadata, dict(sorted(counts.items(), reverse=True)))

    def members(self, year: int, by_count: bool = False) -> list[str]:
        counts = self.counts[year]
        names = sorted(counts)
        return sorted(names, key=counts.get, reverse=True) if by_count else names


def upload_chat() -> Chat | None:
    from google.colab import files

    uploaded = files.upload()
    if len(uploaded) != 1:
        print("Run Step 2 again and choose exactly one ZIP or TXT file.")
        return None
    # Colab already saved the file. Drop the in-memory bytes before parsing.
    path = Path(next(iter(uploaded)))
    del uploaded
    try:
        chat = Chat.load(path)
    except (ValueError, OSError, BadZipFile) as exc:
        print(f"Could not read chat: {exc}. Check the export and repeat Step 2.")
        return None

    info = chat.metadata
    print(f"{info.filename} · {info.total_messages:,} messages · {info.total_members} members")
    for year, counts in chat.counts.items():
        print(f"{year}    {sum(counts.values()):,} messages · {len(counts)} members")
    if any(not name or name.replace(" ", "").isdigit() for name in info.member_names):
        print("Some members have missing names or phone numbers. Review before sharing.")
    print("Run Step 3 to configure your report. To replace the chat, repeat Step 2.")
    return chat


def configure(chat: Chat) -> None:
    import ipywidgets as widgets
    from google.colab import files
    from IPython.display import clear_output, display

    year = widgets.Dropdown(options=list(chat.counts), description="Year")
    order = widgets.Dropdown(
        options=[("Name", False), ("Message count", True)], description="Sort by"
    )
    boxes = {
        name: widgets.Checkbox(value=True, indent=False) for name in chat.metadata.member_names
    }
    members = widgets.Box(
        layout=widgets.Layout(
            display="flex", flex_flow="row wrap", max_height="300px", overflow="auto"
        )
    )
    title = widgets.Text(
        description="Report name", placeholder="Required", style={"description_width": "initial"}
    )
    generate = widgets.Button(description="Generate report", button_style="success")
    select = widgets.Button(description="Select all")
    clear = widgets.Button(description="Clear")
    output = widgets.Output()
    downloads = widgets.VBox()

    def refresh(change=None):
        names = chat.members(year.value, order.value)
        for name in names:
            boxes[name].description = f"{name or '(unnamed)'} ({chat.counts[year.value][name]:,})"
        members.children = tuple(boxes[name] for name in names)

    def toggle(button):
        for box in members.children:
            box.value = button is select

    def download_button(label, path):
        button = widgets.Button(description=label, layout=widgets.Layout(width="auto"))
        button.on_click(lambda _: files.download(str(path)))
        return button

    def render(_):
        with output:
            clear_output(wait=True)
            selected = [name for name in chat.members(year.value) if boxes[name].value]
            name = title.value.strip()
            if not name or not selected:
                print("Enter a report name and select at least one member for this year.")
                return
            generate.disabled = True
            downloads.children = ()
            try:
                stem = safe_filename(" ".join(name.split()))
                desktop = Path("/content") / f"{stem} - Wrapped Report.html"
                mobile = desktop.with_name(f"{stem} - Wrapped Report (Static).html")
                print(f"Generating {year.value} for {len(selected)} members…")
                info = write_notebook_report(
                    chat.messages, chat.metadata.filename, year.value, selected, name, desktop
                )
                print(f"{info.total_messages:,} messages · {info.total_members} members")
                print(f"Desktop: {desktop}")
                downloads.children = (
                    download_button("Download interactive HTML (desktop)", desktop),
                )
                print("Converting to static HTML…")
                generate_static_html(desktop, mobile, quiet=True)
                print(f"Mobile: {mobile}")
                downloads.children = (
                    download_button("Download static HTML (mobile)", mobile),
                    *downloads.children,
                )
            except Exception as exc:
                print(f"Generation stopped: {exc}")
            finally:
                generate.disabled = False

    year.observe(refresh, names="value")
    order.observe(refresh, names="value")
    select.on_click(toggle)
    clear.on_click(toggle)
    generate.on_click(render)
    refresh()
    display(
        widgets.VBox(
            [
                widgets.HTML("<b>Configure your report</b> · Choose a year and members"),
                year,
                order,
                widgets.HBox([select, clear]),
                members,
                title,
                generate,
                output,
                downloads,
                widgets.HTML(
                    "If downloads fail, open the Files sidebar and download the paths shown above."
                ),
            ]
        )
    )
