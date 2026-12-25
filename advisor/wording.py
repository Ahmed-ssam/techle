"""Every sentence the app itself puts into an answer, in English and in Arabic.

An answer is in the language of its question. The rest of the app is in English.
"""

from datetime import date

from advisor.arabic import is_arabic
from advisor.categories import BUILD, CATEGORIES
from advisor.data import Market

EN, AR = "en", "ar"

SENTENCES: dict[str, tuple[str, str]] = {
    # ---------- prices ----------
    "found_same": (
        "The price you found is the same as the lowest one in the stores we follow, {price} for the {name} at {store}.",
        "السعر الذي وجدته يساوي أقل سعر في المتاجر التي نتابعها، وهو {price} لـ {name} في {store}.",
    ),
    "found_below": (
        "The price you found is {difference} below the lowest one in the stores we follow: {price} for the {name} at {store}.",
        "السعر الذي وجدته أقل بمقدار {difference} من أقل سعر في المتاجر التي نتابعها، وهو {price} لـ {name} في {store}.",
    ),
    "found_above": (
        "The price you found is {difference} above the lowest one in the stores we follow: {price} for the {name} at {store}.",
        "السعر الذي وجدته أعلى بمقدار {difference} من أقل سعر في المتاجر التي نتابعها، وهو {price} لـ {name} في {store}.",
    ),
    "lowest": ("The lowest price for the {name} is {price} at {store}.", "أقل سعر لـ {name} هو {price} في {store}."),
    "lowest_of_two": (
        "The lowest price for the {name} is {price} at {store}. {other} asks {other_price}.",
        "أقل سعر لـ {name} هو {price} في {store}، وسعره في {other} هو {other_price}.",
    ),
    "only_store": (
        "The lowest price for the {name} is {price} at {store}, the only store we follow that has it.",
        "سعر {name} هو {price} في {store}، وهو المتجر الوحيد الذي يبيعه بين المتاجر التي نتابعها.",
    ),
    "launch_above": (
        "The {name} at {price} is {percent}% above its US launch price of ${usd}, about {launch} before shipping and taxes.",
        "سعر {name} الآن {price}، أي أعلى بنسبة {percent}% من سعر إطلاقه في أمريكا البالغ ${usd}، وهو نحو {launch} قبل الشحن والضرائب.",
    ),
    "launch_below": (
        "The {name} at {price} is {percent}% below its US launch price of ${usd}, about {launch} before shipping and taxes.",
        "سعر {name} الآن {price}، أي أقل بنسبة {percent}% من سعر إطلاقه في أمريكا البالغ ${usd}، وهو نحو {launch} قبل الشحن والضرائب.",
    ),
    "launch_equal": (
        "The {name} at {price} is equal to its US launch price of ${usd}, about {launch} before shipping and taxes.",
        "سعر {name} الآن {price}، وهو يساوي سعر إطلاقه في أمريكا البالغ ${usd}، أي نحو {launch} قبل الشحن والضرائب.",
    ),
    "fits_budget": (
        "The {name} is {price} at {store}, which leaves {left} of your budget.",
        "سعر {name} هو {price} في {store}، ويتبقى من ميزانيتك {left}.",
    ),
    "over_budget": ("The {name} costs {over} more than your budget.", "سعر {name} أعلى من ميزانيتك بمقدار {over}."),
    "none_fit": (
        "No {what} in the stores we follow fit {budget}. The cheapest is the {name} at {price}.",
        "لا يوجد من {what} في المتاجر التي نتابعها ما يناسب {budget}. الأرخص هو {name} بسعر {price}.",
    ),
    "difference": ("The {low} costs {price} less than the {high}.", "سعر {low} أقل من سعر {high} بمقدار {price}."),
    # ---------- specs ----------
    "as_asked": ("The {name} is listed as {needs}, as you asked.", "يذكر المتجر في اسم {name} ما طلبته: {needs}."),
    "specs": ("{name}: {specs}.", "مواصفات {name}: {specs}."),
    "not_mentioned": (
        "The store page name of the {name} does not mention: {needs}. Check it before you buy.",
        "اسم {name} في صفحة المتجر لا يذكر: {needs}. تأكد من ذلك قبل الشراء.",
    ),
    "faster": (
        "The {fast} is about {percent}% faster than the {slow} in games at 1440p.",
        "كارت {fast} أسرع من {slow} بنسبة {percent}% تقريبًا في الألعاب بدقة 1440p.",
    ),
    "equally_fast": ("The {fast} and the {slow} are equally fast in games at 1440p.", "كارت {fast} وكارت {slow} متساويان في سرعة الألعاب بدقة 1440p."),
    "card": (
        "The {name} has {memory} GB of video memory and draws up to {watts} W.",
        "كارت {name} ذاكرته {memory} جيجابايت، ويستهلك حتى {watts} واط.",
    ),
    # ---------- deals and timing ----------
    "deal": (
        "{store} sells the {name} for {price}, {percent}% under its own regular price of {was}.",
        "سعر {name} في {store} هو {price}، أي أقل بنسبة {percent}% من سعره المعتاد في المتجر نفسه، وهو {was}.",
    ),
    "prices_rise": (
        "A report of {date} says prices are going up, so waiting may cost more.",
        "يقول تقرير بتاريخ {date} إن الأسعار سترتفع، لذلك قد يكلفك الانتظار أكثر.",
    ),
    "story": ("{source}, {date}: {title}", "نشر موقع {source} بتاريخ {date} مقالًا بعنوان: {title}"),
    # ---------- PC builds ----------
    "build": ("Build {id} ({title}): {core}, {total} for all the parts.", "التجميعة {id} ({title}) فيها {core}، وسعر كل القطع {total}."),
    "build_left": (
        "Build {id} ({title}): {core}, {total} for all the parts, which leaves {left}.",
        "التجميعة {id} ({title}) فيها {core}، وسعر كل القطع {total}، ويتبقى {left}.",
    ),
    "core_card": ("{cpu} with the {gpu}", "{cpu} مع {gpu}"),
    "core_built_in": ("{cpu} with its built-in graphics", "{cpu} بكارت الشاشة المدمج فيه"),
    "watts": (
        "The parts of build {id} draw about {watts} W by our estimate, and its power supply is chosen with a third to spare.",
        "تستهلك قطع التجميعة {id} نحو {watts} واط حسب تقديرنا، واخترنا مزود الطاقة بزيادة قدرها الثلث.",
    ),
    "ready_made": ("Ready-made instead: {store} sells the {name} for {price}.", "البديل الجاهز: {name} بسعر {price} في {store}."),
    "no_build": (
        "No complete set of new parts in the stores we follow fits {budget}.",
        "لا توجد في المتاجر التي نتابعها مجموعة كاملة من القطع الجديدة تناسب {budget}.",
    ),
    "Strongest in this budget": ("strongest in this budget", "الأقوى في هذه الميزانية"),
    "Cheaper": ("cheaper", "أرخص"),
    "With an Intel processor": ("with an Intel processor", "بمعالج Intel"),
    "With an AMD processor": ("with an AMD processor", "بمعالج AMD"),
    # ---------- warnings ----------
    "no_price": ("No current price in the stores we follow for: {names}.", "لا يوجد سعر حالي في المتاجر التي نتابعها لهذا: {names}."),
    "closest": (
        "The stores have no plain “{name}”. The closest is the {closest}.",
        "لا تبيع المتاجر “{name}” بهذا الاسم تحديدًا. الأقرب إليه هو {closest}.",
    ),
    "too_cheap": (
        "A price below every store deserves a second look: make sure it is new, has a local warranty, and is not tied to buying something else.",
        "السعر الأقل من كل المتاجر يحتاج إلى تدقيق: تأكد أن المنتج جديد، وعليه ضمان محلي، وغير مشروط بشراء شيء آخر.",
    ),
    "costs_more": ("It costs {over} more than your budget.", "سعره أعلى من ميزانيتك بمقدار {over}."),
    "old_price": ("This price is from {date}. Check it before you buy.", "هذا السعر بتاريخ {date}. تأكد منه قبل الشراء."),
    "ai_card": (
        "Many AI tools are made for NVIDIA cards first. Check that yours support this card.",
        "كثير من أدوات الذكاء الاصطناعي مصممة لكروت NVIDIA أولًا. تأكد أن أدواتك تدعم هذا الكارت.",
    ),
    "part_prices": (
        "Prices are for each part on its own. Some stores ask less for a graphics card when you buy the whole PC from them.",
        "الأسعار لكل قطعة وحدها. بعض المتاجر تخفض سعر كارت الشاشة إذا اشتريت منها الجهاز كاملًا.",
    ),
    "check_size": (
        "Before you order, check on the store pages that the graphics card and the cooler fit inside the case.",
        "قبل الطلب، تأكد من صفحات المتاجر أن مقاس كارت الشاشة والمبرد يناسب الكيسة.",
    ),
    # ---------- headlines of the fixed rules ----------
    "off_topic": (
        "I can help with electronics: phones, laptops, audio, keyboards, mice, printers, and PC builds. Ask about news, prices, or what to buy.",
        "أستطيع مساعدتك في الإلكترونيات: الهواتف واللابتوبات والسماعات ولوحات المفاتيح والماوس والطابعات وتجميعات الكمبيوتر. اسأل عن الأخبار أو الأسعار أو عما تشتريه.",
    ),
    "latest": ("Here is the latest on {what}.", "إليك آخر أخبار {what}."),
    "no_news": ("No recent news about {what} in our sources.", "لا توجد أخبار حديثة عن {what} في مصادرنا."),
    "build_too_low": ("This budget does not cover a complete PC from new parts today.", "هذه الميزانية لا تكفي اليوم لجهاز كامل من قطع جديدة."),
    "build_around": ("Build it around the {core}.", "اجمع جهازك حول {core}."),
    "biggest_discounts": ("These are the biggest discounts on {what} right now.", "هذه أكبر الخصومات على {what} الآن."),
    "for_less": ("You can get the {name} for less at {store}.", "تجد {name} بسعر أقل في {store}."),
    "good_price": ("That is a good price for the {name}.", "هذا سعر جيد لـ {name}."),
    "not_listed": ("The stores we follow do not list {names} now.", "المتاجر التي نتابعها لا تعرض {names} الآن."),
    "nothing_fits": ("Nothing in the stores we follow fits this budget.", "لا يوجد في المتاجر التي نتابعها ما يناسب هذه الميزانية."),
    "no_prices": ("We have no prices for this yet.", "ليست لدينا أسعار لهذا بعد."),
    "too_expensive": ("The {name} costs more than your budget.", "سعر {name} أعلى من ميزانيتك."),
    "compared": ("Here is how the {names} compare.", "إليك مقارنة بين {names}."),
    "not_yet": ("You can buy the {name} today, and {names} is not in the stores yet.", "يمكنك شراء {name} اليوم، أما {names} فلم يصل إلى المتاجر بعد."),
    "fits_best": ("The {name} fits what you asked for best.", "الأنسب لما طلبته هو {name}."),
    # ---------- the page ----------
    "buy": ("Buy it", "ننصح بالشراء"),
    "wait": ("Wait", "انتظر"),
    "skip": ("Don't pay that", "لا تدفع هذا السعر"),
    "make": ("Build this", "اجمع هذا الجهاز"),
    "info": ("In short", "باختصار"),
    "off": ("{percent}% off", "خصم {percent}%"),
    "total": ("Total", "الإجمالي"),
    "working": ("The agents are working on it", "الوكلاء يعملون على سؤالك"),
    "done": ("Done", "انتهى العمل"),
    "not_finished": ("{name} did not finish, so fixed rules did its part", "{name} لم يكمل عمله، فأدت القواعد الثابتة دوره"),
    "by_rules": ("The advisor did not finish, so fixed rules wrote this answer.", "لم يكمل المستشار عمله، فكتبت القواعد الثابتة هذه الإجابة."),
    "visit_limit": (
        "You reached the number of agent questions for one visit, so fixed rules wrote this answer.",
        "وصلت إلى حد أسئلة الوكلاء في الزيارة الواحدة، فكتبت القواعد الثابتة هذه الإجابة.",
    ),
    "day_limit": ("Today's agent questions are used up, so fixed rules wrote this answer.", "انتهت أسئلة الوكلاء لهذا اليوم، فكتبت القواعد الثابتة هذه الإجابة."),
    "alternatives": ("Compare with the alternatives", "قارن مع البدائل"),
    "other_builds": ("Other builds", "تجميعات أخرى"),
    "each_agent": ("What each agent found ({count} on this question)", "ما وجده كل وكيل ({count} في هذا السؤال)"),
    "Product": ("Product", "المنتج"),
    "Price": ("Price ({currency})", "السعر ({currency})"),
    "Store": ("Store", "المتجر"),
    "Page": ("Page", "الصفحة"),
    "Open": ("Open", "افتح"),
    # labels of specs, and the parts of a PC
    "Processor": ("Processor", "المعالج"),
    "Memory": ("Memory", "الرام"),
    "Drive": ("Drive", "التخزين"),
    "Storage": ("Storage", "المساحة"),
    "Graphics": ("Graphics", "كارت الشاشة"),
    "Chip": ("Chip", "الشريحة"),
    "Screen": ("Screen", "الشاشة"),
    "Type": ("Type", "النوع"),
    "Cooler": ("Cooler", "المبرد"),
    "Motherboard": ("Motherboard", "اللوحة الأم"),
    "Graphics card": ("Graphics card", "كارت الشاشة"),
    "SSD": ("SSD", "التخزين"),
    "Power supply": ("Power supply", "مزود الطاقة"),
    "Case": ("Case", "الكيسة"),
}

