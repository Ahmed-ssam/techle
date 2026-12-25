"""Reading amounts and product names in plain text, and checking what a model wrote."""

import re
from functools import lru_cache

from advisor.arabic import FIRM, HEDGED, is_arabic, spell_out
from advisor.categories import CATEGORIES, categories_in, is_build

_NUMBER = r"(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
_MONEY = re.compile(
    rf"\$\s*(?P<sign>{_NUMBER})|(?:egp|e£|le)\s*(?P<code>{_NUMBER})"
    rf"|(?P<usd>{_NUMBER})\s*(?:usd|dollars?)\b|(?P<egp>{_NUMBER})\s*(?:egp|l\.?e\.?|pounds?)\b"
)
_PERCENT = re.compile(rf"{_NUMBER}\s*(?:%|percent)")
_BUDGET = re.compile(
    rf"(?:budget|under|below|up to|less than|at most|maximum|max|i have|around|within|for (?=(?:egp )?\d))"
    rf"\s*(?:(?:is|of|about|around|only)\s*)*(?:egp|e£|le)?\s*{_NUMBER}(?!\s*(?:p\b|gb|tb|hz|inch|\"|mm|w\b|years?|hours?|people|players))"
)
_OFFERED = re.compile(rf"(?:found|saw|offered|selling|sells|priced?|costs?|asking|quoted?|going)\b.{{0,60}}?\b(?:for|at|is|of|me)\s+(?:egp|e£|le)?\s*{_NUMBER}")
_HEDGED = re.compile(r"reportedly|rumou?r|alleged|leak|tipped|tipster|teas|\bcould\b|\bmight\b|\bmay\b|expected|said to|spotted", re.IGNORECASE)
_FIRM = re.compile(r"\b(?:announced?|announces|confirm(?:s|ed)?|officially?|launched|will launch|released)\b", re.IGNORECASE)
_PRICE_RISE = re.compile(
    r"\bprices?\W+(?:\w+\W+){0,2}(?:increases?|hikes?|rises?|rising|going up|soar|climb)\w*\b"
    r"|\b(?:raise|raises|raising|higher|hikes?|increases?)\b.{0,40}\bprices?\b|\bmore expensive\b",
    re.IGNORECASE,
)
_UNIT = re.compile(r"(?<=\d)(?:gb|tb|hz|khz|mah|wh|w|mp|nm|mm|cm|inch|in|kg|fps|p|k|x)$")
_WORDS = re.compile(r"[a-z0-9]+(?:[.+][a-z0-9]+)*\+?")

# Words of a question that never name a product, even when a product has them in its name.
_COMMON = set(
    """a an the and or vs versus with without for from to in on at of is are was be it its this that these those i me my we you your he she
    what which who how when where why should would could can do does did will has have had if than then as by not no yes now today wait buy
    buying get getting find found saw want need looking recommend suggest best better good great cheap cheaper cheapest price prices priced
    cost costs pay worth deal deals budget under below around about up less more most max maximum egp le pounds pound usd dollars k thousand
    new news latest week month year released release coming soon rumor rumors leak review reviews compare comparison difference between
    egypt store stores shop fair right just only any some all one two three there here please help tell show give me people use using used
    work works working study student students school college office home travel music gaming gamer games game play playing movies calls
    photo photos camera video editing programming design ai light heavy small big large long short lasting life battery quality sound
    noise cancelling canceling cancellation wireless wired bluetooth usb mechanical rgb silent quiet color colour black white laser ink
    tank inkjet all fast slow old upgrade build builds pc computer desktop setup set full parts part kit pair fits fit inside
    happened happening going price-rise mac windows android ios""".split()
)
QUALIFIERS = frozenset("pro max plus ultra mini air lite se fe neo ti super xt xtx gre flip fold note edge max+ 5g slim".split())
# Lines people name without a number.
LINES = frozenset(
    """iphone airpods macbook galaxy redmi poco pixel oneplus thinkpad ideapad legion loq vivobook zenbook rog tuf victus omen nitro
    predator inspiron vostro latitude pavilion elitebook probook omnibook ecotank laserjet pixma deskjet deathadder blackwidow kraken
    basilisk viper barracuda cloud momentum quietcomfort soundcore liberty charge xtreme boombox partybox soundlink reno edge magic""".split()
)


def clean(text: str) -> str:
    """Lowercase, and 50k written out as 50000. "4k" alone is a resolution, "under 4k" is money."""
    text = (text or "").lower().replace("’", "'")
    text = re.sub(r"\b(under|below|budget(?: is| of)?|up to|around|about|max|egp) ([2458])k\b", r"\1 \g<2>000", text)
    return re.sub(
        r"\b(\d+(?:\.\d+)?)\s*(?:k\b|thousand\b)",
        lambda match: match.group(0) if match.group(0) in ("2k", "4k", "5k", "8k") else f"{float(match.group(1)) * 1000:.0f}",
        text,
    )


def _number(raw: str) -> float:
    return float(raw.replace(",", ""))


def amounts_in(text: str) -> list[tuple[str, float]]:
    """Amounts with their currency: "EGP 50,000" is ("EGP", 50000)."""
    found = []
    for match in _MONEY.finditer(clean(text)):
        groups = match.groupdict()
        dollars, pounds = groups["sign"] or groups["usd"], groups["code"] or groups["egp"]
        found.append(("USD", _number(dollars)) if dollars else ("EGP", _number(pounds)))
    return found


