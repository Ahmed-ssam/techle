"""What a product name says about the product.

Stores write the specs into the name: "Lenovo LOQ 15 - Core i5-13450HX - 16GB -
512GB SSD - RTX 5050". This module reads them, and orders products by them. The
order is a rough guide for a shortlist and is never shown as a score.
"""

import re
from dataclasses import dataclass, field
from functools import lru_cache

from advisor.categories import PARTS
from advisor.data import Card, Product

_COLORS = (
    r"black|white|gr[ae]y|silver|gold|blue|red|green|pink|purple|violet|orange|yellow|beige|cream|titanium|graphite|navy|teal|rose|midnight|starlight"
    r"|ultramarine|utramarine|lavender|mint|sage|cosmic|space|sky|arctic|mist|dark|light|matte|glossy|natural|desert|deep|ice|luna|brown|bronze|lilac|coral|squad|off|aurora|phantom|glacier|misty|pearl|sandy|ocean|forest|sunset|burgundy|charcoal|onyx|ivory|cobalt|turquoise|copper|jaeger|eclipse|sierra"
)
_TAIL = re.compile(rf"\s*[-–|/,]\s*(?:(?:{_COLORS})\b[\s&/+-]*)+(?:\w+)?\s*$", re.IGNORECASE)
_NOTE = re.compile(r"\s*\((?:[^)]*(?:warranty|esim|dual sim|rev\.?)[^)]*)\)", re.IGNORECASE)
_PART_NUMBER = re.compile(r"\s+[-–]\s+(?!\d+(?:GB|TB|W|HZ)\b)(?=[A-Z0-9#/-]*\d)(?=[A-Z0-9#/-]*[A-Z-])[A-Z0-9]{2,}[A-Z0-9#/-]{3,}(?=\s|$)")

# Laptop graphics chips, slowest to fastest. Only the order matters.
_LAPTOP_CHIPS = {
    "2050": 12, "1650": 13, "3050": 20, "4050": 33, "5050": 38, "3060": 36, "4060": 45, "5060": 52, "4070": 53, "5070": 60,
    "5070 ti": 72, "4080": 74, "5080": 82, "4090": 84, "5090": 95,
}
_CPU = re.compile(
    r"(core ultra (?:x)?[579]|ultra (?:x)?[579]|core [3579](?= ?-?\d)|(?:core )?i[3579]|ryzen (?:ai )?(?:max\+? )?[3579]|celeron|pentium|athlon|snapdragon(?: x\w*)?|a\d{2} pro|(?<![a-z])m[1-9](?: (?:pro|max|ultra))*(?= chip|\b))"
    r"(?:[ -]*(?:gen \d+ )?(?:ai )?(\d{3,5}[a-z0-9]{0,4}))?",
    re.IGNORECASE,
)
_PART_TAIL = re.compile(
    r"(?<=\w\w)\s+(?:up to|\d+(?:\.\d+)? ?ghz|\d+-core|\d+ cores|\(\d+ p-cores|desktop|processor|nvidia graphics|amd graphics|graphics card|intel motherboard|amd motherboard"
    r"|motherboard|power supply|internal|solid state|80 ?\+|80 ?plus)\b.*$",
    re.IGNORECASE,
)
_FEATURES = {
    "wireless": r"wireless|bluetooth|\bbt\b|lightspeed|2\.4 ?ghz|wi-?fi|tws|tri-?mode|\bfn?dw\b|\d+dw\b|\d+w\b(?=.*laserjet)|airpods|earbuds|buds",
    "wired": r"\bwired\b|\busb\b(?!.*wireless)|3\.5 ?mm",
    "noise cancelling": r"\banc\b|noise[- ]cancel|\b\d{3}nc\b|airpods (?:pro|max)|quietcomfort|wh-?1000|wf-?1000|wh-ch7\d0|soundcore (?:life )?q[2-4]\d",
    "mechanical": r"mechanical|\bk5\d\d\b|hot-?swap|blackwidow",
    "rgb": r"\ba?rgb\b|rainbow|backlit",
    "all-in-one": r"all[- ]in[- ]one|\bmfp\b|multifunction|\b3[- ]in[- ]1\b|\bmf\d{3}|smart tank|pixma (?:g|mg|ts)\d",
    "ink tank": r"ink ?tank|smart tank|eco ?tank|pixma g\d",
    "laser": r"laser|sensys|\bmfp m\d",
    "gaming": r"gaming|rog\b|\btuf\b|legion|\bloq\b|\bnitro\b|predator|victus|omen|alienware|geforce|\brtx\b",
    "portable": r"portable|flip \d|\bgo ?\d|charge \d|clip \d|soundcore|boom",
    "touch": r"\btouch(?:screen)?\b(?! bar)|2[- ]in[- ]1|x360|flip",
    "5g": r"\b5g\b",
    "combo": r"\bcombo\b|keyboard (?:and|&|\+) mouse",
}
FEATURES = {name: re.compile(pattern, re.IGNORECASE) for name, pattern in _FEATURES.items()}
# Features worth mentioning in each category, the rest is noise there.
_TELLING = {
    "headphones": ("wireless", "wired", "noise cancelling", "gaming"),
    "earbuds": ("wireless", "wired", "noise cancelling"),
    "speaker": ("wireless", "portable"),
    "keyboard": ("mechanical", "wireless", "wired", "rgb", "combo"),
    "mouse": ("wireless", "wired", "rgb", "gaming"),
    "printer": ("ink tank", "laser", "all-in-one", "wireless"),
    "laptop": ("gaming", "touch"),
    "phone": ("5g",),
}


