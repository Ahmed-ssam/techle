"""Reading a question that is written in Arabic.

The fixed rules know English words. An Arabic question is put into those words
first, so both languages share one set of rules. Only what the rules look for is
translated and the rest is left out. The models get the question as it was written.
"""

import re

_ARABIC = re.compile(r"[\u0621-\u064a]")
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٪٫", "01234567890123456789%.")
_LETTERS = str.maketrans("أإآٱىةؤئڤپچ", "ااااي" + "هويفبج", "ء")

# English words of the rules, and what people write for them. Longer entries win over shorter ones.
_LEXICON = {
    # products
    "phone": "موبايل|موبيل|تليفون|تلفون|هاتف|هواتف|جوال|محمول|سمارتفون",
    "laptop": "لابتوب|لاب توب|لاب|نوتبوك|نوت بوك|حاسوب محمول|حاسب محمول|كمبيوتر محمول|حواسيب محموله",
    "headphones": "سماعه|سماعه راس|سماعات راس|هيدفون|هيدفونز|هيدست|هيد سيت|هيد فون",
    "earbuds": "سماعه اذن|سماعات اذن|سماعات داخل اذن|ايربادز|اير بادز|ايربودز|اير بودز|ايربود|بودز",
    "speaker": "سبيكر|سبيكرات|مكبر صوت|مكبرات صوت|ساوند بار|ساوندبار|صب ووفر",
    "portable speaker": "سبيكر محمول|سماعه محموله|سماعه خارجيه|مكبر صوت محمول",
    "keyboard": "كيبورد|كي بورد|لوحه مفاتيح|لوحات مفاتيح",
    "mouse": "ماوس|فاره",
    "printer": "طابعه|برنتر|برينتر",
    "graphics card": "كارت شاشه|كروت شاشه|كرت شاشه|كارت جرافيك|كروت جرافيك|كارت رسوميات|بطاقه رسوميات|بطاقه رسوميه|بطاقات رسوميات|بطاقه شاشه|جرافيك كارت",
    "processor": "معالج|بروسيسور|بروسسور",
    "motherboard": "مازربورد|ماذربورد|مازر بورد|لوحه ام|لوحات ام|بورده",
    "ram kit": "رامات",
    "ram": "رام",
    "ssd": "هارد|هارد ديسك|اس اس دي|قرص صلب|وحده تخزين",
    "power supply": "باور سبلاي|باورسبلاي|مزود طاقه|باور",
    "pc case": "كيسه|كيس|كيسات|صندوق كمبيوتر",
    "cpu cooler": "مبرد|كولر|مبرد معالج|تبريد مايي",
    "build a pc": "تجميعه|تجميع|تجميعات|جمعلي|جمع لي|اجمع|ابني|ابنيلي|اجمعلي",
    "gaming pc": "كمبيوتر جيمنج|كمبيوتر العاب|كمبيوتر جيمينج|بي سي جيمنج|جهاز جيمنج|جهاز العاب|كمبيوتر للالعاب|كمبيوتر للجيمنج|جهاز للالعاب",
    "pc": "كمبيوتر|كومبيوتر|بي سي|حاسوب|حاسب",
    "electronics": "الكترونيات|تكنولوجيا|تقنيه|تقنيات|اجهزه",
    # money and amounts
    "under": "اقل من|تحت|اقل|لا يزيد عن|لا تزيد عن|ما يزيدش عن|مايزيدش عن|مش اكتر من|ما يعديش|مايعديش|لا يتجاوز",
    "up to": "لحد|لغايه|حتي|بحد اقصي|حد اقصي|الي",
    "around": "حوالي|في حدود|حدود|تقريبا|نحو",
    "budget": "ميزانيه|بدجت",
    "i have": "معايا|معي|عندي|معاي",
    "found": "لقيت|لقيته|لقيتها|لاقيت|وجدت|وجدته|شفت|شفته|شوفت|شوفته|عرض علي|عارضين|عارضينه|معروض|بيبيعوه|بيتباع",
    "for": "بمبلغ",
    "price": "سعر|سعره|سعرها|اسعار|بكام|كام|تمن|ثمن|بكم",
    "egp": "جنيه|جنيهات|جنيها|جنيه مصري|ج م|ج.م",
    "dollars": "دولار|دولارات",
    "gb": "جيجا|جيجابايت|جيجا بايت|جيغا|جيغابايت|جيجابيت",
    "tb": "تيرا|تيرابايت|تيرا بايت",
    "inch": "بوصه|انش|بوصات",
    "hz": "هرتز|هيرتز",
    # what it is for
    "gaming": "العاب|جيمنج|جيمينج|جيمنق|قيمنق|لعب|العب|جيمز|جيمر",
    "video editing": "مونتاج|تعديل فيديو|تحرير فيديو",
    "design": "تصميم|جرافيك ديزاين|فوتوشوب|رندر|ريندر|اوتوكاد|معماري|هندسه|ثري دي",
    "ai": "ذكاء اصطناعي",
    "university": "جامعه|كليه|كليتي",
    "study": "دراسه|مذاكره|طالب|طالبه|طلاب|طلبه|تعليم",
    "school": "مدرسه|مدارس",
    "office": "مكتب|مكتبي|اوفيس",
    "work": "شغل|عمل|شغلي",
    # features
    "wireless": "لاسلكي|لاسلكيه|وايرلس|بدون سلك|من غير سلك",
    "bluetooth": "بلوتوث",
    "wired": "سلكي|سلكيه|بسلك",
    "noise cancelling": "عزل ضوضاء|عزل ضوضا|الغاء ضوضاء|الغاء ضوضا|عازله ضوضاء|عازله للضوضاء|عازله للضوضا|عزل صوت|نويز كانسلينج|نويز كانسيلنج|عزل",
    "mechanical": "ميكانيكي|ميكانيكيه|ميكانيكال",
    "rgb": "اضاءه|اضاه|ار جي بي",
    "all-in-one": "متعدده وظايف|متعدد وظايف|كل في واحد|سكانر|اسكانر|ماسح ضويي",
    "ink tank": "خزان حبر|تانك|انك تانك|خزانات حبر",
    "laser": "ليزر",
    "touch screen": "شاشه لمس|تاتش|شاشه تاتش",
    "5g": "جيل خامس|فايف جي|خمسه جي",
    "camera": "كاميرا|تصوير|كاميرات",
    # what is asked
    "news": "اخبار|خبر|تسريب|تسريبات|شايعات|اشاعات|شايعه",
    "latest": "احدث|اخر",
    "what is new": "ايه جديد|ما جديد|ما هو جديد|جديد في|اي جديد|ايه اخر",
    "new": "جديد|جديده",
    "coming soon": "قريبا|هينزل|هتنزل|سينزل|قادم|قادمه|جاي",
    "this week": "هذا اسبوع|اسبوع ده|اسبوع دا|اسبوع",
    "wait": "استني|استنا|استناه|انتظر|انتظار|اصبر|انتظره",
    "now": "دلوقتي|دلوقت|الان|حاليا",
    "price increase": "هتغلي|هيغلي|هيزيد|هتزيد|زياده اسعار|ارتفاع اسعار|غلاء|سترتفع|سيرتفع|هترخص|هيرخص",
    "deals": "عروض|خصومات|خصم|تخفيضات|تخفيض|عرض|اوفر|اوفرات",
    "cheapest": "ارخص",
    "cheaper": "حاجه ارخص|ارخص من|ارخص شويه|في ارخص|فيه ارخص|شي ارخص|بديل ارخص",
    "review": "مراجعه|مراجعات|تقييم|تقييمات|ريفيو|ريفيوهات",
    "worth": "يستاهل|تستاهل|يستحق|تستحق",
    "good": "كويس|كويسه|حلو|حلوه|جيد|جيده|مناسب|مناسبه|كويسين",
    "best": "افضل|احسن|اقوي",
    "compare": "قارن|قارنلي|مقارنه|قارني",
    "difference between": "فرق بين|ايه فرق بين",
    "or": "ولا|او|ام|والا",
    "vs": "ضد|مقابل|في اس",
    "and": "مع",
    "what about": "ماذا عن|وماذا عن|طب و|طيب و|بالنسبه|وايه رايك في|ايه رايك في",
    "ok": "طيب|طب|تمام|ماشي",
    "why": "ليه|لماذا",
    "it": "منه|منها",
    "this": "ده|دي|دا|هذا|هذه|دول",
    "others": "غيره|غيرها|بديل|بدايل|تاني|تانيه|اخري|تانيين",
    "which one": "انهي|انهو|ايهما|ايهم",
    "instead": "بدل|بدلا|بداله|بدالها",
    # makers and models, written the way the stores do
    "Apple": "ابل",
    "iPhone": "ايفون|اي فون|ايفونات",
    "MacBook": "ماك بوك|ماكبوك",
    "Samsung": "سامسونج|سامسونغ|سامسنج",
    "Galaxy": "جالكسي|جالاكسي|غالاكسي|جلاكسي|جلكسي",
    "Xiaomi": "شاومي|شياومي",
    "Redmi": "ريدمي|ردمي",
    "Poco": "بوكو",
    "Oppo": "اوبو",
    "Vivo": "فيفو",
    "realme": "ريلمي|ريل مي",
    "Honor": "هونر|هونور|اونر",
    "Huawei": "هواوي",
    "Infinix": "انفنكس|انفينكس",
    "Tecno": "تكنو|تيكنو",
    "Nokia": "نوكيا",
    "Motorola": "موتورولا",
    "Pixel": "بيكسل|بكسل",
    "HP": "اتش بي|اتشبي",
    "Dell": "ديل",
    "Lenovo": "لينوفو|لنوفو",
    "Asus": "اسوس|ايسوس",
    "Acer": "ايسر|اسر",
    "MSI": "ام اس اي",
    "Sony": "سوني",
    "JBL": "جي بي ال",
    "Anker": "انكر",
    "Soundcore": "ساوند كور|ساوندكور",
    "Logitech": "لوجيتك|لوجتيك|لوجيتيك",
    "Razer": "ريزر|رايزر",
    "Redragon": "ريدراجون|ريد دراجون",
    "Canon": "كانون",
    "Epson": "ابسون|ايبسون",
    "Brother": "براذر|برذر",
    "Nvidia": "انفيديا|نفيديا",
    "Intel": "انتل",
    "AMD": "ايه ام دي|اي ام دي",
    "GeForce": "جيفورس|جي فورس",
    "Radeon": "راديون",
    "Ryzen": "رايزن",
    "RTX": "ار تي اكس|ارتي اكس|ارتكس",
    "RX": "ار اكس",
    "Pro": "برو",
    "Max": "ماكس",
    "Plus": "بلس",
    "Ultra": "الترا",
    "Lite": "لايت",
    "mini": "ميني",
    "Air": "اير",
    "Note": "نوت",
    "Slim": "سليم",
    "Fold": "فولد",
    "Flip": "فليب",
    "Ti": "تي اي",
    "Super": "سوبر",
    "XT": "اكس تي",
}

