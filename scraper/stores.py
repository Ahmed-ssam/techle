"""Read the product lists of the Egyptian stores, into data/products.json.

    python -m scraper.stores

Each store in data/stores.json has a reader for its kind of page. Lists are read
instead of single pages, so one request brings 20 to 100 products.

Many stores sell PC parts cheaper to people who buy a whole computer. That
price is never saved. When a part has several prices the highest one is kept,
which is the price of the part on its own, and when a list does not say which
price it shows, the product page is read (scraper/pages.py).
"""

import hashlib
import re
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timezone
from html import unescape
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from advisor.categories import PARTS, category_of
from advisor.data import DATA_DIR, Product, read_json, write_json
from scraper.pages import WITH_PC, read_price
from scraper.web import Fetcher

KEEP_DAYS = 10  # a product that no list shows any more goes away after this
MAX_PAGES = 12  # of one list
MAX_CHECKS = 90  # product pages read per store and run
# In EGP. Anything outside is a typo, a deposit or an accessory that slipped through.
SANE = {
    "phone": (2000, 250_000), "laptop": (7000, 600_000), "printer": (1500, 150_000), "headphones": (100, 80_000),
    "earbuds": (80, 40_000), "speaker": (100, 150_000), "keyboard": (80, 40_000), "mouse": (50, 25_000),
    "gpu": (2500, 500_000), "cpu": (1200, 120_000), "motherboard": (1500, 120_000), "ram": (400, 120_000),
    "storage": (400, 120_000), "psu": (400, 50_000), "case": (690, 50_000), "cooler": (300, 40_000),
    "desktop": (6000, 600_000),
}
_LETTERS = re.compile(r"[A-Za-z]")
_ARABIC = re.compile(r"[\u0600-\u06ff]")
_NOT_NEW = re.compile(r"\b(?:used|refurbished|renewed|open[- ]box|pre-?owned|imported used)\b", re.IGNORECASE)


@dataclass
class Row:
    """One product in a list, as the store wrote it."""

    name: str
    url: str
    price: float
    was: float | None = None
    section: str = ""
    unsure: bool = False  # the price may be the one for buyers of a whole computer


def amount(text: str) -> float | None:
    """1,299 or 1.299,00 or 1299.50, without knowing the store's style."""
    match = re.search(r"\d[\d.,]*", text)
    if not match:
        return None
    raw = match.group().rstrip(".,")
    if re.search(r"[.,]\d{1,2}$", raw):
        whole, cents = raw[: max(raw.rfind("."), raw.rfind(","))], raw[max(raw.rfind("."), raw.rfind(",")) + 1:]
        return float(re.sub(r"[.,]", "", whole) + "." + cents)
    return float(re.sub(r"[.,]", "", raw))


def _soup(fetcher: Fetcher, url: str) -> BeautifulSoup:
    return BeautifulSoup(fetcher.get(url).text, "html.parser")


def _walk(fetcher: Fetcher, first: str, address, read) -> Iterator[Row]:
    """Rows of a list and its next pages, until a page brings nothing new."""
    seen: set[str] = set()
    for number in range(1, MAX_PAGES + 1):
        try:
            rows = read(_soup(fetcher, first if number == 1 else address(first, number)))
        except ValueError as error:
            if number == 1:
                print(f"{first}: {error}")
            return
        new = [row for row in rows if row.url not in seen]
        if not new:
            return
        seen.update(row.url for row in new)
        yield from new


def read_woo_api(fetcher: Fetcher, store: dict) -> Iterator[Row]:
    """WooCommerce shops publish their products as JSON for their own pages."""
    for number in range(1, 40):
        items = fetcher.get(f"{store['root']}/wp-json/wc/store/v1/products?per_page=100&page={number}").json()
        for item in items:
            prices = item["prices"]
            if not item["is_in_stock"] or not item.get("is_purchasable", True):
                continue
            unit = 10 ** prices["currency_minor_unit"]
            span = prices.get("price_range") or {}
            high = float(span.get("max_amount") or prices["price"] or 0) / unit
            was = float(prices.get("regular_price") or 0) / unit
            yield Row(
                name=unescape(item["name"]),
                url=item["permalink"],
                price=high,
                was=was if not span and was > high else None,
                section=" ".join(unescape(group["name"]) for group in item["categories"]),
            )
        if len(items) < 100:
            return