def percents_in(text: str) -> list[float]:
    return [_number(match.group(1)) for match in _PERCENT.finditer(clean(text))]


def budget_in(text: str) -> float | None:
    """The budget the user wrote, if there is one. "around 5070" is a card, so small numbers do not count."""
    if offered_in(text) is not None:
        return None
    values = [_number(match.group(1)) for match in _BUDGET.finditer(clean(text))]
    values = [value for value in values if value >= 100 and not 2020 <= value <= 2035]
    if values:
        return values[0]
    amounts = [value for unit, value in amounts_in(text) if unit == "EGP"]
    return amounts[0] if len(amounts) == 1 else None


def offered_in(text: str) -> float | None:
    """The price the user was offered: "I found an iPhone 17 for 52,000"."""
    match = _OFFERED.search(clean(text))
    value = _number(match.group(1)) if match else 0
    return value if value >= 100 else None


@lru_cache(maxsize=30_000)
def words(text: str) -> tuple[str, ...]:
    """Lowercase words and model numbers. "WH-1000XM5" becomes "wh" and "1000xm5", "256 GB" becomes "256gb"."""
    text = re.sub(r"(\d)\s+(gb|tb|hz|w|inch)\b", r"\1\2", clean(text))
    text = re.sub(r"\b(rtx|gtx|rx)(\d)", r"\1 \2", text)
    text = re.sub(r"(\d{4})(ti|xt|super)\b", r"\1 \2", text)
    return tuple(_WORDS.findall(text))


def names_in(question: str, known: frozenset[str]) -> list[str]:
    """Products the user names, one entry for each side of "X or Y". known holds every word of the product names."""
    names = []
    category_words = {word for item in CATEGORIES.values() for word in (*words(item.name), *words(item.plural))}
    for part in re.split(r"\bor\b|\bvs\.?|\bversus\b|\band\b|\bto\b|[,;?]|\bagainst\b", clean(question)):
        part = _MONEY.sub(" ", part)
        part = re.sub(rf"\b(?:for|at|under|below|budget|around|up to|is)\s+{_NUMBER}(?!\w)", " ", part)
        said = words(part)
        # "Galaxy S30" is a product too, even when no store and no headline knows it yet.
        new = {word for before, word in zip(said, said[1:]) if before in LINES | {"rtx", "gtx", "rx", "ryzen"} and re.search(r"\d", word)}
        picked = [word for word in said if (word in known or word in new) and word not in _COMMON and word not in category_words]
        model = [word for word in picked if re.search(r"\d", word) and not re.fullmatch(r"\d+(?:gb|tb|hz|w|inch|p|k)", word)]
        if (model and len(picked) > 1) or any(re.search(r"\d", word) and re.search(r"[a-z]", word) for word in model) or LINES & set(picked):
            names.append(" ".join(dict.fromkeys(picked)))
    return names[:4]


def tells_of_price_rise(title: str) -> bool:
    return _PRICE_RISE.search(title) is not None


def overstates(title: str, text: str) -> bool:
    """True when a statement calls confirmed what its source only reports."""
    plain = spell_out(text) if is_arabic(text) else ""
    firm, hedged = _FIRM.search(text) or FIRM.search(plain), _HEDGED.search(text) or HEDGED.search(plain)
    return bool(_HEDGED.search(title) and firm and not hedged)


def numbers_in(text: str) -> set[str]:
    """Every word with a digit in it, written one way: "1,000" and "1000", "5G" and "5g"."""
    text = re.sub(r"(?<=\d),(?=\d{3})", "", (text or "").lower())
    return {word.strip(".") for word in re.findall(r"[a-z]*\d+(?:\.\d+)?[a-z]*", text)}


def new_numbers(text: str, told: str) -> list[str]:
    """Numbers in a text that are not in what it is based on. In Arabic the unit is a word of its own: "16GB" is "16 جيجابايت"."""
    if not is_arabic(text):
        return sorted(numbers_in(text) - numbers_in(told))
    known = numbers_in(told) | numbers_in(spell_out(told))
    known |= {_UNIT.sub("", number) for number in known}
    return sorted(number for number in numbers_in(spell_out(text)) if number not in known and _UNIT.sub("", number) not in known)


def is_english(text: str) -> bool:
    return not re.search(r"[\u0590-\u06ff\u0400-\u04ff\u3040-\u9fff]", text)


def topic_in(question: str) -> str | None:
    """The category a question is about, as far as its words tell."""
    if is_build(question) or re.search(r"\b(?:build|assemble|put together)\b.{0,40}\b(?:pc|computer|desktop|rig)\b|\bfull pc\b|\bpc for\b", question, re.IGNORECASE):
        return "pc_build"
    found = categories_in(question)
    return found[0] if found else None


def as_written(name: str, question: str) -> str:
    """A name found in lower case, the way the user typed it: "iPhone 20", "WH-1000XM6"."""
    pattern = r"[^A-Za-z0-9]*".join(re.escape(part) for part in words(name))
    match = re.search(pattern, question, re.IGNORECASE) if pattern else None
    return match.group() if match else name