# Each agent: its name, and what it has done.
AGENTS = {
    "supervisor": (("Supervisor", "understood the question and picked the team"), ("المشرف", "فهم السؤال واختار الفريق")),
    "news_agent": (("News agent", "read the latest news"), ("وكيل الأخبار", "قرأ آخر الأخبار")),
    "timing_agent": (("Timing agent", "checked if now is a good moment"), ("وكيل التوقيت", "تحقق إن كان الوقت مناسبًا للشراء")),
    "reviews_agent": (("Reviews agent", "looked for reviews"), ("وكيل المراجعات", "بحث عن المراجعات")),
    "prices_agent": (("Prices agent", "compared store prices"), ("وكيل الأسعار", "قارن أسعار المتاجر")),
    "specs_agent": (("Specs agent", "compared the specs"), ("وكيل المواصفات", "قارن المواصفات")),
    "deals_agent": (("Deals agent", "looked for discounts"), ("وكيل العروض", "بحث عن الخصومات")),
    "builder_agent": (("PC builder agent", "put the parts together"), ("وكيل التجميعات", "جمع القطع معًا")),
    "advisor": (("Advisor", "wrote the answer"), ("المستشار", "كتب الإجابة")),
}

_THINGS = {
    "phone": "الهواتف", "laptop": "اللابتوبات", "earbuds": "سماعات الأذن", "headphones": "سماعات الرأس", "speaker": "مكبرات الصوت", "keyboard": "لوحات المفاتيح",
    "mouse": "أجهزة الماوس", "printer": "الطابعات", "gpu": "كروت الشاشة", "cpu": "المعالجات", "motherboard": "اللوحات الأم", "ram": "الرامات", "storage": "وحدات التخزين",
    "psu": "مزودات الطاقة", "case": "الكيسات", "cooler": "مبردات المعالج", "desktop": "أجهزة الكمبيوتر الجاهزة", BUILD: "قطع الكمبيوتر", None: "الإلكترونيات",
}
_FEATURES = {
    "wireless": "لاسلكي", "wired": "سلكي", "noise cancelling": "عزل الضوضاء", "gaming": "مخصص للألعاب", "mechanical": "ميكانيكي", "rgb": "إضاءة RGB",
    "all-in-one": "متعدد الوظائف", "ink tank": "خزان حبر", "laser": "ليزر", "touch": "شاشة لمس", "portable": "محمول", "5g": "شبكة 5G", "combo": "كيبورد مع ماوس",
}
_MONTHS = "يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر".split()


