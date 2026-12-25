"""A small fixed store for the tests. The real prices and news change every day."""

from datetime import date

from advisor.data import Article, Market, Product, Store, load_store

TODAY = date(2026, 12, 25)
OLD = date(2026, 12, 10)


def item(key, category, name, price, store="2B", was=None, seen_on=TODAY):
    return Product(id=f"P{key}", category=category, name=name, store=store, price=price, was=was, url=f"https://shop.test/{key}", seen_on=seen_on)


PRODUCTS = [
    item("ip17", "phone", "Apple iPhone 17 - 256GB - Black (Official Warranty)", 80_000),
    item("ip17b", "phone", "Apple iPhone 17 - 256GB - Lavender (Official Warranty)", 80_000),
    item("ip17n", "phone", "Apple iPhone 17 - 256GB - Sage", 82_000, "El Nour Tech"),
    item("ip17p", "phone", "Apple iPhone 17 Pro - 256GB - Silver", 110_000),
    item("a57", "phone", "Samsung Galaxy A57 5G - 8GB RAM - 256GB - Navy", 25_000, was=31_000),
    item("a18", "phone", "Samsung Galaxy A18 - 4GB RAM - 128GB - Gray", 9_000, was=12_000),
    item("tuf", "laptop", 'ASUS TUF Gaming F16 FX608 Laptop - Intel Core i7-14650HX - 16GB - 512GB SSD - RTX 5060 8GB - 16"', 68_000),
    item("slim", "laptop", 'Lenovo IdeaPad Slim 3 15IRH10 Laptop - Intel Core i5-13420H - 16GB - 512GB SSD - 15.3"', 35_000, was=45_000),
    item("aspire", "laptop", 'Acer Aspire Lite AL15 Laptop - Intel Core i3-1315U - 8GB - 256GB SSD - 15.6"', 26_000),
    item("victus", "laptop", 'HP Victus 15 Laptop - AMD Ryzen 5 8645HS - 8GB - 512GB SSD - RTX 4050 6GB - 15.6"', 48_000),
    item("tune", "headphones", "JBL Tune 770NC Wireless Noise Cancelling Headphones - Black", 5_000),
    item("cloud", "headphones", "HyperX Cloud Stinger Wired Gaming Headset", 2_000),
    item("buds", "earbuds", "Redmi Buds 8 Lite - White", 1_200),
    item("k617", "keyboard", "Redragon Fizz K617 Wired Mechanical RGB Keyboard", 1_800),
    item("k616", "keyboard", "Redragon Fizz Pro K616 Wireless Mechanical Keyboard", 2_400),
    item("tank", "printer", "HP Smart Tank 585 Wireless All-in-One Printer", 7_500, was=9_600),
    item("laser", "printer", "HP LaserJet M111w Wireless Printer", 6_000),
    item("g5070", "gpu", "GIGABYTE GeForce RTX 5070 WINDFORCE OC 12G", 48_000, "UpToDate"),
    item("g5070s", "gpu", "ASUS Dual GeForce RTX 5070 12GB GDDR7", 49_500, "Solid Hardware"),
    item("g9070", "gpu", "Sapphire Pulse Radeon RX 9070 XT 16GB", 51_000, "Solid Hardware"),
    item("g5060", "gpu", "MSI GeForce RTX 5060 Ventus 2X 8G", 24_000, "UpToDate"),
    item("c7500", "cpu", "AMD Ryzen 5 7500F Tray Processor", 8_000, "UpToDate"),
    item("c7600", "cpu", "AMD Ryzen 5 7600 Processor", 11_000, "UpToDate"),
    item("c7800", "cpu", "AMD Ryzen 7 7800X3D Processor", 17_000, "UpToDate"),
    item("c12400", "cpu", "Intel Core i5-12400F Processor", 6_500, "UpToDate"),
    item("c14100", "cpu", "Intel Core i3-14100 Processor", 6_800, "UpToDate"),
    item("b650", "motherboard", "GIGABYTE B650M H AM5 Motherboard", 5_400, "UpToDate"),
    item("b760", "motherboard", "ASUS PRIME B760M-K D4 Motherboard", 4_500, "UpToDate"),
    item("h610", "motherboard", "MSI PRO H610M Motherboard", 3_000, "UpToDate"),  # DDR4 or DDR5? The name does not say.
    item("r5", "ram", "Lexar 16GB DDR5 5600MHz", 9_000, "UpToDate"),
    item("r5k", "ram", "Kingston FURY 32GB (2x16GB) DDR5 6000MHz", 17_000, "UpToDate"),
    item("r4", "ram", "Crucial 16GB DDR4 3200MHz", 5_000, "UpToDate"),
    item("ssd", "storage", "Kingston NV3 1TB NVMe M.2 SSD", 5_500, "UpToDate"),
    item("hdd", "storage", "Seagate Barracuda 2TB HDD 7200 RPM", 3_000, "UpToDate"),
    item("p550", "psu", "Cooler Master MWE 550W 80+ Bronze", 2_300, "UpToDate"),
    item("p750", "psu", "Corsair RM750e 750W 80+ Gold", 5_000, "UpToDate"),
    item("p500", "psu", "No Name 300W", 700, "UpToDate"),
    item("mitx", "case", "Lian Li Q58 Mini-ITX Case", 900, "UpToDate"),
    item("atx", "case", "Montech AIR 903 Mid Tower ATX Case", 2_500, "UpToDate"),
    item("fan", "cooler", "Thermalright Assassin X 120 CPU Air Cooler", 1_200, "UpToDate"),
    item("pc", "desktop", "Survival Build Ryzen 5 7500F + RTX 5060 8G + 16GB DDR5", 58_000, "Solid Hardware"),
]


def story(key, title, kind="news", groups=("phones",), published=date(2026, 12, 24), excerpt="", source="GSMArena"):
    return Article(id=f"A{key}", title=title, url=f"https://news.test/{key}", source=source, published=published, excerpt=excerpt, kind=kind, groups=list(groups))


ARTICLES = [
    story("leak", "iPhone 20 may get a quad-curved display, leaker says", "leak"),
    story("launch", "Samsung announces the Galaxy A58 with a 5,000 mAh battery", "launch", published=date(2026, 12, 23)),
    story("rev17", "Apple iPhone 17 review: the one to buy", "review", published=date(2026, 9, 24), excerpt="The base model finally gets a 120Hz display."),
    story("rev17p", "Apple iPhone 17 Pro review: more of everything", "review", published=date(2026, 9, 25)),
    story("rise", "AMD reportedly plans a 10% price increase for Radeon graphics cards", groups=["pc"], published=date(2026, 12, 20), source="TechPowerUp"),
    story("jbl", "JBL Tune 770NC review: a lot of quiet for the money", "review", groups=["headphones"], published=date(2026, 11, 2), source="SoundGuys"),
    story("lap", "Lenovo ThinkBook 14 review", "review", groups=["laptops"], source="Notebookcheck"),
]

STORE = Store(
    products=PRODUCTS,
    articles=sorted(ARTICLES, key=lambda article: article.published, reverse=True),
    cards=load_store().cards,
    market=Market(country_name="Egypt", currency="EGP", usd_rate=50.0),
    performance_source={"title": "GPU benchmark hierarchy", "url": "https://bench.test", "as_of": "2026-12-01"},
)