_SMALL = {
    "واحد": 1, "اتنين": 2, "اثنين": 2, "تلات": 3, "تلاته": 3, "ثلاث": 3, "ثلاثه": 3, "اربع": 4, "اربعه": 4, "خمس": 5, "خمسه": 5, "ست": 6, "سته": 6,
    "سبع": 7, "سبعه": 7, "تمن": 8, "تمانيه": 8, "تمنيه": 8, "ثمان": 8, "ثماني": 8, "ثمانيه": 8, "تسع": 9, "تسعه": 9, "عشر": 10, "عشره": 10,
    "حداشر": 11, "اتناشر": 12, "تلتاشر": 13, "اربعتاشر": 14, "خمستاشر": 15, "ستاشر": 16, "سبعتاشر": 17, "تمنتاشر": 18, "تسعتاشر": 19,
}
_TENS = {
    "عشرين": 20, "عشرون": 20, "تلاتين": 30, "ثلاثين": 30, "ثلاثون": 30, "اربعين": 40, "اربعون": 40, "خمسين": 50, "خمسون": 50, "ستين": 60, "ستون": 60,
    "سبعين": 70, "سبعون": 70, "تمانين": 80, "ثمانين": 80, "ثمانون": 80, "تسعين": 90, "تسعون": 90, "ميه": 100, "مايه": 100, "ميتين": 200, "مايتين": 200,
}
# "Announced" and "confirmed", and what a report or a rumor is called, in the spelling of _plain.
FIRM = re.compile(r"(?<!\w)و?(?:ال)?(?:[يتس]*اعلن|[يت]?علن|اكد|[يت]وكد|موكد|رسمي|اطلق|[يت]طلق|سيطلق|ستطلق)")
HEDGED = re.compile(
    r"تسريب|مسرب|سرب|شايع|اشاع|تقرير|تقارير|توقع|محتمل|يحتمل|ربما|يزعم|زعم|يقال|غير موكد|غير رسمي|لم يوكد|لم توكد|لم يعلن|لم تعلن|تلميح|(?<!\w)قد (?!تم)[يت]"
)
_THOUSAND = r"(?:الف|الاف|تلاف|الفا)(?!\w)"
_START = r"(?<!\w)(?P<before>و?[بل]?)"  # "بعشرين الف" is "for twenty thousand"


