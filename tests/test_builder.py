"""Parts of a build have to fit each other."""

import pytest
from shop import OLD, STORE, TODAY, item

from advisor.builder import builds_for, fits_case, read_board, read_cpu, read_drive, read_psu, read_ram


def named(name, category="cpu"):
    return item("x", category, name, 1)


@pytest.mark.parametrize(
    "name,socket,graphics,boxed",
    [
        ("AMD Ryzen 5 5600 Processor", "AM4", False, True),
        ("AMD Ryzen 5 7500F Tray", "AM5", False, False),
        ("AMD Ryzen 7 7800X3D", "AM5", True, False),
        ("AMD Ryzen 5 5600G", "AM4", True, True),
        ("Intel Core i5-12400F", "LGA1700", False, True),
        ("Intel Core i7-14700K", "LGA1700", True, False),
        ("Intel Core Ultra 7 265K", "LGA1851", True, False),
    ],
)
def test_processors(name, socket, graphics, boxed):
    cpu = read_cpu(named(name))
    assert (cpu.socket, cpu.graphics, cpu.boxed) == (socket, graphics, boxed)


def test_boards_memory_drives_and_power():
    assert read_board(named("ASUS PRIME B760M-K D4")) == ("LGA1700", 4, "matx")
    assert read_board(named("MSI PRO H610M")) is None  # takes DDR4 or DDR5, so it cannot be checked
    assert read_board(named("GIGABYTE X870 EAGLE WIFI7"))[:2] == ("AM5", 5)
    assert read_ram(named("Kingston 32GB (2x16GB) DDR5 6000")) == (5, 32)
    assert read_ram(named("Corsair Vengeance 16GB 3200MHz")) is None
    assert read_drive(named("Kingston NV3 1TB NVMe")) == 1000 and read_drive(named("Seagate 2TB HDD")) == 0
    assert read_psu(named("Corsair RM750e 750W")) == 750
    assert read_psu(named("XIGMATEK SKY M II +PSU 600W")) == 0
    assert not fits_case(named("Lian Li Q58 Mini-ITX Case"), "matx")
    assert not fits_case(named("DeepCool Matrexx Micro ATX Case"), "atx")


@pytest.mark.parametrize("budget,use", [(70_000, "gaming"), (90_000, "gaming"), (45_000, "office"), (120_000, "ai")])
def test_every_build_is_complete_and_fits(budget, use):
    builds = builds_for(STORE, TODAY, budget, use)
    assert builds
    for build in builds:
        cpu, board, ram = read_cpu(build.part("cpu")), read_board(build.part("motherboard")), read_ram(build.part("ram"))
        assert build.total <= budget
        assert cpu.socket == board[0] and ram[0] == board[1]
        assert cpu.boxed or build.part("cooler")
        assert cpu.graphics or build.part("gpu")
        assert read_psu(build.part("psu")) >= 1.35 * build.watts
        assert fits_case(build.part("case"), board[2]) and read_drive(build.part("storage"))
        assert bool(build.part("gpu")) == (use != "office")


def test_the_strongest_card_the_budget_allows():
    assert builds_for(STORE, TODAY, 100_000, "gaming")[0].part("gpu").id == "Pg9070"
    assert builds_for(STORE, TODAY, 60_000, "gaming")[0].part("gpu").id == "Pg5060"


def test_no_build_from_too_little_money_or_old_prices():
    assert builds_for(STORE, TODAY, 10_000, "gaming") == []
    aged = STORE.model_copy(update={"products": [part.model_copy(update={"seen_on": OLD}) for part in STORE.products]})
    assert builds_for(aged, TODAY, 90_000, "gaming") == []
