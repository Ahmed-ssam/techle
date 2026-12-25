"""What several sites write about at the same time."""

import math
import re
from collections import Counter
from datetime import date, timedelta

from advisor.data import Article
from advisor.text import words

DAYS = 5
# Words that many unrelated headlines share even though they are rare in the list.
_COMMON = frozenset(
    """new best first more most could may might will review hands-on leak leaks rumor launch launches announced price battery display screen
    camera gaming laptop laptops phone phones headphones earbuds keyboard mouse speaker printer monitor card graphics chip processor
    memory design series version release released coming next year years week today now get gets with without better than before your
    this that these from into just only here why how what when pro max plus ultra mini android ios windows pc pcs""".split()
)


def _names(title: str) -> set[str]:
    """The words of a headline that tell what it is about: names and model numbers."""
    first, *_ = title.split() or [""]
    named = {word.lower() for word in re.findall(r"[A-Za-z0-9+-]+", title) if word[:1].isupper() or re.search(r"\d", word)}
    return {word for word in words(title) if word in named and word not in _COMMON and len(word) > 1 or word == first.lower() and re.search(r"\d", word)}


def trending(articles: list[Article], today: date, limit: int = 3) -> list[tuple[Article, int]]:
    """The newest story of each subject, and how many sites wrote about it. The most covered subject comes first."""
    recent = [article for article in articles if article.published > today - timedelta(days=DAYS) and article.kind != "guide"]
    names = [_names(article.title) for article in recent]
    seen = Counter(word for found in names for word in found)

    def weight(shared: set[str]) -> float:
        return sum(math.log(len(recent) / seen[word]) for word in shared)

    subjects = []
    for index, article in enumerate(recent):
        near = [other for other in range(len(recent)) if len(names[index] & names[other]) >= 2 and weight(names[index] & names[other]) >= 6]
        subjects.append((len({recent[other].source for other in near} | {article.source}), {index, *near}))
    order = sorted(range(len(recent)), key=lambda index: (-subjects[index][0], index))

    chosen, used = [], set()
    for index in order:
        if index in used or len(chosen) == limit:
            continue
        chosen.append((recent[index], subjects[index][0]))
        used |= subjects[index][1]
    return chosen
