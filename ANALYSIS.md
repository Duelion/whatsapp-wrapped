# Chat analysis and report generation

The CLI and Colab use the same analysis and rendering code. When changing a layout, reuse the analysis result to avoid reading the chat again.

```python
from whatsapp_wrapped import analyze_chat, parse_whatsapp_export, prepare_report, render_report

messages, metadata = parse_whatsapp_export("chat.zip", year_filter=2026)
analytics = analyze_chat(messages)
view = prepare_report(analytics, metadata)
desktop = render_report(view, report_title="Our group")
fixed = render_report(view, report_title="Our group", fixed_layout=True)
```

If you filter the DataFrame yourself, obtain matching metadata with `get_chat_metadata` from `whatsapp_wrapped.parser` before preparing the view. Colab does this after applying the selected year and members. The CLI defaults to two messages per member. The notebook includes everyone active in the chosen year until you change the selection.

## Where to make changes

| Module | Responsibility |
| --- | --- |
| `parser.py` | Read exports, parse records, identify events, classify messages and filter the selection. |
| `content.py` | Separate raw messages, attachments, authored captions and links. |
| `text.py` | Share tokenization, emoji matching and word cloud filtering. |
| `analytics.py` | Compute group and member metrics. No template or chart dependency. |
| `charts.py` | Build individual Plotly figures or the word cloud on demand. |
| `report.py` | Prepare chart HTML, sparklines and badges, then render the Jinja template. |
| `generator.py` | Coordinate file paths, CLI options and notebook inputs. |
| `static.py` | Render Plotly with the installed JavaScript bundle in WebKit and save the resulting SVGs without scripts. |

Keep `REPORT_CHARTS` in document order. The first Plotly figure loads the interactive library. The template explicitly marks chart fragments as safe HTML. Titles and other ordinary text are escaped. New layouts can reuse `ChatAnalytics` and choose their own charts without changing the parser.

## Metric definitions

- **Message selection.** Authorless records, recognized direction-marked group notices, encryption announcements and known bot accounts are excluded by default. Sender-prefixed notices such as pins, admin changes, missed calls and deletion placeholders are flagged before counting members or applying thresholds. Filter by event text and export markers, never by group or sender names. Detection is heuristic and varies by locale. Empty records, including likely album headers, are excluded before counting participants. Identical attachments are retained. Use `filter_system=False` to inspect `is_empty` and `is_system` separately.
- **Attachments.** Keep the original message, authored content, attachment type, poll flag and link count separately. Each message gets one primary type for the chart. Attachment type takes precedence over links. Locations are separate. Link counts include URLs in captions and multiple URLs in one message.
- **Days.** Count calendar dates from the first selected message through the last, including both endpoints. The daily average includes inactive dates. The quietest day considers only dates with messages.
- **Activity.** A streak is a run of dates with messages. Silence counts whole inactive dates between active dates. Consecutive active dates have zero intervening days.
- **Words.** Count runs of letters or numbers, allowing internal hyphens and apostrophes. Exclude protocol and www URLs, common bare domains (the suffix list lives in content.py), complete email addresses, formatted WhatsApp mentions, handles, emoji, document metadata and media placeholders. Link captions and poll questions and choices count. English export labels, poll vote totals and marked edit suffixes are stripped for text metrics. The member average divides by text messages plus other records with word-bearing captions. The word cloud applies additional stopword and length filters. Word segmentation is approximate in languages without spaces.
- **Emoji.** Adjacent emoji count individually. Regional indicator pairs, skin tones, keycaps and joined pictographs stay together. Diversity counts distinct extracted sequences.
- **Rankings.** Equal message totals sort by name. Equal activity totals favor the earliest hour, weekday starting Monday, or calendar date.
- **Longest conversation.** A gap over 30 minutes starts a new session, including across midnight. Prefer sessions with multiple senders, then rank by elapsed time, message count and earliest start.

Run `uv run --locked pytest` for the synthetic suite. For a real WebKit check, install the static extra and browser, then generate a report with `--static` and confirm both files exist. Keep exports and generated reports out of version control.
