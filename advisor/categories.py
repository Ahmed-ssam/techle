"""The kinds of products the hub covers, and how to recognise them in a title."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Category:
    id: str
    name: str  # one of them, "laptop"
    plural: str  # "Laptops"
    group: str  # the news section it belongs to
    news: str  # pattern that makes a headline about it
    skip: str = ""  # product names that only look like it


# One news section covers one or more categories.
GROUPS = {
    "phones": "Phones",
    "laptops": "Laptops",
    "headphones": "Headphones",
    "earbuds": "Earbuds",
    "speakers": "Speakers",
    "keyboards": "Keyboards",
    "mice": "Mice",
    "printers": "Printers",
    "pc": "PC parts and builds",
}

_ACCESSORY = (
    r"\b(?:cases?|covers?|sleeves?|skins?|bags?|backpacks?|stands?|holders?|hooks?|cables?|adapters?|chargers?|stickers?"
    r"|protectors?|straps?|cleaning|kit|replacement|ear ?pads?|cushions?|hangers?|docks?|hubs?)\b"
)

CATEGORIES = {
    item.id: item
    for item in (
        Category(
            "phone", "phone", "Phones", "phones",
            r"\b(?:i?phones?|smartphones?|foldables?|galaxy (?:s|z|a|m)\d*|galaxy z (?:flip|fold)|pixel \d+\w*|one ui|redmi|poco|oneplus"
            r"|xiaomi \d+|oppo|vivo|realme|infinix|tecno|honor|nothing phone|xperia)\b",
            rf"{_ACCESSORY}|landline|cordless|telephone|power ?bank|tablet|\bpad\b|watch",
        ),
        Category(
            "laptop", "laptop", "Laptops", "laptops",
            r"\b(?:laptops?|notebooks?|ultrabooks?|macbooks?|chromebooks?|thinkpads?|thinkbooks?|ideapads?|zenbooks?|vivobooks?|xps \d+|zephyrus"
            r"|omnibooks?|surface laptop|copilot\+ pcs?)\b",
            r"\b(?:bags?|backpacks?|sleeves?|stands?|cool(?:er|ing pad)|chargers?|adapters?|batter(?:y|ies)|for laptops?|locks?|docks?|hubs?|tables?"
            r"|desktop|all[- ]in[- ]one pc|mini pc|so-?dimm|optiplex)\b",
        ),
        Category(
            "earbuds", "pair of earbuds", "Earbuds", "earbuds",
            r"\b(?:earbuds?|airpods|earphones?|galaxy buds\S*|pixel buds|in-ears?|tws|iems?|\w+ buds)\b",
            _ACCESSORY.replace(r"cases?|", "").replace("|cables?", "").replace("|kit", ""),
        ),
        Category(
            "headphones", "pair of headphones", "Headphones", "headphones",
            r"\b(?:headphones?|headsets?|over-ears?|airpods max|wh-1000\w*|quietcomfort)\b(?! jack)",
            r"\b(?:stands?|holders?|hangers?|ear ?pads?|cushions?|splitters?|adapters?|extension|vr|combo)\b",
        ),
        Category(
            "speaker", "speaker", "Speakers", "speakers",
            r"(?<!built-in )(?<!stereo )\b(?:speakers?|soundbars?|subwoofers?|homepod|boombox)\b",
            r"\b(?:stands?|mounts?|cables?|monitor \d|laptop|phone)\b",
        ),
        Category(
            "keyboard", "keyboard", "Keyboards", "keyboards",
            r"\b(?:keyboards?|keycaps?|mechanical switch(?:es)?)\b",
            r"\b(?:cover|keycaps?|switches|wrist|palm|stickers?|piano|midi|cable|cleaning)\b(?!.*\bkeyboard\b)|tablet|\bpad cover\b",
        ),
        Category(
            "mouse", "mouse", "Mice", "mice",
            r"\b(?:mouse|mice|trackballs?)\b(?! ?pads?)",
            r"\bmouse ?pads?\b|\bmousemat|\bbungee|\bskates?\b|\bgrip tape\b|\bpads?\b",
        ),
        Category(
            "printer", "printer", "Printers", "printers",
            r"(?<!3d )(?<!3d-)\b(?:printers?|laserjet|ecotank|deskjet|officejet|pixma|smart tank|inkjet|toner|ink cartridges?)\b",
            r"\b(?:cartridges?|toners?|ink bottles?|inks?(?! ?tank)|papers?|cables?|filaments?|barcode|scan+ers?|receipt|label|thermal|3d|drums?|rolls?|ribbon|maintenance)\b",
        ),
        Category(
            "gpu", "graphics card", "Graphics cards", "pc",
            r"\b(?:graphics cards?|gpus?|geforce|radeon|rtx ?\d{4}|rx ?\d{4}|intel arc|arc b\d{3})\b",
            r"laptop|notebook|\bpcs?\b|desktop|bundle|\bbuild|water ?block|bracket|holder|riser|backplate|cable|\bused\b|refurbished|open box",
        ),
        Category(
            "cpu", "processor", "Processors", "pc",
            r"\b(?:cpus?|processors?|ryzen \d\S*|core ultra|core i\d\S*|threadripper|nova lake|zen \d)\b",
            r"laptop|notebook|\bpcs?\b|motherboard|cooler|bundle|\bgrease\b|paste|\bused\b|all[- ]in[- ]one",
        ),
        Category(
            "motherboard", "motherboard", "Motherboards", "pc",
            r"\b(?:motherboards?|mainboards?)\b",
            r"bundle|laptop|\bused\b|bracket|cable",
        ),
        Category(
            "ram", "memory kit", "Memory", "pc",
            r"\b(?:ddr[456]|dram|memory kits?|ram (?:prices?|shortage|kits?))\b",
            r"laptop|micro ?sd|memory card|flash|\busb\b|\bphone\b|so-?dimm|notebook|bundle|motherboard|graphics|geforce|\brtx\b|server|ecc|\bused\b|heatsink",
        ),
        Category(
            "storage", "SSD", "SSDs", "pc",
            r"\b(?:ssds?|nvme|hard drives?|hdds?)\b",
            r"external|portable|enclosure|heatsink|caddy|laptop|usb|flash|memory card|nas|surveillance|\bused\b|bracket|adapter",
        ),
        Category(
            "psu", "power supply", "Power supplies", "pc",
            r"\b(?:power suppl(?:y|ies)|psus?|80 ?plus)\b",
            r"cable|laptop|adapter|\bcase with\b|combo|extension|tester|\bused\b",
        ),
        Category(
            "case", "PC case", "PC cases", "pc",
            r"\b(?:pc cases?|chassis|mid[- ]towers?)\b",
            r"\bfans?\b(?!.*\b(?:case|tower|chassis|atx)\b)|phone|cable|panel only|\bhard ?disk\b|headphone|\bstand\b|cooler|\bcombo\b",
        ),
        Category(
            "cooler", "CPU cooler", "CPU coolers", "pc",
            r"\b(?:cpu coolers?|aio|liquid coolers?|air coolers?|heatsinks?)\b",
            r"laptop|\bcase fans?\b|thermal|paste|bracket|frame|\bpad\b|\bram\b|\bssd\b|vga|\bgpu\b|controller|\bhub\b|processor|\b\d\.?\d? ?g\b|^(?!.*cool).*\bfan\b",
        ),
        Category(
            "desktop", "ready-made PC", "Ready-made PCs", "pc",
            r"\b(?:gaming pcs?|desktop pcs?|mini pcs?|prebuilts?|all-in-ones?|pc builds?)\b",
            r"laptop|\bcombo\b|case only",
        ),
    )
}
PARTS = ("cpu", "motherboard", "ram", "gpu", "storage", "psu", "case", "cooler")
BUILD = "pc_build"  # a whole computer, put together from the parts

_NEWS = {key: re.compile(item.news, re.IGNORECASE) for key, item in CATEGORIES.items()}
_SKIP = {key: re.compile(item.skip, re.IGNORECASE) for key, item in CATEGORIES.items() if item.skip}
_BUILD_NEWS = re.compile(r"\b(?:gaming pcs?|pc builds?|build(?:ing)? (?:a|your) pc|prebuilts?|desktop pcs?|mini pcs?)\b", re.IGNORECASE)

# Store sections and product words, most specific first.
_KINDS = [
    (re.compile(pattern, re.IGNORECASE), kind)
    for pattern, kind in (
        (r"\b(?:earbuds?|earphones?|airpods(?! max)|buds|tws|true wireless|in[- ]ear|neckband)\b", "earbuds"),
        (r"\b(?:headphones?|headsets?|airpods max)\b", "headphones"),
        (r"\b(?:speakers?|soundbars?|subwoofers?)\b", "speaker"),
        (r"\bkeyboards?\b", "keyboard"),
        (r"\b(?:mouse|mice)\b", "mouse"),
        (r"\b(?:printers?|laserjet|ecotank|deskjet|pixma|smart tank)\b", "printer"),
        (r"\b(?:laptops?|note ?books?|macbooks?|thinkpad|ideapad|vivobook|zenbook)\b", "laptop"),
        (r"\b(?:smart ?phones?|mobiles?|phones?|iphone)\b", "phone"),
        (r"\b(?:motherboards?|mainboards?)\b", "motherboard"),
        (r"\b(?:power suppl(?:y|ies)|psu)\b", "psu"),
        (r"\b(?:cpu|air|liquid|aio|water)[- ]?cool(?:er|ers|ing)\b|\bcooling system\b", "cooler"),
        (r"\b(?:graphics?[- ]cards?|vga|gpus?|geforce|radeon|rtx ?\d{4}|rx ?\d{4})\b", "gpu"),
        (r"\b(?:processors?|cpus?|ryzen \d|core i\d|core ultra)\b", "cpu"),
        (r"\b(?:memory|rams?|ddr[45])\b", "ram"),
        (r"\b(?:storage|ssds?|nvme|m\.2)\b", "storage"),
        (r"\b(?:cases?|chassis|mid[- ]tower)\b", "case"),
    )
]
_NOT_COVERED = re.compile(
    r"full pc|\bcombo case\b|\bcase ?\+|microphone|webcam|gamepad|controller|joystick|chair|desk\b|mouse ?pad|smart ?watch|\bfor (?:iphone|samsung|airpods)\b",
    re.IGNORECASE,
)


_LOOSE_SHELF = re.compile(r"thermal compound|case fans?|cooling accessories|cables|memory cards?|chairs?|mouse ?pads?", re.IGNORECASE)
_PC_SHELF = re.compile(r"pc builds?|bundles?|gaming pcs?|desktops?|build your pc", re.IGNORECASE)
_PC_PARTS = (
    re.compile(r"\b(?:ryzen|core i\d|core [3579][- ]\d\w*|i[3579][- ]\d|core ultra|ultra [579]|1[0-4]\d00k?f?)\b", re.IGNORECASE),
    re.compile(r"\b(?:\d+ ?gb?|ddr[45])\b", re.IGNORECASE),
    re.compile(r"\b(?:rtx|gtx|rx|radeon|geforce|[abhxz]\d{3}m?\S*|graphics|ssd|nvme|hdd)\b", re.IGNORECASE),
)


def _is_desktop(name: str, section: str) -> bool:
    """A whole computer: the name lists a processor, memory, and a board, a card or a drive."""
    if _PC_PARTS[0].search(name) and re.search(r"\b(?:rtx|gtx|rx) ?\d{3,4}", name, re.IGNORECASE) and not re.search(r"motherboard", section, re.IGNORECASE):
        return True  # a graphics card is never named after a processor
    listed = all(part.search(name) for part in _PC_PARTS)
    says_so = re.search(r"\bbuild\b|\bpc\b|optiplex|desktop computer|\bbeast\b|tower\b.*\bcore i", name, re.IGNORECASE)
    return listed and bool(_PC_SHELF.search(section) or says_so) or bool(re.search(r"optiplex", name, re.IGNORECASE))


def category_of(name: str, section: str = "") -> str | None:
    """The category of a store product, from its section in the store and its own name.

    The name decides between things stores keep on one shelf, such as keyboards
    and mice, or headphones and earbuds. None means the hub does not cover it.
    """
    if _NOT_COVERED.search(name) or _LOOSE_SHELF.search(section) and not re.search(r"cpu|air|liquid", section, re.IGNORECASE):
        return None
    if not re.search(r"laptop|note ?book", f"{name} {section}", re.IGNORECASE) and _is_desktop(name, section):
        return "desktop"
    if re.search(r"\+ ?psu\b", name, re.IGNORECASE):
        return "case"  # a case that is sold with a power supply
    if re.search(r"\bbundles?\b|pc builds?", f"{name} {section}", re.IGNORECASE):
        return None  # a processor with a board, or a part that comes with a game
    kinds = [next((kind for pattern, kind in _KINDS if pattern.search(text)), None) for text in (name, section)]
    own, shelf = kinds
    if own == "gpu" and _PC_PARTS[0].search(name) and not re.search(r"\b(?:rtx|gtx|rx) ?\d{3,4}", name, re.IGNORECASE):
        own = "cpu"  # "Ryzen 5 8500G, Radeon 740M" is a processor with graphics inside
    # "Intel Core i7 / RTX 5060 / 16GB DDR5" on the laptop shelf is a laptop.
    if shelf in ("laptop", "phone", "motherboard", "cooler", "case", "psu", "printer", "gpu") or own is None:
        kind = shelf
    else:
        kind = own
    if shelf == "laptop" and own in ("keyboard", "mouse", "earbuds", "headphones", "speaker") and len(name) < 60:
        kind = own
    if kind is None or (kind in _SKIP and _SKIP[kind].search(name)):
        return None
    return kind


def categories_in(text: str) -> list[str]:
    """Categories a headline or a question is about, in the order of CATEGORIES."""
    found = [key for key, pattern in _NEWS.items() if pattern.search(text)]
    if "laptop" in found and "gpu" in found and re.search(r"\blaptop gpus?\b|\blaptops?\b", text, re.IGNORECASE):
        found.remove("gpu")  # a laptop with an RTX chip is laptop news
    if "cpu" in found and re.search(r"\b(?:laptops?|tablets?|phones?|smartphones?|handhelds?|clamshell|pocket)\b", text, re.IGNORECASE):
        found.remove("cpu")
    if "headphones" in found and "earbuds" in found and re.search(r"airpods max", text, re.IGNORECASE):
        found.remove("earbuds")
    return found


def is_build(text: str) -> bool:
    return bool(_BUILD_NEWS.search(text))


def groups_in(text: str) -> list[str]:
    """News sections a headline belongs in."""
    groups = [CATEGORIES[key].group for key in categories_in(text)]
    if is_build(text):
        groups.append("pc")
    return list(dict.fromkeys(groups))


def group_of(category: str) -> str:
    return "pc" if category == BUILD else CATEGORIES[category].group