def _magento(page: BeautifulSoup, section: str) -> list[Row]:
    rows = []
    for item in page.select("li.product-item"):
        link, final = item.select_one("a.product-item-link"), item.select_one("[data-price-type=finalPrice]")
        if not link or not final or item.select_one(".stock.unavailable"):
            continue
        old = item.select_one("[data-price-type=oldPrice]")
        rows.append(
            Row(
                name=link.get_text(" ", strip=True), url=link["href"].split("?")[0], price=float(final["data-price-amount"]),
                was=float(old["data-price-amount"]) if old else None, section=section,
            )
        )
    return rows


def read_magento(fetcher: Fetcher, store: dict) -> Iterator[Row]:
    for section, addresses in store["pages"].items():
        for address in addresses:
            yield from _walk(fetcher, address, lambda url, number: f"{url}?p={number}", lambda page: _magento(page, section))


def _woo_html(page: BeautifulSoup, section: str) -> list[Row]:
    rows = []
    for item in page.select(".product.type-product"):
        link = item.select_one(".name, .woocommerce-loop-product__title, .product-title")
        address, price = item.select_one("a[href*='/product/']"), item.select_one(".price")
        if "outofstock" in item.get("class", []) or not link or not address or not price:
            continue
        old = price.select_one("del")
        if old:
            old = old.extract()
        for hidden in price.select(".screen-reader-text"):
            hidden.decompose()
        values = [value for part in price.select(".amount") if (value := amount(part.get_text()))]
        if not values:
            continue
        badges = " ".join(badge.get_text(" ", strip=True) for badge in item.select(".badge"))
        rows.append(
            Row(
                name=link.get_text(" ", strip=True), url=address["href"], price=max(values),
                was=amount(old.get_text()) if old and len(values) == 1 else None, section=section,
                unsure=len(set(values)) == 1 and bool(re.search(r"full\s*pc", badges, re.IGNORECASE)),
            )
        )
    return rows


def read_woo_html(fetcher: Fetcher, store: dict) -> Iterator[Row]:
    for section, addresses in store["pages"].items():
        for address in addresses:
            yield from _walk(fetcher, address, lambda url, number: f"{url}page/{number}/", lambda page: _woo_html(page, section))


def _elnour(page: BeautifulSoup, section: str) -> list[Row]:
    rows = []
    for item in page.select("article"):
        link = item.select_one("h3 a[href*='/product/']")
        text = item.get_text(" ", strip=True)
        prices = [value for raw in re.findall(r"[\d.,]+(?=\s*EGP)", text) if (value := amount(raw))]
        if not link or not prices or re.search(r"out of stock|read more", text, re.IGNORECASE):
            continue
        old = item.select_one("del, s, .line-through")
        was = amount(old.get_text()) if old else None
        now = [value for value in prices if value != was] or prices
        rows.append(
            Row(
                name=link.get_text(" ", strip=True), url=urljoin("https://elnour-tech.com", link["href"]), price=max(now),
                was=was, section=section, unsure="select options" in text.lower() and len(set(now)) == 1,
            )
        )
    return rows


def read_elnour(fetcher: Fetcher, store: dict) -> Iterator[Row]:
    for section, addresses in store["pages"].items():
        for address in addresses:
            yield from _walk(fetcher, address, lambda url, number: f"{url}page/{number}/", lambda page: _elnour(page, section))


def _sigma(page: BeautifulSoup) -> list[Row]:
    # "Home Laptops Sort by": the trail above the list names the section.
    trail = re.search(r"\bHome (.{2,60}?) Sort by\b", page.get_text(" ", strip=True))
    section, rows = trail.group(1) if trail else "", []
    for link in page.select("a[title][href*='item?id=']"):
        box = link.parent
        price = next((value for part in box.select("p") if "EGP" in part.get_text() and (value := amount(part.get_text()))), None)
        if price is None or re.search(r"out of stock|sold out", box.parent.get_text(" "), re.IGNORECASE):
            continue
        # The list does not say whether a part costs this much on its own.
        rows.append(Row(name=link["title"], url=urljoin("https://sigma-computer.com", link["href"]), price=price, section=section, unsure=True))
    return rows