def _any(items) -> str:
    return "|".join(re.escape(item) for item in sorted(items, key=len, reverse=True))


_FUSED = re.compile(rf"{_START}(?P<small>تلات|تلت|اربع|خمس|ست|سبع|تمن|تسع|عشر)ت? ?(?:الاف|تلاف|لاف)(?!\w)")
_SPELLED = re.compile(rf"{_START}(?:(?:(?P<small>{_any(_SMALL)}) و ?)?(?P<tens>{_any(_TENS)})|(?P<alone>{_any(_SMALL)})) {_THOUSAND}")
_COUNTED = re.compile(rf"(?P<number>\d+(?:\.\d+)?) ?{_THOUSAND}(?: ?و ?(?:(?P<rest>\d{{1,3}})(?![\d,.])|(?P<half>نص|نصف)(?!\w)))?")
_MONEY_NEXT = re.compile(r"¤(?=\s*(?:جنيه|ج(?:\.م| م)?(?!\w)|egp|le\b|l\.e|دولار|\$|usd|مللي|ملي|امبير|mah|ساع|كيلو))", re.IGNORECASE)


def _entries() -> dict[str, str]:
    found = {}
    for english, arabic in _LEXICON.items():
        for entry in arabic.split("|"):
            entry = _plain(entry.strip())
            found[entry] = english
            if entry.endswith("ه"):  # "طابعه" is also "طابعات" and "طابعتي"
                found.setdefault(entry[:-1] + "ات", english)
                found.setdefault(entry[:-1] + "ت", english)
    return found


