"""Shared Unicode tokenization for chat totals, member statistics and word clouds."""

import contextlib
from functools import cache

import polars as pl
from stop_words import get_stop_words

from .content import with_content_fields

# Use Polars' Unicode properties throughout. Keep modifiers, joiners, keycaps
# and pairs of regional indicators together, but count adjacent emoji separately.
_PICTOGRAPH = r"\p{Extended_Pictographic}[\uFE0E\uFE0F]?\p{Emoji_Modifier}?"
EMOJI = (
    r"\p{Regional_Indicator}{2}|[0-9#*]\uFE0F?\u20E3|"
    + _PICTOGRAPH
    + "(?:\u200d"
    + _PICTOGRAPH
    + ")*"
)
_WORD = r"[\p{L}\p{N}][\p{L}\p{M}\p{N}]*(?:['’\-][\p{L}\p{N}]+)*"


def extract_emojis(text: str | None) -> list[str]:
    return pl.Series([text or ""]).str.extract_all(EMOJI).to_list()[0]


def message_text() -> pl.Expr:
    """Use authored words in every caption, including those on media."""
    return pl.col("metric_text").str.replace_all(r"[0-9#*]\uFE0F?\u20E3", " ")


def word_count() -> pl.Expr:
    return message_text().str.count_matches(_WORD).alias("word_count")


def get_word_count(text: str | None) -> int:
    frame = with_content_fields(pl.DataFrame({"message": [text or ""]}))
    return frame.select(word_count()).item()


@cache
def _stopwords() -> frozenset[str]:
    # Build combined stopwords from multiple languages
    languages = [
        "english",
        "spanish",
        "portuguese",
        "french",
        "german",
        "italian",
        "dutch",
        "russian",
        "turkish",
        "arabic",
    ]

    stopwords = set()
    for lang in languages:
        # Skip if language not available
        with contextlib.suppress(Exception):
            stopwords.update(get_stop_words(lang))

    # Add common platform junk and WhatsApp-specific terms
    stopwords.update(
        {
            "rt",
            "https",
            "http",
            "amp",
            "www",
            "com",
            "omitted",
            "omitido",  # Spanish "omitted"
            "media",
            "multimedia",
            "image",
            "video",
            "audio",
            "sticker",
            "deleted",
            "message",
            "attached",
            "gif",
            "document",
            "edited",
            # "message" in multiple languages (singular/plural)
            "messages",  # English plural
            "mensaje",
            "mensajes",  # Spanish
            "mensagem",
            "mensagens",  # Portuguese
            "nachricht",
            "nachrichten",  # German
            "messaggio",
            "messaggi",  # Italian
            "bericht",
            "berichten",  # Dutch
            "сообщение",
            "сообщения",  # Russian
            "mesaj",
            "mesajlar",  # Turkish
            "رسالة",
            "رسائل",  # Arabic
            # "deleted" in multiple languages (singular/plural, masculine/feminine)
            "eliminado",
            "eliminados",
            "eliminada",
            "eliminadas",  # Spanish
            "borrado",
            "borrados",
            "borrada",
            "borradas",  # Spanish (alternative)
            "excluído",
            "excluídos",
            "excluída",
            "excluídas",  # Portuguese
            "deletado",
            "deletados",
            "apagado",
            "apagados",  # Portuguese (alternative)
            "supprimé",
            "supprimés",
            "supprimée",
            "supprimées",  # French
            "effacé",
            "effacés",
            "effacée",
            "effacées",  # French (alternative)
            "gelöscht",
            "gelöschte",  # German
            "eliminato",
            "eliminati",
            "eliminata",
            "eliminate",  # Italian
            "cancellato",
            "cancellati",
            "cancellata",
            "cancellate",  # Italian (alternative)
            "verwijderd",
            "verwijderde",  # Dutch
            "удалено",
            "удалён",
            "удалена",
            "удалены",  # Russian
            "silindi",
            "silinmiş",  # Turkish
            "محذوف",
            "محذوفة",  # Arabic
        }
    )

    # Add laughing expressions in multiple languages
    # These often dominate word clouds and aren't meaningful content
    laughing_bases = set()

    # Generate all repeat combinations for common laugh syllables
    # This catches ja, jaja, jajaja... and jaj, jajaj, jajajaj... etc.
    laugh_syllables = [
        # Spanish/Portuguese
        "ja",
        "je",
        "ji",
        "jo",
        "jaj",
        "jej",
        "jij",
        "aja",
        "aje",
        "aji",
        # English
        "ha",
        "he",
        "hi",
        "ho",
        "hah",
        "heh",
        "hih",
        "aha",
        "ahe",
        "ahi",
        # Russian (transliterated)
        "xa",
        "xe",
        "xi",
        "xax",
        "xex",
        "axa",
        # German
        "hö",
        "höh",
        # Portuguese (Brazil)
        "rs",
        # Indonesian
        "wk",
        # Turkish
        "sj",
        "sjs",
        # Generic
        "ah",
        "eh",
        "ih",
        "oh",
        "uh",
    ]

    for base in laugh_syllables:
        for repeat in range(1, 8):
            laughing_bases.add(base * repeat)

    # Single character repeats (k for Brazilian, h for Arabic, etc.)
    for char in ["k", "h", "j", "w", "x", "5"]:
        for i in range(2, 12):
            laughing_bases.add(char * i)

    # Korean (can't repeat easily, add manually)
    laughing_bases.update(["ㅋ" * i for i in range(2, 10)])
    laughing_bases.update(["ㅎ" * i for i in range(2, 10)])

    # Common standalone expressions
    laughing_bases.update(
        [
            # English internet slang
            "lol",
            "lmao",
            "lmfao",
            "rofl",
            "roflmao",
            "lolol",
            "lololol",
            "xd",
            "xdd",
            "xddd",
            "xdddd",
            # French
            "mdr",
            "ptdr",
            "xptdr",
            "mdrr",
            "mdrrr",
            # Keyboard mashing
            "asd",
            "asdf",
            "asdasd",
            "asdas",
            "asdfgh",
            # Thai (5 = "ha" sound)
            "555",
            "5555",
            "55555",
            "555555",
        ]
    )

    stopwords.update(laughing_bases)

    normalized = pl.DataFrame({"word": list(stopwords)}).select(_cloud_key(pl.col("word")))
    return frozenset(normalized["word"])


def _cloud_key(text: pl.Expr) -> pl.Expr:
    """Fold Latin accents while preserving Spanish ñ and other writing systems."""
    return (
        text.str.to_lowercase()
        .str.normalize("NFD")
        .str.replace_all("n\u0303", "ñ", literal=True)
        .str.replace_all(r"([a-z])\p{M}+", "${1}")
        .str.normalize("NFC")
    )


def word_tokens(text: pl.Expr) -> pl.Expr:
    """Use identical word boundaries for cloud entries and exclusions."""
    return _cloud_key(text).str.extract_all(r"\p{L}+")


def extract_word_frequencies(df: pl.DataFrame, min_word_length: int = 3) -> pl.DataFrame:
    """Count words for the cloud, excluding numbers, short words and stopwords."""
    return (
        with_content_fields(df).select(word_tokens(message_text()).alias("word"))
        .explode("word")
        .filter(
            (pl.col("word").str.len_chars() >= min_word_length)
            & ~pl.col("word").is_in(list(_stopwords()))
        )
        .group_by("word")
        .len(name="count")
        .sort(["count", "word"], descending=[True, False])
    )