@dataclass(frozen=True)
class Specs:
    """Specs read from a name. shown is what the page and the agents see."""

    shown: tuple[tuple[str, str], ...] = ()
    features: frozenset[str] = frozenset()
    rank: float = 0.0
    values: dict = field(default_factory=dict, hash=False, compare=False)

    def line(self) -> str:
        return ", ".join(value for _, value in self.shown)


@lru_cache(maxsize=8192)
def short_name(name: str) -> str:
    """The name without color, warranty and part number: the same product in two colors has one name."""
    text = _PART_NUMBER.sub("", _NOTE.sub("", name))
    for _ in range(2):
        text = _TAIL.sub("", text)
    return re.sub(r"\s+", " ", text).strip(" -–|,\"") or name


def display_name(product: Product, limit: int = 60) -> str:
    """The part of a long name that identifies the product, before the list of specs."""
    text = short_name(product.name)
    if product.category == "phone":
        storage = dict(specs_of("phone", product.name).shown).get("Storage", "").replace(" storage", "")
        head = re.split(r"\s+[-–|]\s+|,\s+", text)[0]
        return f"{head} {storage}" if storage and storage.replace(" ", "").lower() not in head.replace(" ", "").lower() else head
    if product.category in PARTS:
        text = _PART_TAIL.sub("", text)
    head = re.split(r"\s+(?:[-–|])\s+|,\s+", text)
    out = head[0]
    for piece in head[1:]:
        if len(out) >= 14 and re.search(r"\d", out) or len(out) + len(piece) > limit:
            break
        out += f" {piece}"
    return out if len(out) <= limit else out[:limit].rsplit(" ", 1)[0]


def cpu_of(text: str) -> tuple[str, float]:
    """The processor in a laptop's name and its place in the order, 0 when there is none."""
    match = _CPU.search(text)
    if match is None:
        return "", 0.0
    family, number = re.sub(r"\s+", " ", match.group(1)).strip(), (match.group(2) or "").upper()
    low = family.lower()
    if re.fullmatch(r"m\d.*", low):
        rank = 6 + int(low[1]) * 0.7 + (1.5 if "pro" in low or "max" in low else 0)
        return f"Apple {family.upper()[:2]}{family[2:].title()}", rank
    if low.startswith("a") and "pro" in low:
        return f"Apple {family.upper().replace('PRO', 'Pro')}", 5.0
    if "snapdragon" in low:
        return family.title(), 6.0
    tier = re.search(r"[3579]$", low)
    rank = {"3": 3.0, "5": 5.0, "7": 7.0, "9": 9.0}.get(tier.group() if tier else "", 1.0)
    if number:
        digits = re.match(r"\d+", number).group()
        generation = int(digits[:2]) - 11 if len(digits) == 5 else int(digits[0]) - 5 if len(digits) == 4 else int(digits[0]) + 1
        rank += min(max(generation, -2), 4) * 0.4 + (1.0 if re.search(r"H[XS]?$|HK$|K", number) else 0)
    name = re.sub(r"\bi([3579])", r"i\1", family.title().replace("I", "i") if re.search(r"i[3579]", low) else family.title())
    name = re.sub(r"^i", "Core i", name).replace("Ai", "AI")
    joiner = "-" if re.search(r"i[3579]$", low) else " "
    return f"{name}{joiner}{number}" if number else name, rank


def chip_of(text: str) -> str:
    """The graphics chip in a name: "RTX 5070 Ti"."""
    match = re.search(r"\b(rtx|gtx|rx|arc)[ -]?([ab]?\d{3,4})[ -]?(ti super|super|ti|xtx|xt|gre)?\b", text, re.IGNORECASE)
    if not match:
        return ""
    kind, number, suffix = match.group(1), match.group(2), match.group(3) or ""
    suffix = {"ti": "Ti", "super": "Super", "ti super": "Ti Super"}.get(suffix.lower(), suffix.upper())
    return " ".join(part for part in (kind.title() if kind.lower() == "arc" else kind.upper(), number.upper(), suffix) if part)


def capacity(text: str) -> int:
    """GB in "512GB" or "1TB"."""
    match = re.match(r"(\d+(?:\.\d+)?)\s*(tb|gb)", text, re.IGNORECASE)
    return round(float(match.group(1)) * (1000 if match.group(2).lower() == "tb" else 1)) if match else 0