def read_sigma(fetcher: Fetcher, store: dict) -> Iterator[Row]:
    """Every English category page in the sitemap. The first page of each shows what is in stock."""
    addresses = re.findall(r"<loc>\s*([^<\s]+/en/category/[^<\s]+)", fetcher.get(store["sitemap"]).text)
    seen: set[str] = set()
    for address in addresses[: store.get("max_lists", 150)]:
        try:
            rows = _sigma(_soup(fetcher, address))
        except ValueError as error:
            print(f"{store['store']}: {error}: {address}")
            continue
        yield from (row for row in rows if row.url not in seen)
        seen.update(row.url for row in rows)


READERS = {
    "woo_api": read_woo_api, "woo_html": read_woo_html, "magento": read_magento, "elnour": read_elnour, "sigma": read_sigma,
}


def _too_cheap(name: str, category: str, price: float) -> bool:
    """A laptop with an RTX 5080 for the price of a phone is a deposit or a typo."""
    chip = re.search(r"\brtx ?\d0([5-9])0\b", name, re.IGNORECASE)
    return category == "laptop" and chip is not None and price < {"5": 30_000, "6": 35_000, "7": 45_000, "8": 70_000, "9": 90_000}[chip.group(1)]


def to_product(row: Row, store: str, today: date) -> Product | None:
    """The product behind a row, or None when the hub does not cover it."""
    name = " ".join(unescape(row.name).replace("™", "").replace("®", "").replace("\ufeff", "").split())
    if WITH_PC.search(name) or _NOT_NEW.search(name) or len(_ARABIC.findall(name)) > len(_LETTERS.findall(name)):
        return None
    category = category_of(name, row.section)
    if category is None or not SANE[category][0] <= row.price <= SANE[category][1]:
        return None
    if _too_cheap(name, category, row.price):
        return None
    was = row.was if row.was and row.price < row.was <= 2.5 * row.price else None
    return Product(
        id="P" + hashlib.sha256(row.url.encode()).hexdigest()[:6],
        category=category, name=name[:180], store=store, price=round(row.price), was=was and round(was), url=row.url, seen_on=today,
    )


def read_store(store: dict, today: date, fetcher: Fetcher | None = None) -> list[Product]:
    """Everything one store sells that the hub covers. A store that fails returns what was read so far."""
    fetcher, name = fetcher or Fetcher(), store["store"]
    products: dict[str, Product] = {}
    checks = dropped = 0
    try:
        for row in READERS[store["reader"]](fetcher, store):
            product = to_product(row, name, today)
            if product is None or product.id in products:
                continue
            if row.unsure and product.category in PARTS:
                if checks >= MAX_CHECKS:
                    dropped += 1
                    continue
                checks += 1
                try:
                    alone = read_price(fetcher.get(row.url).text, "EGP")
                except ValueError:
                    dropped += 1
                    continue
                product = product.model_copy(update={"price": round(alone), "was": None})
            products[product.id] = product
    except (ValueError, KeyError) as error:
        print(f"{name}: stopped early: {error}")
    print(f"{name}: {len(products)} products, {checks} pages checked, {dropped} parts left out", flush=True)
    return list(products.values())


def merge(old: list[Product], new: list[Product], today: date) -> list[Product]:
    """New prices replace old ones. A store that could not be read keeps its products for a few days."""
    fresh = {item.id for item in new}
    counts: dict[str, int] = {}
    for item in new:
        counts[item.store] = counts.get(item.store, 0) + 1
    before: dict[str, int] = {}
    for item in old:
        before[item.store] = before.get(item.store, 0) + 1
    # When a store was read well, what it no longer lists is sold out.
    complete = {store for store, count in counts.items() if count >= 0.6 * before.get(store, 0)}
    kept = [
        item for item in old
        if item.id not in fresh and item.store not in complete and (today - item.seen_on).days <= KEEP_DAYS
    ]
    return sorted([*kept, *new], key=lambda item: (item.category, item.store, item.url))


def main() -> None:
    today = datetime.now(timezone.utc).date()
    stores = read_json(DATA_DIR / "stores.json", [])
    with ThreadPoolExecutor(max_workers=8) as pool:
        new = [item for found in pool.map(lambda store: read_store(store, today), stores) for item in found]
    path = DATA_DIR / "products.json"
    products = merge([Product(**row) for row in read_json(path, [])], new, today)
    write_json(path, [item.model_dump(mode="json", exclude_none=True) for item in products])
    print(f"{len(new)} products read, {len(products)} saved.")


if __name__ == "__main__":
    main()
