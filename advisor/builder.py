"""Putting a PC together from parts the stores have now.

Every part is checked against the others: the board fits the processor and the
memory, the power supply is strong enough, the case takes the board. A part
whose name does not say enough to check it is not used.
"""

import re
from datetime import date
from itertools import islice

from pydantic import BaseModel

from advisor.data import Card, Product, Store
from advisor.search import is_stale
from advisor.specs import card_of

LABELS = {
    "cpu": "Processor", "cooler": "Cooler", "motherboard": "Motherboard", "ram": "Memory", "gpu": "Graphics card",
    "storage": "SSD", "psu": "Power supply", "case": "Case",
}
# Board chipsets of each socket. LGA 1700 boards take DDR4 or DDR5, so their name has to say which.
_CHIPSETS = (
    (r"\b[abx](?:320|350|370|450|470|520|550|570)", "AM4", 4),
    (r"\b[abx](?:620|650|670|840|850|870)", "AM5", 5),
    (r"\b[hbz](?:610|660|670|690|760|770|790)", "LGA1700", 0),
    (r"\b[hbz](?:810|860|890)", "LGA1851", 5),
)
_SOCKET_DDR = {"AM4": {4}, "AM5": {5}, "LGA1700": {4, 5}, "LGA1851": {5}}
_WORK = {"gaming", "design", "ai"}  # uses that need a graphics card


class Part(BaseModel):
    kind: str
    product: Product


class Build(BaseModel):
    """A complete PC, with the reason each check passed."""

    id: str
    title: str
    parts: list[Part]
    watts: int = 0  # what the parts draw, by our estimate

    @property
    def total(self) -> float:
        return sum(part.product.price for part in self.parts)

    def part(self, kind: str) -> Product | None:
        return next((part.product for part in self.parts if part.kind == kind), None)


class Cpu(BaseModel):
    product: Product
    socket: str
    level: float  # rough order among processors, not a benchmark
    watts: int
    graphics: bool  # can show a picture without a graphics card
    boxed: bool  # comes with a cooler


def read_cpu(product: Product) -> Cpu | None:
    name = product.name.lower()
    boxed = "tray" not in name and not re.search(r"without (?:fan|cooler)|no (?:fan|cooler)", name) or bool(re.search(r"with .*(?:fan|cooler)|tray ?\+ ?fan", name))
    if match := re.search(r"ryzen ([3579]) (?:pro )?-?(\d)(\d{3})(x3d2?|xt|x|gt?|f)?\b", name):
        tier, generation, suffix = int(match[1]), int(match[2]), match[4] or ""
        socket = "AM4" if generation <= 5 else "AM5"
        base = {1: 25, 2: 32, 3: 42, 4: 45, 5: 57, 7: 75, 8: 67, 9: 82}.get(generation)
        if base is None:
            return None
        level = base + {3: -12, 5: 0, 7: 5, 9: 7}[tier] + (18 if "x3d" in suffix else 0) - (5 if match[3][0] == "5" and suffix != "x" else 0)
        watts = 120 if "x3d" in suffix or tier == 9 or suffix == "x" and tier >= 7 else 88
        graphics = suffix.startswith("g") or socket == "AM5" and suffix != "f" and generation != 8
        return Cpu(product=product, socket=socket, level=level, watts=watts, graphics=graphics, boxed=boxed and not suffix.startswith("x"))
    if match := re.search(r"ultra ([579]) (?:processor )?-?2(\d\d)(k|kf|f)?\b", name):
        tier, suffix = int(match[1]), match[3] or ""
        fast = suffix.startswith("k")
        return Cpu(
            product=product, socket="LGA1851", level=74 + {5: 0, 7: 6, 9: 8}[tier] + (4 if fast else 0), watts=180 if fast else 121,
            graphics="f" not in suffix, boxed=boxed and not fast,
        )
    if match := re.search(r"\bi([3579])[ -]?1([234])(\d{3})(kf|ks|k|f|t)?\b", name):
        tier, generation, suffix = int(match[1]), int(match[2]), match[4] or ""
        fast = suffix.startswith("k")
        level = {2: 62, 3: 67, 4: 69}[generation] + {3: -10, 5: 0, 7: 10, 9: 13}[tier] + (8 if fast else 0)
        return Cpu(
            product=product, socket="LGA1700", level=level, watts=190 if fast else 120 if tier < 7 else 160,
            graphics="f" not in suffix, boxed=boxed and not fast,
        )
    return None