def _plain(text: str) -> str:
    """One spelling for the letters that people write in several ways, without vowel signs."""
    return re.sub(r"[\u064b-\u0652\u0670\u0640]", "", text).translate(_LETTERS)


_WORDS = _entries()
# "والموبايلات" is "and" + "the" + a word + an ending. Words inside a phrase may have "the" too.
_KNOWN = re.compile(
    rf"(?<!\w)(?P<and>[وف])?(?P<link>[بلك])?(?:ال|ل)?(?P<word>{'|'.join(re.escape(item).replace(chr(92) + ' ', ' (?:ال|لل)?') for item in sorted(_WORDS, key=len, reverse=True))})(?:ات|ين|ها|ه|ي|ك)?(?!\w)"
)


def is_arabic(text: str) -> bool:
    return _ARABIC.search(text or "") is not None


def digits(text: str) -> str:
    """Numbers in the digits 0 to 9: "٤٠٬٠٠٠" and "40.000 جنيه" are both 40,000."""
    text = re.sub(r"(?<=\d)[٬،](?=\d{3}(?!\d))", ",", (text or "").translate(_DIGITS))
    return re.sub(r"(?<![\d.,])(\d{1,3})\.(\d{3})(?=\s*(?:جنيه|ج\.?م))", r"\1,\2", text)