def language_of(question: str) -> str:
    return AR if is_arabic(question) else EN


def say(language: str, key: str, **values) -> str:
    return SENTENCES[key][language == AR].format(**values)


def build_title(language: str, title: str) -> str:
    return say(language, title) if language == AR else title


def agent_name(language: str, name: str) -> str:
    return AGENTS[name][language == AR][0]


def agent_done(language: str, name: str) -> str:
    return " ".join(AGENTS[name][language == AR])


def currency(language: str, market: Market) -> str:
    return "جنيه" if language == AR and market.currency == "EGP" else market.currency


def money(language: str, market: Market, value: float) -> str:
    """EGP 34,999, or 34,999 جنيهًا. The Arabic word changes with the last two digits."""
    if language != AR:
        return market.money(value)
    if market.currency != "EGP":
        return f"{value:,.0f} {market.currency}"
    last = round(value) % 100
    return f"{value:,.0f} {'جنيهات' if 3 <= last <= 10 else 'جنيهًا' if last > 10 else 'جنيه'}"


def nice_date(language: str, value: date | str) -> str:
    """21 December 2026, or 21 ديسمبر 2026."""
    day = date.fromisoformat(value) if isinstance(value, str) else value
    return f"{day.day} {_MONTHS[day.month - 1] if language == AR else f'{day:%B}'} {day.year}"


