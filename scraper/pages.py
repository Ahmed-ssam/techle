"""Read the price of a PC part on its own from its product page.

Stores publish product data for search engines, and many also list a second,
lower price for people who buy a whole computer. Only the price of the part
alone counts.
"""

import json
import re

from bs4 import BeautifulSoup

SOLD_OUT = ("OutOfStock", "SoldOut", "Discontinued", "PreOrder", "BackOrder")
NOT_NEW = ("Used", "Refurbished", "Damaged")
ALONE = re.compile(r"\bonly\b|alone|فقط|وحده", re.IGNORECASE)
WITH_MORE = re.compile(r"full|\bpc\b|build|bundle|\bwith\b|items|تجميع|جهاز|\bمع\b", re.IGNORECASE)
WITH_PC = re.compile(r"(?:full|with|for)[ -](?:\w+ )?(?:pc|build)\b", re.IGNORECASE)


class NotForSale(ValueError):
    """The page was read, and the product cannot be bought on its own now."""


def _as_list(value) -> list:
    return value if isinstance(value, list) else [value]


def _objects(node):
    """Every object inside a JSON-LD block, however deep."""
    if isinstance(node, list):
        for item in node:
            yield from _objects(item)
    elif isinstance(node, dict):
        yield node
        for value in node.values():
            if isinstance(value, (dict, list)):
                yield from _objects(value)


def _products(page: BeautifulSoup) -> list[dict]:
    products = []
    for block in page.find_all("script", type="application/ld+json"):
        try:
            items = list(_objects(json.loads(block.string or "", strict=False)))
        except ValueError:
            continue
        products += [item for item in items if {"Product", "ProductGroup"} & set(_as_list(item.get("@type")))]
    return products


def _offers(product: dict) -> list[dict]:
    """Each offer with its price, currency, stock and condition side by side.

    Stores often write the price a second time inside priceSpecification, where
    nothing says that the product is sold out, so that part is never read alone.
    """
    rows = []
    for entry in _as_list(product.get("offers")):
        if not isinstance(entry, dict):
            continue
        for offer in _as_list(entry.get("offers")) if entry.get("offers") else [entry]:
            details = next((item for item in _as_list(offer.get("priceSpecification")) if isinstance(item, dict)), {})
            rows.append(
                {
                    "price": offer.get("price") or offer.get("highPrice") or offer.get("lowPrice") or details.get("price"),
                    "currency": offer.get("priceCurrency") or details.get("priceCurrency"),
                    "stock": str(offer.get("availability") or entry.get("availability") or ""),
                    "condition": str(offer.get("itemCondition") or ""),
                }
            )
    return [row for row in rows if row["price"]]


def _choices(page: BeautifulSoup) -> list[tuple[str, float, bool]]:
    """The price options on the page: what is chosen, the price, and if it is in stock."""
    for form in page.select("form[data-product_variations]"):
        try:
            rows = json.loads(form["data-product_variations"])
        except ValueError:
            rows = None
        if not isinstance(rows, list):
            raise ValueError("the price options could not be read")
        return [
            (" ".join(str(value) for value in row["attributes"].values()), float(row["display_price"]), bool(row["is_in_stock"]))
            for row in rows
        ]
    return [
        (label.get_text(" ", strip=True), float(label.find("input")["data-price"]), True)
        for label in page.select("label:has(input[type=radio][data-price])")
    ]


def read_price(html: str, currency: str) -> float:
    """What the product on this page costs on its own, or ValueError with the reason."""
    page = BeautifulSoup(html, "html.parser")
    products = _products(page)
    if not products:
        # Some stores drop the product data when it is sold out, and only say so here.
        stock = page.find("meta", property="product:availability")
        if stock and "out" in str(stock.get("content", "")).lower():
            raise NotForSale("out of stock")
        raise ValueError("the page has no product data")

    prices, reason = [], "the page has no price"
    for product in products:
        # Options are products of their own on some sites, "RTX 5070 - DISCOUNT WITH FULL PC".
        if WITH_PC.search(str(product.get("name", ""))):
            reason = "sold only with a full PC"
            continue
        for offer in _offers(product):
            if any(word in offer["stock"] for word in SOLD_OUT):
                reason = "out of stock"
            elif any(word in offer["condition"] for word in NOT_NEW):
                reason = "not new"
            elif offer["currency"] != currency:
                raise ValueError(f"the price is in {offer['currency']}, not {currency}")
            else:
                try:
                    prices.append(float(str(offer["price"]).replace(",", "")))
                except ValueError:
                    reason = "the price is not a number"
        if prices:
            break  # the products after the first one are suggestions
    if not prices:
        raise NotForSale(reason)

    choices = _choices(page)
    if choices:
        # An option called "GPU only" settles it. Without one, leave out what needs other parts.
        alone = [(price, stocked) for text, price, stocked in choices if ALONE.search(text.replace("-", " "))]
        alone = alone or [(price, stocked) for text, price, stocked in choices if not WITH_MORE.search(text.replace("-", " "))]
        if not alone:
            raise NotForSale("sold only with a full PC")
        prices = [price for price, stocked in alone if stocked]
        if not prices:
            raise NotForSale("out of stock")
        return min(prices)
    return prices[0]
