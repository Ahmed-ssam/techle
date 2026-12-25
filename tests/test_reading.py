"""Reading questions, product names and headlines."""

import pytest
from shop import STORE, TODAY

from advisor.categories import category_of, groups_in
from advisor.search import articles_about, cheapest_per_store, find, price_rise, shortlist
from advisor.specs import card_of, display_name, short_name, specs_of
from advisor.text import budget_in, is_english, names_in, offered_in, overstates, tells_of_price_rise, topic_in, words


@pytest.mark.parametrize(
    "question,budget,offered",
    [
        ("Best laptop under 40,000 EGP", 40_000, None),
        ("laptop for 40k", 40_000, None),
        ("my budget is 35000", 35_000, None),
        ("headphones under 5k", 5_000, None),
        ("a 4k laptop", None, None),
        ("I found an iPhone 17 for 85,000 EGP", None, 85_000),
        ("RTX 5070 or RX 9070 XT?", None, None),
        ("iPhone 17 256GB", None, None),
        ("a 144Hz laptop with 16GB RAM", None, None),
    ],
)
def test_amounts_are_not_mixed_up_with_model_numbers(question, budget, offered):
    assert (budget_in(question), offered_in(question)) == (budget, offered)


@pytest.mark.parametrize(
    "question,topic",
    [
        ("cheap wireless mouse", "mouse"), ("AirPods or Galaxy Buds?", "earbuds"), ("a printer for home", "printer"),
        ("build me a gaming pc", "pc_build"), ("which headset is good", "headphones"), ("What is the capital of France?", None),
    ],
)
def test_topic(question, topic):
    assert topic_in(question) == topic


def test_names_come_from_words_the_stores_know():
    known = frozenset(word for product in STORE.products for word in words(product.name))
    assert names_in("Should I buy the iPhone 17 or the Galaxy A57?", known) == ["iphone 17", "galaxy a57"]
    assert names_in("a good laptop for 40,000", known) == []


@pytest.mark.parametrize(
    "name,section,category",
    [
        ("Apple iPhone 17 - 256GB", "phone", "phone"),
        ("Lenovo LOQ 15 - Core i5 - 16GB - RTX 5050", "laptop", "laptop"),
        ("AMD Ryzen 5 3600 + RX 580 8G", "Graphics cards", "desktop"),
        ("XIGMATEK SKY M II LED RAINBOW +PSU 600W", "Power supplies", "case"),
        ("Logitech MK270 Wireless Keyboard and Mouse", "keyboard", "keyboard"),
        ("Logitech G102 Mouse", "keyboard", "mouse"),
        ("AMD Ryzen 5 8500G 6-Core Radeon 740M AM5 Box", "Processors", "cpu"),
        ("ASUS V501MV - Intel Core 5-210H - 16GB - 512GB SSD", "desktop", "desktop"),
        ("GIGABYTE Z890 AORUS DDR5 Intel Core Ultra LGA 1851 Motherboard", "Motherboards", "motherboard"),
        ("Case fan 120mm", "Case fans", None),
        ("Ryzen 5 7600 + B650 Bundle", "Bundles", None),
    ],
)
def test_store_products_are_filed(name, section, category):
    assert category_of(name, section) == category


def test_headlines_are_filed_by_section():
    assert groups_in("Sony WF-1000XM6 earbuds are here") == ["earbuds"]
    assert "pc" in groups_in("AMD announces the Ryzen 7 9850X3D")
    assert groups_in("Netflix raises prices again") == []


def test_specs_are_read_from_the_name():
    laptop = specs_of("laptop", STORE.product("Ptuf").name)
    assert laptop.line() == "Core i7-14650HX, 16 GB RAM, 512 GB SSD, RTX 5060, 16-inch screen, gaming"
    assert dict(specs_of("phone", STORE.product("Pa57").name).shown)["Memory"] == "8 GB RAM"
    assert {"ink tank", "all-in-one", "wireless"} <= specs_of("printer", STORE.product("Ptank").name).features


def test_names_lose_color_and_warranty_but_keep_the_storage():
    assert short_name("Apple iPhone 17 - 256GB - Black (Official Warranty)") == "Apple iPhone 17 - 256GB"
    assert display_name(STORE.product("Pip17")) == "Apple iPhone 17 256 GB"
    assert display_name(STORE.product("Pc7600")) == "AMD Ryzen 5 7600"


def test_a_plain_model_is_not_its_pro_version():
    exact, variants = find("iPhone 17", STORE, "phone")
    assert {item.id for item in exact} == {"Pip17", "Pip17b", "Pip17n"}
    assert [item.id for item in variants] == ["Pip17p"]
    assert [item.id for item in find("iphone 17 pro", STORE)[0]] == ["Pip17p"]
    assert find("iPhone 20", STORE) == ([], [])


def test_cheapest_per_store():
    assert [(item.store, item.price) for item in cheapest_per_store(find("iPhone 17", STORE)[0])] == [("2B", 80_000), ("El Nour Tech", 82_000)]


def test_shortlist_respects_budget_needs_and_use():
    assert all(item.price <= 40_000 for item in shortlist(STORE, "laptop", TODAY, 40_000, "study"))
    assert shortlist(STORE, "laptop", TODAY, 40_000, "study")[0].id == "Pslim"
    assert shortlist(STORE, "laptop", TODAY, 70_000, "gaming")[0].id == "Ptuf"
    assert shortlist(STORE, "keyboard", TODAY, 4_000, needs=["wireless", "mechanical"])[0].id == "Pk616"
    assert shortlist(STORE, "phone", TODAY, 1_000) == []


def test_old_prices_are_left_out_of_the_shortlist():
    aged = STORE.model_copy(update={"products": [item.model_copy(update={"seen_on": TODAY.replace(day=1)}) for item in STORE.products]})
    assert shortlist(aged, "laptop", TODAY, 40_000) == []


def test_a_review_of_the_pro_is_not_a_review_of_the_plain_model():
    assert [article.id for article in articles_about("iPhone 17", STORE)] == ["Arev17"]
    assert [article.id for article in articles_about("Apple iPhone 17 Pro - 256GB - Silver", STORE)] == ["Arev17p"]


def test_price_rise_is_about_the_right_maker():
    assert price_rise(STORE, "gpu", TODAY, "Radeon RX 9070 XT").id == "Arise"
    assert price_rise(STORE, "gpu", TODAY, "GeForce RTX 5070") is None
    assert price_rise(STORE, "phone", TODAY, "iPhone 17") is None
    assert tells_of_price_rise("Samsung to raise memory prices in January")
    assert not tells_of_price_rise("GPU prices fall to a new low")


def test_a_card_without_its_memory_size_is_no_single_card():
    assert card_of("GIGABYTE GeForce RTX 5070 WINDFORCE", STORE.cards).name == "GeForce RTX 5070"
    assert card_of("MSI GeForce RTX 5060 Ti Ventus", STORE.cards) is None
    assert card_of("MSI GeForce RTX 5060 Ti Ventus 16G", STORE.cards).vram_gb == 16


def test_a_rumor_may_not_become_a_fact():
    assert overstates("iPhone 20 may get a new display, leaker says", "Apple confirmed a new display for the iPhone 20")
    assert not overstates("Samsung announces the Galaxy A58", "Samsung announced the Galaxy A58")


def test_only_english_answers():
    assert is_english("The iPhone 17 is a good buy – now.")
    assert not is_english("اشتر الآن")
