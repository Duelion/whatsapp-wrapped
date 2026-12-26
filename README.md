<p align="center">
  <img src=".github/assets/ws_logo.png" alt="WhatsApp Wrapped Logo" width="700">
</p>

<p align="center">
  <strong>Turn a WhatsApp export into a year in review for your group.</strong>
</p>

<p align="center">
  <a href="https://github.com/Duelion/whatsapp-wrapped/stargazers"><img src="https://img.shields.io/github/stars/Duelion/whatsapp-wrapped?style=flat-square&color=yellow" alt="Stars"></a>
  <a href="https://github.com/Duelion/whatsapp-wrapped/blob/main/LICENSE"><img src="https://img.shields.io/github/license/Duelion/whatsapp-wrapped?style=flat-square" alt="License"></a>
  <img src="https://img.shields.io/badge/python-3.10+-blue?style=flat-square&logo=python&logoColor=white" alt="Python">
</p>

<p align="center">
  <a href="https://duelion.github.io/whatsapp-wrapped/sample_report.html">
    <img src="https://img.shields.io/badge/🔍_View_Live_Sample_Report-4CAF50?style=for-the-badge&logoColor=white" alt="View Sample Report">
  </a>
  <br>
  <a href="https://github.com/Duelion/whatsapp-wrapped/raw/main/sample_report.html">Download the sample HTML</a>
</p>

---

<p align="center">
  <img src=".github/assets/hero_image.png" alt="WhatsApp Wrapped Preview" width="700">
</p>

---

## What’s new in 1.1.0

- **One Colab cell** takes you from import to download, with setup progress, date coverage and excluded-record counts.
- **Offline reports** include participant highlights, sticker counts, award definitions and a timeline that shows quiet days.
- **Custom word filters** let you remove names and nicknames from the cloud and top words list. Accented and unaccented spellings count together.
- **Clearer rankings** show each member’s message count and share of the conversation. The longest exchange and the busiest session are measured separately.

## Quick start

Choose [Google Colab](https://colab.research.google.com/github/Duelion/whatsapp-wrapped/blob/main/whatsapp_wrapped.ipynb) to run in a browser, or [run locally](#run-locally) to keep the export on your computer. Both routes produce offline HTML reports.

In WhatsApp, open the chat, choose **Export chat** and select **Without media**. Keep the original ZIP or TXT file. The report counts attachment markers, so you do not need to upload photos, videos or audio.

### Google Colab

<p align="center">
  <a href="https://colab.research.google.com/github/Duelion/whatsapp-wrapped/blob/main/whatsapp_wrapped.ipynb">
    <img src="https://img.shields.io/badge/Open_in-Google_Colab-F9AB00?style=for-the-badge&logo=googlecolab&logoColor=white" alt="Open in Colab">
  </a>
</p>

1. Press **▶ Start WhatsApp Wrapped** once. Allow about two minutes on a fresh runtime. You can import your chat while the browser for static reports installs.
2. Choose a ZIP or TXT file up to 256 MiB. If the picker does not open, upload it in Colab’s **Files** sidebar, click **Refresh runtime files** and select the export.
3. Choose a year and review **Data checks** for the date range and excluded records. Select participants, set a minimum message count or edit names. Give two entries the same display name to combine them.
4. Optionally enter names or other words under **Words to ignore**. Separate them with commas or new lines. The cloud and top words list combine `miércoles` and `miercoles`, while `ñ` stays distinct from `n`. These filters leave word totals unchanged.
5. Select **Generate my Wrapped**. Wait for **Generating static report** to finish. The interactive and static downloads appear together, with a ZIP containing both. Use **Change settings** to try different filters without uploading again.

If Colab disconnects, click **Reconnect** and retry the last step. If the runtime restarted, run the start cell again and select your export. If WebKit fails, download the interactive report or use **Retry static report**.

### Reading the reports

| File | What to expect |
| ---| ---|
| Interactive HTML | Explore dates and counts by hovering over charts. Plotly is included, so charts work offline with JavaScript enabled. |
| Static HTML | Pre-rendered charts work without JavaScript. On a phone, zoom and pan around the same desktop layout. |

Use the section links to jump between highlights, vocabulary, rankings, participant profiles and activity. Stickers appear alongside other attachments. The timeline includes quiet days and a trailing seven-day average. The longest conversation is ranked by elapsed time. A gap of more than 30 minutes starts a new session.

See [metric definitions and the Python API](ANALYSIS.md) and [supported export formats](SUPPORTED_FORMATS.md).

## Run locally

Install [uv](https://docs.astral.sh/uv/), then run the following commands with your export path. The locked environment uses Python 3.12.

```bash
git clone https://github.com/Duelion/whatsapp-wrapped.git
cd whatsapp-wrapped
uv run --locked whatsapp-wrapped "chat.zip" --year 2026 --name "Group 2026" --output reports/
```

To generate **both reports** with the same fixed layout as Colab, install WebKit once and enable the static extra.

```bash
uv run --locked --extra static playwright install webkit
uv run --locked --extra static whatsapp-wrapped "chat.zip" --year 2026 --min-messages 1 --fixed-layout --static --output reports/
```

On Linux, use `playwright install --with-deps webkit` in the first command if system libraries are missing. An explicit path such as `--output review.html` produces `review.html` and, with `--static`, `review_static.html`. A failed static export returns a nonzero exit status and keeps the interactive file. Omit `--year` to include the full export. The CLI defaults to two messages per participant. Use `--min-messages 1` to include everyone, `--quiet` to suppress progress or `--help` for all options.

## Privacy

Colab sends the export to a Google-hosted runtime. Download reports before disconnecting. **Clear session** removes files created by the notebook. Files uploaded separately through the Files sidebar remain in the runtime. Avoid saving copies of the notebook with private output.

Reports can reveal names, words and activity patterns. **Hide participant names** replaces display names and filters known name tokens from the cloud. Check the title, nicknames and remaining words before sharing. Keep exports and personal reports out of Git.

## Development

Use the [development notebook](https://colab.research.google.com/github/Duelion/whatsapp-wrapped/blob/dev/whatsapp_wrapped.ipynb) to test unreleased changes. Check **Diagnostics & timings** for the branch, revision and elapsed times. Restart the runtime when switching revisions.

```bash
uv run --locked pytest
uv run --locked ruff check whatsapp_wrapped tests
```

Tests use synthetic chats. No personal exports are required.

---

<p align="center">
  <a href="https://buymeacoffee.com/duelion">
    <img src="https://cdn.buymeacoffee.com/buttons/v2/default-red.png" alt="Buy Me A Coffee" width="150">
  </a>
</p>

<p align="center">
  <a href="https://github.com/Duelion/whatsapp-wrapped/issues">Report Bug</a> · 
  <a href="https://github.com/Duelion/whatsapp-wrapped/issues">Request Feature</a> · 
  <a href="https://github.com/Duelion/whatsapp-wrapped">⭐ Star this project</a>
</p>

<p align="center">
  Made with ❤️ for WhatsApp users who love data
</p>