def read_board(product: Product) -> tuple[str, int, str] | None:
    """Socket, memory generation and size of a motherboard."""
    name = product.name.lower()
    for pattern, socket, ddr in _CHIPSETS:
        match = re.search(pattern + r"([a-z]*)", name)
        if not match:
            continue
        if not ddr:
            said = re.search(r"\b(?:ddr ?|d)([45])\b", name)
            if not said:
                return None
            ddr = int(said.group(1))
        size = "itx" if "itx" in name or match.group(1).startswith("i") else "matx" if match.group(1).startswith("m") or re.search(r"m-?atx|micro", name) else "atx"
        return socket, ddr, size
    return None


def read_ram(product: Product) -> tuple[int, int] | None:
    """DDR generation and total GB of a memory kit."""
    name = product.name.lower()
    ddr = re.search(r"ddr ?([45])", name)
    kit = re.search(r"\b([24]) ?x ?(\d{1,2}) ?g|\b(\d{1,2}) ?gb? ?(?:x|\*) ?([24])\b", name)
    if kit:
        size = int(kit[1]) * int(kit[2]) if kit[1] else int(kit[3]) * int(kit[4])
    else:
        sizes = [int(value) for value in re.findall(r"\b(\d{1,3}) ?gb?\b", name) if int(value) in (8, 16, 24, 32, 48, 64, 96)]
        size = max(sizes, default=0)
    return (int(ddr.group(1)), size) if ddr and size else None


def read_drive(product: Product) -> int:
    """GB of an SSD, 0 for a hard disk or an unknown size."""
    name = product.name.lower()
    if re.search(r"hdd|hard ?d|barracuda|skyhawk|rpm", name):
        return 0
    match = re.search(r"\b(\d+(?:\.\d)?) ?(tb|gb)\b", name)
    return round(float(match.group(1)) * (1000 if match.group(2) == "tb" else 1)) if match else 0


def read_psu(product: Product) -> int:
    """Watts of a power supply, 0 for a case that is sold with one."""
    if re.search(r"\+ ?psu|with psu|\bcase\b", product.name.lower()):
        return 0
    values = [int(value) for value in re.findall(r"(?<!\d)(\d{3,4}) ?w\b", product.name.lower())]
    return max((value for value in values if 300 <= value <= 2200), default=0)


def fits_case(case: Product, board_size: str) -> bool:
    name = case.name.lower()
    if re.search(r"\bitx\b|mini-itx", name) and not re.search(r"atx", name):
        return board_size == "itx"
    if re.search(r"m-?atx|micro|\bmini\b|\bnano\b", name) and not re.search(r"e-atx|mid|full tower|(?<!m-)(?<!m)(?<!micro-)(?<!micro )\batx\b", name):
        return board_size != "atx"
    return True


def _by_price(products: list[Product]) -> list[Product]:
    return sorted(products, key=lambda item: item.price)


class Parts:
    """The parts on sale today, read once."""

    def __init__(self, store: Store, today: date):
        def fresh(kind: str) -> list[Product]:
            return [item for item in store.in_category(kind) if not is_stale(item, today)]

        cpus = [cpu for item in fresh("cpu") if (cpu := read_cpu(item))]
        best: dict[tuple, Cpu] = {}
        for cpu in sorted(cpus, key=lambda cpu: cpu.product.price):
            best.setdefault((cpu.socket, cpu.level, cpu.graphics), cpu)
        self.cpus = list(best.values())
        chips: dict[str, tuple[Card, Product]] = {}
        for item in _by_price(fresh("gpu")):
            card = card_of(item.name, store.cards)
            if card:
                chips.setdefault(card.id, (card, item))
        self.gpus = list(chips.values())
        # Everything else is sorted by price, so the first part that fits is the cheapest one.
        self.boards = [(*read, item) for item in _by_price(fresh("motherboard")) if (read := read_board(item))]
        self.kits = [(*read, item) for item in _by_price(fresh("ram")) if (read := read_ram(item))]
        self.drives = [(size, item) for item in _by_price(fresh("storage")) if (size := read_drive(item)) >= 480]
        self.supplies = [(watts, item) for item in _by_price(fresh("psu")) if (watts := read_psu(item))]
        self.coolers = [item for item in _by_price(fresh("cooler")) if re.search(r"cool|\d{3}", item.name, re.IGNORECASE)]
        cases = _by_price(fresh("case"))
        self.cases = {size: next((item for item in cases if fits_case(item, size)), None) for size in ("itx", "matx", "atx")}
        self._around: dict[tuple, tuple[list[Part], int] | None] = {}

    def around(self, cpu: Cpu, gpu: tuple[Card, Product] | None, ram: int, drive: int) -> tuple[list[Part], int] | None:
        """The cheapest compatible parts around a processor and a graphics card, and the watts they draw."""
        key = (cpu.product.id, gpu[0].id if gpu else "", ram, drive)
        if key not in self._around:
            self._around[key] = self._cheapest(cpu, gpu, ram, drive)
        return self._around[key]

    def _cheapest(self, cpu: Cpu, gpu: tuple[Card, Product] | None, ram: int, drive: int) -> tuple[list[Part], int] | None:
        watts = cpu.watts + (gpu[0].power_w if gpu else 0) + 75
        options = []
        for ddr in _SOCKET_DDR[cpu.socket]:
            # A board of the lowest class starves a fast processor.
            weak = r"\b(?:a520|a620|h610|h810)" if cpu.watts > 125 or cpu.level >= 90 else r"$^"
            kit = next((item for generation, size, item in self.kits if generation == ddr and size == ram), None)
            if kit is None:
                continue
            boards = (row for row in self.boards if row[0] == cpu.socket and row[1] == ddr and not re.search(weak, row[3].name.lower()))
            for board in islice(boards, 3):
                case = self.cases[board[2]]
                if case:
                    options.append((board[3].price + kit.price + case.price, board[3], kit, case))
        ssd = next((item for size, item in self.drives if size >= drive), None)
        supply = next((item for rated, item in self.supplies if rated >= watts * 1.35), None)
        cooler = None
        if not cpu.boxed:
            floor = 1500 if cpu.watts >= 180 else 800 if cpu.watts >= 120 else 400
            cooler = next((item for item in self.coolers if item.price >= floor), None)
        if not options or not ssd or not supply or (not cpu.boxed and not cooler):
            return None
        _, board, kit, case = min(options, key=lambda option: option[0])
        chosen = {
            "cpu": cpu.product, "cooler": cooler, "motherboard": board, "ram": kit, "gpu": gpu[1] if gpu else None,
            "storage": ssd, "psu": supply, "case": case,
        }
        return [Part(kind=kind, product=item) for kind, item in chosen.items() if item], watts


