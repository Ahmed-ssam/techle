"""The data the agents work on: products, graphics card specs and articles, read from data/."""

import json
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

DATA_DIR = Path(__file__).resolve().parents[1] / "data"

Kind = Literal["news", "review", "guide", "launch", "leak"]


class Product(BaseModel):
    """One product as one store sells it."""

    id: str
    category: str
    name: str
    store: str
    price: float = Field(gt=0)
    was: float | None = None  # the store's own regular price, when it shows a discount
    url: str
    seen_on: date

    @property
    def discount_pct(self) -> int:
        return round(100 * (1 - self.price / self.was)) if self.was and self.was > self.price else 0


class Card(BaseModel):
    """What we know about one graphics chip. Performance is relative, the RTX 5090 is 100."""

    id: str
    name: str
    brand: str
    vram_gb: int = Field(gt=0)
    power_w: int = Field(gt=0)
    msrp_usd: float = Field(gt=0)
    spec_url: str
    gaming: dict[str, float]
    blender: float = Field(gt=0)


class Market(BaseModel):
    """Where the user buys. All amounts in the app are in this currency."""

    country_name: str = "Egypt"
    currency: str = "EGP"
    usd_rate: float = Field(default=1.0, gt=0)  # one dollar in the local currency
    rate_date: date | None = None
    rate_url: str = ""

    def money(self, value: float) -> str:
        return f"{self.currency} {value:,.0f}"

    def from_usd(self, value: float) -> float:
        return float(round(value * self.usd_rate))


class Article(BaseModel):
    """A post on a news site: a headline, a short excerpt and a link."""

    id: str
    title: str
    url: str
    source: str
    published: date
    at: datetime | None = None  # the exact time, when the feed has one
    image: str = ""  # the picture the site offers with the story, shown from its own address
    excerpt: str = ""
    kind: Kind = "news"
    groups: list[str] = Field(default_factory=list)


class Store(BaseModel):
    """Everything the app knows, loaded once."""

    products: list[Product] = Field(default_factory=list)
    articles: list[Article] = Field(default_factory=list)
    cards: list[Card] = Field(default_factory=list)
    market: Market = Field(default_factory=Market)
    performance_source: dict[str, str] = Field(default_factory=dict)

    def product(self, product_id: str | None) -> Product | None:
        return next((item for item in self.products if item.id == product_id), None)

    def in_category(self, category: str) -> list[Product]:
        return [item for item in self.products if item.category == category]


def read_json(path: Path, default):
    """Read a JSON file, or return the default when it does not exist yet."""
    if not path.is_file():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    """Write through a temporary file, so a crash never leaves half a file.

    A list gets one line per entry, so the daily update changes only the lines that changed.
    """
    if isinstance(data, list):
        text = "[\n" + ",\n".join(json.dumps(item, ensure_ascii=False) for item in data) + "\n]\n"
    else:
        text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(text, encoding="utf-8", newline="\n")
    temporary.replace(path)


def load_store(data_dir: Path = DATA_DIR) -> Store:
    chips = read_json(data_dir / "graphics_cards.json", {})
    return Store(
        products=read_json(data_dir / "products.json", []),
        articles=read_json(data_dir / "articles.json", []),
        cards=chips.get("cards", []),
        market=read_json(data_dir / "market.json", {}),
        performance_source=chips.get("performance_source", {}),
    )
