"""The collectors, against pages served from memory. No test touches the network."""

import json
from datetime import date, timedelta

import httpx
import pytest
from shop import STORE, TODAY, item, story

from advisor.data import Market
from scraper import news, rates, stores
from scraper.pages import NotForSale, read_price
from scraper.stores import Row, amount, merge, read_store, to_product
from scraper.web import Fetcher


def fetcher(pages, robots="User-agent: *\nAllow: /", robots_status=200):
    def handle(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(robots_status, text=robots)
        body = pages.get(str(request.url))
        return httpx.Response(200, text=body) if body is not None else httpx.Response(404)

    return Fetcher(httpx.Client(transport=httpx.MockTransport(handle)), pause=0)


def product(name="MSI GeForce RTX 5070 Ventus 12GB", extra="", **offer):
    offer = {"@type": "Offer", "price": "49500", "priceCurrency": "EGP", "availability": "https://schema.org/InStock"} | offer
    data = {"@graph": [{"@type": "Product", "name": name, "offers": offer}]}
    return f'<html><script type="application/ld+json">{json.dumps(data)}</script>{extra}</html>'


def options(*rows):
    """The price options of a WooCommerce page: (choice, price, in stock)."""
    data = [{"attributes": {"attribute_pa_x": name}, "display_price": price, "is_in_stock": stock} for name, price, stock in rows]
    return f"<form data-product_variations='{json.dumps(data)}'></form>"


# ---------- fetching ----------


def test_robots_txt_is_respected():
    page = "https://shop.test/a"
    with pytest.raises(ValueError, match="does not allow"):
        fetcher({page: "x"}, "User-agent: *\nDisallow: /").get(page)
    with pytest.raises(ValueError, match="could not be read"):
        fetcher({page: "x"}, robots_status=503).get(page)
    assert fetcher({page: "x"}, robots_status=404).get(page).text == "x"


@pytest.mark.parametrize("url", ["ftp://shop.test/a", "file:///etc/passwd", "shop"])
def test_only_web_addresses_are_fetched(url):
    with pytest.raises(ValueError, match="not a valid"):
        fetcher({}).get(url)


# ---------- one product page ----------


def test_price_is_read_from_product_data():
    assert read_price(product(), "EGP") == 49500
    assert read_price(product(price=None, lowPrice="51,049.00"), "EGP") == 51049


@pytest.mark.parametrize(
    "html",
    [
        "<html></html>", product(itemCondition="https://schema.org/UsedCondition"), product(availability="https://schema.org/OutOfStock"),
        product(priceCurrency="USD"), product(price="call us"),
    ],
)
def test_a_wrong_price_is_never_saved(html):
    with pytest.raises(ValueError):
        read_price(html, "EGP")


def test_the_price_with_a_full_pc_is_not_the_price_of_the_part():
    assert read_price(product(extra=options(("card-only", 58500, True), ("full-pc", 50500, True))), "EGP") == 58500
    assert read_price(product(extra=options(("black", 51000, True), ("white", 50000, False))), "EGP") == 51000
    for only in (options(("full-pc", 50500, True)), options(("card-only", 58500, False), ("full-pc", 50500, True))):
        with pytest.raises(NotForSale):
            read_price(product(extra=only), "EGP")


# ---------- store lists ----------


@pytest.mark.parametrize("text,value", [("EGP 1,299", 1299), ("1.299,00 EGP", 1299), ("1299.50", 1299.5), ("52,000.00", 52000), ("sold", None)])
def test_amounts_in_any_style(text, value):
    assert amount(text) == value


@pytest.mark.parametrize(
    "row",
    [
        Row("Lenovo Legion Pro 7 RTX 5080", "https://x.test/1", 26_000, section="Laptops"),  # a deposit or a typo
        Row("Apple iPhone 15 Used", "https://x.test/2", 30_000, section="phone"),
        Row("Apple iPhone 17 256GB", "https://x.test/3", 17, section="phone"),
        Row("Gaming chair", "https://x.test/4", 9_000, section="chairs"),
        Row("RTX 5070 with full PC", "https://x.test/5", 40_000, section="Graphics cards"),
        Row("هاتف ابل ايفون", "https://x.test/6", 60_000, section="phone"),
    ],
)
def test_rows_that_are_left_out(row):
    assert to_product(row, "Shop", TODAY) is None


def test_a_row_becomes_a_product():
    found = to_product(Row("Samsung Galaxy A57&trade; 5G ", "https://x.test/1", 25_000, was=31_000, section="phone"), "Shop", TODAY)
    assert (found.category, found.name, found.price, found.discount_pct) == ("phone", "Samsung Galaxy A57 5G", 25_000, 19)
    assert to_product(Row("Samsung Galaxy A57", "https://x.test/1", 25_000, was=90_000, section="phone"), "Shop", TODAY).was is None


def test_magento_lists():
    def entry(name, price, old=""):
        return (
            f'<li class="product-item"><a class="product-item-link" href="https://m.test/{name}?x=1">{name}</a>'
            f'<span data-price-type="finalPrice" data-price-amount="{price}"></span>{old}</li>'
        )

    old = '<span data-price-type="oldPrice" data-price-amount="12000"></span>'
    pages = {
        "https://m.test/phones.html": entry("Galaxy-A18-Phone", 9000, old) + entry("Oppo-A6-Phone", 8000),
        "https://m.test/phones.html?p=2": entry("Oppo-A6-Phone", 8000),  # past the end the last page comes again
    }
    found = read_store({"store": "M", "reader": "magento", "pages": {"phone": ["https://m.test/phones.html"]}}, TODAY, fetcher(pages))
    assert [(part.price, part.was) for part in found] == [(9000, 12000), (8000, None)]
    assert found[0].url == "https://m.test/Galaxy-A18-Phone"


def woo(name, price, high=None, stock=True, section="Processors"):
    prices = {"price": str(price * 100), "regular_price": str(price * 100), "currency_minor_unit": 2}
    prices["price_range"] = {"min_amount": str(price * 100), "max_amount": str(high * 100)} if high else None
    return {"name": name, "permalink": f"https://w.test/{name}", "is_in_stock": stock, "prices": prices, "categories": [{"name": section}]}


def test_woocommerce_lists_keep_the_price_of_the_part_alone():
    rows = [woo("AMD Ryzen 5 7600", 10_000, high=11_000), woo("AMD Ryzen 7 7700", 15_000, stock=False)]
    pages = {"https://w.test/wp-json/wc/store/v1/products?per_page=100&page=1": json.dumps(rows)}
    found = read_store({"store": "W", "reader": "woo_api", "root": "https://w.test"}, TODAY, fetcher(pages))
    assert [(part.name, part.price, part.category) for part in found] == [("AMD Ryzen 5 7600", 11_000, "cpu")]


def test_an_unsure_price_is_checked_on_the_product_page():
    def entry(name):
        return (
            f'<div class="product type-product"><span class="badge">Full PC offer</span><a href="https://b.test/product/{name}/">'
            f'<span class="name">{name} GeForce RTX 5070 Graphics Card</span></a><span class="price"><span class="amount">45,000 EGP</span></span></div>'
        )

    pages = {
        "https://b.test/gpus/": entry("MSI") + entry("ASUS"),
        "https://b.test/product/MSI/": product(extra=options(("card-only", 49_000, True), ("full-pc", 45_000, True))),
        "https://b.test/product/ASUS/": product(extra=options(("full-pc", 45_000, True))),
    }
    found = read_store({"store": "B", "reader": "woo_html", "pages": {"Graphics cards": ["https://b.test/gpus/"]}}, TODAY, fetcher(pages))
    assert [(part.name[:3], part.price) for part in found] == [("MSI", 49_000)]


def test_a_store_that_is_down_does_not_stop_the_run():
    assert read_store({"store": "W", "reader": "woo_api", "root": "https://down.test"}, TODAY, fetcher({})) == []


def test_merge_keeps_a_store_that_failed_and_drops_what_is_sold_out():
    old = [item("a", "mouse", "A", 100, "One"), item("b", "mouse", "B", 100, "One"), item("c", "mouse", "C", 100, "Two"),
           item("d", "mouse", "D", 100, "Three", seen_on=TODAY - timedelta(days=30))]
    new = [item("a", "mouse", "A", 90, "One"), item("e", "mouse", "E", 70, "One")]
    assert {(part.id, part.price) for part in merge(old, new, TODAY)} == {("Pa", 90), ("Pe", 70), ("Pc", 100)}


def test_every_store_has_a_reader():
    listed = json.loads((stores.DATA_DIR / "stores.json").read_text(encoding="utf-8"))
    assert listed and all(store["reader"] in stores.READERS for store in listed)


# ---------- news ----------


def feed(*entries):
    items = "".join(
        f"<item><title>{title}</title><link>{link}</link><description>{text}</description><pubDate>{day}</pubDate></item>" for title, link, text, day in entries
    )
    return f'<?xml version="1.0"?><rss version="2.0"><channel>{items}</channel></rss>'.encode()


def test_only_stories_about_covered_products_are_kept():
    day = "Thu, 24 Dec 2026 10:00:00 GMT"
    found = news.parse_feed(
        feed(
            ("Samsung Galaxy S27 leaks again", "https://n.test/1", "&lt;p&gt;A &lt;b&gt;leak&lt;/b&gt;.&lt;/p&gt;", day),
            ("Netflix has a new show", "https://n.test/2", "", day),
            ("Save $122 off this laptop", "https://n.test/3", "", day),
            ("Logitech G502 X mouse review", "javascript:alert(1)", "", day),
            ("Sony WH-1000XM7 headphones review", "https://n.test/5", "", "Fri, 01 Jan 2027 10:00:00 GMT"),
        ),
        "Site", TODAY,
    )
    assert [(article.url[-1], article.kind, article.groups) for article in found] == [("1", "leak", ["phones"]), ("5", "review", ["headphones"])]
    assert found[0].excerpt == "A leak." and found[1].published == TODAY


def test_a_story_keeps_its_picture_and_time():
    xml = """<?xml version="1.0"?><rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel>
    <item><title>Samsung Galaxy S27 announced</title><link>https://news.test/1</link><pubDate>Thu, 24 Dec 2026 10:30:00 GMT</pubDate>
    <media:content url="https://cdn.mos.cms.futurecdn.net/abc-1920-80.jpg" type="image/jpeg"/></item>
    <item><title>Apple iPhone 20 leaks</title><link>https://news.test/2</link><pubDate>Thu, 24 Dec 2026 09:00:00 GMT</pubDate>
    <description>&lt;img src="https://fdn.gsmarena.com/imgroot/news/x/-184x111/a.jpg"&gt; Text</description></item>
    <item><title>Google Pixel 11 review</title><link>https://news.test/3</link><pubDate>Thu, 24 Dec 2026 08:00:00 GMT</pubDate>
    <description>&lt;img src="http://plain.test/a.jpg"&gt;</description></item></channel></rss>""".encode()
    first, second, third = news.parse_feed(xml, "Site", date(2026, 12, 25))
    assert first.at.isoformat() == "2026-12-24T10:30:00+00:00"
    assert first.image == "https://cdn.mos.cms.futurecdn.net/abc-650-80.jpg"
    assert second.image == "https://fdn.gsmarena.com/imgroot/news/x/a.jpg"
    assert third.image == ""  # a picture without https would be blocked by the browser


def test_old_and_repeated_stories_go():
    old = [story("x", "Galaxy S20 is here", published=TODAY - timedelta(days=200)), story("y", "Same headline")]
    merged = news.merge(old, [story("z", "Same headline!"), story("w", "Newest", published=TODAY)], TODAY)
    assert [article.id for article in merged] == ["Aw", "Az"]


# ---------- exchange rate ----------


def test_exchange_rate():
    market = Market(country_name="Egypt", currency="EGP", usd_rate=50.0)
    stamp = 1798156801  # 25 December 2026
    fresh = rates.read_rate({"result": "success", "base_code": "USD", "rates": {"EGP": 53.89}, "time_last_update_unix": stamp}, market)
    assert fresh.usd_rate == 53.89 and fresh.money(fresh.from_usd(100)) == "EGP 5,389"
    assert fresh.rate_date == date(2026, 12, 25)
    for bad in ({"result": "error"}, {"result": "success", "rates": {}}, {"result": "success", "rates": {"EGP": 0}}):
        with pytest.raises(ValueError):
            rates.read_rate(bad, market)
    assert STORE.market.money(1234.4) == "EGP 1,234"
