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
| `text.py` | Share tokenization, emoji matching and word cloud filtering. |
| `analytics.py` | Compute group and member metrics. No template or chart dependency. |
| `charts.py` | Build individual Plotly figures or the word cloud on demand. |
| `report.py` | Prepare chart HTML, sparklines and badges, then render the Jinja template. |
| `generator.py` | Coordinate file paths, CLI options and notebook inputs. |
| `static.py` | Render Plotly with the installed JavaScript bundle in WebKit and save the resulting SVGs without scripts. |

Keep `REPORT_CHARTS` in document order. The first Plotly figure loads the interactive library. The template explicitly marks chart fragments as safe HTML. Titles and other ordinary text are escaped. New layouts can reuse `ChatAnalytics` and choose their own charts without changing the parser.

## Metric definitions

- **Message selection.** Authorless records, recognized direction-marked group notices, encryption announcements and known bot accounts are excluded by default. System and media detection are heuristics. Short phrases beginning with a media keyword can resemble a localized placeholder.
- **Days.** Count calendar dates from the first selected message through the last, including both endpoints. The daily average includes inactive dates. The quietest day considers only dates with messages.
- **Activity.** A streak is a run of dates with messages. Silence counts whole inactive dates between active dates. Consecutive active dates have zero intervening days.
- **Words.** Count runs of letters or numbers, allowing internal hyphens and apostrophes. Exclude URLs, mentions, emoji and media placeholders. Link captions count. The member average divides by text messages plus links with a word-bearing caption. The word cloud applies additional stopword and length filters. Word segmentation is approximate in languages without spaces.
- **Emoji.** Adjacent emoji count individually. Regional indicator pairs, skin tones, keycaps and joined pictographs stay together. Diversity counts distinct extracted sequences.
- **Rankings.** Equal message totals sort by name. Equal activity totals favor the earliest hour, weekday starting Monday, or calendar date.
- **Longest conversation.** This existing field ranks dates by message count multiplied by unique participants. It does not measure a continuous session.

Run `uv run --locked pytest` for the synthetic suite. For a real WebKit check, install the static extra and browser, then generate a report with `--static` and confirm both files exist. Keep exports and generated reports out of version control.