def _sizes(text: str) -> list[int]:
    return [capacity(match.group()) for match in re.finditer(r"\b\d+(?:\.\d+)?\s?(?:tb|gb)\b", text, re.IGNORECASE)]


def _gb(value: int) -> str:
    return f"{value / 1000:g} TB" if value >= 1000 else f"{value} GB"


def _laptop(text: str) -> tuple[list, float, dict]:
    chip = chip_of(text)
    rest = re.sub(r"(?:rtx|gtx|rx|arc)[ -]?\w+(?: ?(?:ti|super|xt))?[ -]{0,3}\d{1,2} ?gb", " ", text, flags=re.IGNORECASE)
    sizes = _sizes(rest)
    ram = next((size for size in sizes if size in (4, 8, 12, 16, 18, 20, 24, 32, 36, 40, 48, 64, 96, 128)), 0)
    drive = max((size for size in sizes if size >= 128 and size != ram), default=0)
    cpu, cpu_rank = cpu_of(text)
    screen = re.search(r"\b(1[0-9](?:\.\d)?)\s*(?:\"|”|''|-?inch)", text, re.IGNORECASE)
    shown = [("Processor", cpu), ("Memory", f"{ram} GB RAM" if ram else ""), ("Drive", f"{_gb(drive)} SSD" if drive else ""), ("Graphics", chip)]
    shown.append(("Screen", f"{screen.group(1)}-inch screen" if screen else ""))
    rank = cpu_rank * 4 + min(ram, 48) * 0.9 + min(drive, 2000) / 100
    chip_rank = _LAPTOP_CHIPS.get(chip.lower().split(" ", 1)[1], 0) if chip.startswith(("RTX", "GTX")) else 0
    return shown, rank, {"ram": ram, "drive": drive, "chip_rank": chip_rank, "chip": chip}


def _phone(text: str) -> tuple[list, float, dict]:
    ram = re.search(r"\b(\d{1,2}) ?gb ?ram\b|\bram ?(\d{1,2}) ?gb\b", text, re.IGNORECASE)
    ram = int(next(filter(None, ram.groups()))) if ram else 0
    drive = max((size for size in _sizes(text) if size >= 32 and size != ram), default=0)
    shown = [("Storage", f"{_gb(drive)} storage" if drive else ""), ("Memory", f"{ram} GB RAM" if ram else "")]
    return shown, min(drive, 1000) / 20 + ram * 3, {"ram": ram, "drive": drive}


@lru_cache(maxsize=8192)
def specs_of(category: str, name: str) -> Specs:
    features = frozenset(key for key, pattern in FEATURES.items() if pattern.search(name))
    if category == "laptop":
        shown, rank, values = _laptop(name)
    elif category == "phone":
        shown, rank, values = _phone(name)
    elif category == "desktop":
        cpu, cpu_rank = cpu_of(name)
        chip = chip_of(name)
        shown, rank, values = [("Processor", cpu), ("Graphics", chip)], cpu_rank, {"chip": chip}
    elif category == "gpu":
        shown, rank, values = [("Chip", chip_of(name))], 0.0, {"chip": chip_of(name)}
    else:
        shown, rank, values = [], 0.0, {}
    told = [feature for feature in _TELLING.get(category, ()) if feature in features]
    if "wireless" in told and "wired" in told:
        told.remove("wired")
    shown += [("Type", feature.upper() if feature == "5g" else feature) for feature in told]
    return Specs(tuple((label, value) for label, value in shown if value), features, rank + 2 * len(told), values)


@lru_cache(maxsize=2048)
def chip_key(name: str) -> str:
    return chip_of(name).lower()


def card_of(name: str, cards: list[Card]) -> Card | None:
    """The chip behind a graphics card's name. "5060 Ti" without a memory size is no single card."""
    chip = chip_key(name)
    if not chip:
        return None
    hits = [card for card in cards if chip_key(card.name) == chip]
    if len(hits) > 1:
        sizes = {int(size) for size in re.findall(r"\b(\d{1,2})\s?gb?\b", name.lower())}
        hits = [card for card in hits if card.vram_gb in sizes]
    return hits[0] if len(hits) == 1 else None


def rank_of(product: Product, use: str, cards: list[Card]) -> float:
    """Where a product stands among others of its category for this use."""
    specs = specs_of(product.category, product.name)
    if product.category == "gpu":
        card = card_of(product.name, cards)
        if card is None:
            return 0.0
        return card.gaming["1440p"] if use not in ("ai", "design") else card.vram_gb * 2 + card.blender / 1000
    if product.category == "laptop":
        weight = {"gaming": 2.0, "design": 1.0, "ai": 1.5}.get(use, 0.0)
        return specs.rank + weight * specs.values["chip_rank"]
    return specs.rank