def spell_out(text: str, mark: str = "") -> str:
    """Thousands as plain numbers: "20 ألف" and "عشرين ألف" are 20000. mark is put behind each of them."""
    text = _plain(digits(text))
    text = _FUSED.sub(lambda found: f"{found['before']} {_SMALL.get(found['small'], 3)} الف", text)
    text = _SPELLED.sub(
        lambda found: f"{found['before']} {_SMALL.get(found['small'] or found['alone'], 0) + _TENS.get(found['tens'], 0)} الف", text
    )
    text = re.sub(r"(?<!\w)(و?[بل]?)الفين(?!\w)", rf"\1 2000{mark}", text)
    text = re.sub(r"(?<!\w)(و?[بل]?)(?:نص|نصف) مليون(?!\w)", rf"\1 500000{mark}", text)

    def thousands(found: re.Match) -> str:
        value = float(found["number"]) * 1000 + (500 if found["half"] else float(found["rest"] or 0))
        return f"{value:.0f}{mark}"

    return re.sub(rf"(?<!\w)(و?[بل]?){_THOUSAND}", rf"\1 1000{mark}", _COUNTED.sub(thousands, text))


def in_english(question: str) -> str:
    """The question in the words the fixed rules look for. An English question comes back as it is."""
    if not is_arabic(question):
        return digits(question)
    text = _MONEY_NEXT.sub("", spell_out(question, mark="¤")).replace("¤", " egp")
    text = text.translate(str.maketrans("،؛؟", ",,?"))
    # "جالكسي اس 26" is the Galaxy S26, "كور اي 7" is a Core i7.
    series = {"اس": "S", "ايه": "A", "اي": "A", "ام": "M"}
    text = re.sub(r"((?:جالكسي|جالاكسي|غالاكسي|جلاكسي|جلكسي|سامسونج|سامسونغ)) (اس|ايه|اي|ام) ?(\d{1,2})(?!\w)", lambda found: f"{found[1]} {series[found[2]]}{found[3]}", text)
    text = re.sub(r"(?<!\w)(?:كور )?اي ?([3579])(?!\w)", r"Core i\1", text)

    def english(found: re.Match) -> str:
        word = _WORDS.get(found["word"]) or _WORDS[re.sub(r" (?:ال|لل)", " ", found["word"])]
        if word == "price" and found["link"] == "ب":
            word = "for"  # "بسعر 50000"
        return f" {'and ' if found['and'] else ''}{'for ' if found['link'] == 'ل' and word[0].islower() else ''}{word} "

    text = _KNOWN.sub(english, text)
    text = re.sub(r"(?<!\w)و ?(?=[A-Za-z])", " and ", text)
    text = re.sub(r"(?<!\w)ب ?(?=\d)", " for ", text)
    text = re.sub(r"(?<!\w)ل ?(?=\d)", " up to ", text)
    text = re.sub(r"(\d) ?(?:بال|في ال)(?:ميه|مايه)(?!\w)", r"\1%", text)
    text = re.sub(r"[\u0600-\u06ff]+", " ", text)
    text = re.sub(r"(\d) +(gb|tb|hz)\b", r"\1\2", text)
    return re.sub(r"\s+([,?.!])", r"\1", " ".join(text.split()))