def _strength(gpu: tuple[Card, Product] | None, use: str) -> float:
    if gpu is None:
        return 0.0
    card = gpu[0]
    if use == "ai":
        return card.vram_gb * 3 + card.blender / 1000
    if use == "design":
        return card.blender / 150
    return card.gaming["1440p"]


def best_build(parts: Parts, budget: float, use: str, build_id: str, title: str, without: str = "") -> Build | None:
    """The strongest PC within the budget. without leaves out processors of one maker."""
    graphics = [gpu for gpu in parts.gpus if gpu[1].price < budget] if use in _WORK else []
    choices: list[tuple] = [*graphics, None]
    ranked = []
    for gpu in choices:
        for cpu in parts.cpus:
            if gpu is None and not cpu.graphics or without and without.lower() in cpu.product.name.lower():
                continue
            strength = _strength(gpu, use)
            need = 48 + 0.4 * (gpu[0].gaming["1440p"] if gpu else 0)
            if gpu and (cpu.level < need or cpu.product.price > 0.75 * gpu[1].price):
                continue
            extra = min(cpu.level - need, 20) * (0.25 if gpu else 1.0)
            ranked.append((strength + extra, gpu, cpu))
    ranked.sort(key=lambda row: row[0], reverse=True)
    # Editing and AI need memory more than a faster card, so 16 GB is only the last resort there.
    rounds = [((32, 960), (32, 480)), ((16, 960), (16, 480))] if use in ("design", "ai") else [((32, 960), (16, 960), (16, 480))]
    for wishes in rounds:
        for _, gpu, cpu in ranked:
            for ram, drive in wishes:
                found = parts.around(cpu, gpu, ram, drive)
                if found and sum(part.product.price for part in found[0]) <= budget:
                    return Build(id=build_id, title=title, parts=found[0], watts=found[1])
    return None


def builds_for(store: Store, today: date, budget: float | None, use: str) -> list[Build]:
    """Up to three builds: the strongest, a cheaper one, and one with the other maker's processor."""
    parts = Parts(store, today)
    if budget is None:
        budget = 75_000 if use in _WORK else 35_000
    use = use if use in _WORK else "office"
    first = best_build(parts, budget, use, "B1", "Strongest in this budget")
    if first is None:
        return []
    builds = [first]
    cheaper = best_build(parts, first.total * 0.82, use, "B2", "Cheaper")
    if cheaper and bool(cheaper.part("gpu")) == bool(first.part("gpu")):
        builds.append(cheaper)
    maker = "ryzen" if "ryzen" in first.part("cpu").name.lower() else "intel"
    other = best_build(parts, budget, use, "B3", "With an Intel processor" if maker == "ryzen" else "With an AMD processor", without=maker)
    if other and bool(other.part("gpu")) == bool(first.part("gpu")):
        builds.append(other)
    return builds