def join(language: str, items: list[str]) -> str:
    """a, b and c."""
    if len(items) < 2:
        return "".join(items)
    if language != AR:
        return f"{', '.join(items[:-1])} and {items[-1]}"
    return f"{'، '.join(items[:-1])} و{'' if is_arabic(items[-1][:1]) else ' '}{items[-1]}"


def listed(language: str, items: list[str]) -> str:
    return ("، " if language == AR else ", ").join(items)


def things(language: str, category: str | None) -> str:
    """The products of a category in the middle of a sentence. No category means all electronics."""
    if language == AR:
        return _THINGS[category]
    return "electronics" if category is None else "PC parts" if category == BUILD else CATEGORIES[category].plural.lower()


def feature(language: str, name: str) -> str:
    return _FEATURES.get(name, name) if language == AR else name.upper() if name == "5g" else name


def spec(language: str, label: str, value: str) -> str:
    """One spec as the page shows it. "16 GB RAM" is "رام 16 جيجابايت"."""
    if language != AR:
        return value
    value = value.replace(" GB", " جيجابايت").replace(" TB", " تيرابايت")
    if label == "Memory":
        return f"رام {value.removesuffix(' RAM')}"
    if label == "Drive":
        return f"تخزين SSD بسعة {value.removesuffix(' SSD')}"
    if label == "Storage":
        return f"مساحة {value.removesuffix(' storage')}"
    if label == "Screen":
        return f"شاشة {value.removesuffix('-inch screen')} بوصة"
    if label == "Processor":
        return f"معالج {value}"
    if label in ("Graphics", "Chip"):
        return f"كارت شاشة {value}"
    return _FEATURES.get(value.lower(), value)
