"""Decompose WhatsApp records without losing captions or counting export metadata."""

import polars as pl

MEDIA_KEYWORDS = {
    "video": "video",
    "vídeo": "video",
    "image": "image",
    "imagen": "image",
    "foto": "image",
    "photo": "image",
    "audio": "audio",
    "sticker": "sticker",
    "gif": "gif",
    "document": "document",
    "documento": "document",
    "contact": "contact",  # handles "contact card ..."
    "media": "image",  # generic <Media omitted>
    "multimedia": "image",  # Spanish Android: <Multimedia omitido>
    "location": "location",
    "ubicación": "location",
}


# Unmarked placeholders must occupy a complete boundary line. Inline, require
# an export marker, so prose such as "the image omitted details" stays intact.
_OMISSION = r"(?:omitted|omitid[oa]|weggelassen|absent|missing|omis|omise|omesso|omessa|weggelaten)"
_MEDIA = r"(" + "|".join(MEDIA_KEYWORDS) + r")(?: card)? " + _OMISSION
_PREFIX = r"(?i)^[\u200e\u200f]*<?" + _MEDIA + r">?\n"
_SUFFIX = r"(?i)(?:^|\n|[\u200e\u200f]+|<)" + _MEDIA + r">?$"
_DOC_INFO = r"(?i)(?:^|\n)[^\n]+ • [\u200e\u200f]*\d+ pages?$"
_EDIT = r"[\u200e\u200f]+<This message was edited>$"
_MENTION = r"@\u2060?\u2068[^\u2069]*\u2069|@\w+"
_EMAIL = r"(?i)[\w.+%-]+@[\w-]+(?:\.[\w-]+)+"
# Conservative bare-domain list to avoid treating filenames or decimal
# numbers as URLs. Protocol and www links can use any domain suffix.
_URL = (
    r"(?i)(?:https?://|www\.)\S+|"
    r"\b(?:[a-z0-9-]+\.)+(?:com|org|net|edu|gov|io|co|cl|es|ar|mx|br|uk|me|app|dev|ai)\b(?:[/?#]\S*)?"
)


def with_content_fields(df: pl.DataFrame) -> pl.DataFrame:
    """Keep raw export text, attachment, authored content and link data independent."""
    if {
        "content",
        "attachment_type",
        "link_count",
        "message_type",
        "metric_text",
        "is_empty",
    } <= set(df.columns):
        return df
    raw = pl.col("message").fill_null("").str.strip_chars().str.replace(_EDIT, "").str.strip_chars()
    attachment = (
        pl.coalesce(raw.str.extract(_PREFIX, 1), raw.str.extract(_SUFFIX, 1))
        .str.to_lowercase()
        .replace_strict(MEDIA_KEYWORDS, default=None, return_dtype=pl.String)
    )
    location = raw.str.contains(r"(?i)^(?:[\u200e\u200f]+(?:location|ubicación):|"
        r"(?:location|ubicación):\s*https?://(?:maps\.google\.|maps\.app\.goo\.gl/|"
        r"goo\.gl/maps/|(?:www\.)?google\.[^/]+/maps|maps\.apple\.com/))")
    poll = raw.str.contains(r"^[\u200e\u200f]+POLL:\n")
    df = df.with_columns(
        pl.when(location).then(pl.lit("location")).otherwise(attachment).alias("attachment_type"),
        raw.str.replace(_PREFIX, "").str.replace(_SUFFIX, "").str.strip_chars().alias("content"),
        poll.alias("is_poll"),
    )
    kind = pl.col("attachment_type")
    body = pl.col("content")
    df = df.with_columns(
        pl.when(kind == "location")
        .then(pl.lit(""))
        .when(kind == "document")
        .then(body.str.replace(_DOC_INFO, "").str.strip_chars())
        .when(pl.col("is_poll"))
        .then(
            body.str.replace_all(r"(?m)^[\u200e\u200f]*(?:POLL|OPTION): *", "")
            .str.replace_all(r"(?m) \(\d+ votes?\)$", "")
            .str.strip_chars()
        )
        .otherwise(body)
        .alias("content")
    )
    # Strip addresses before domains, and formatted mentions before simple
    # handles. Keep these tokens in content for consumers that need them.
    clean = body.str.replace_all(_EMAIL, " ")
    df = df.with_columns(
        clean.str.count_matches(_URL).alias("link_count"),
        clean.str.replace_all(_URL, " ").str.replace_all(_MENTION, " ").alias("metric_text"),
    )
    return df.with_columns(
        pl.coalesce(
            kind,
            pl.when(pl.col("link_count") > 0).then(pl.lit("link")).otherwise(pl.lit("text")),
        ).alias("message_type"),
        pl.when(kind == "location").then(None).otherwise(kind).alias("attachment_type"),
        raw.str.replace_all(r"[\u200e\u200f]", "").str.strip_chars().eq("").alias("is_empty"),
    )
