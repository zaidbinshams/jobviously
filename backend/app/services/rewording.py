"""Check that a reworded bullet says nothing new.

The AI may reword a bullet (put the important part first, shorten it, swap a verb), but it may not
add anything to what the bullet claims. This is plain code, so it costs nothing and gives the same
answer every time. A bullet fails if its new wording:

  * has a number the original does not have,
  * names a technology, product, tool or other proper name that neither the original bullet nor its
    own role or project mentions,
  * names a skill from Jobviously's skill list that neither of those mentions,
  * adds more than a couple of new ordinary words (a verb swap passes, a new clause does not), or
  * is clearly longer than the original.

It cannot judge meaning: a rewording that only rearranges the original's words could still read
differently from it. That is why the original is always shown next to a reworded bullet.
"""

import re

from app.services.keywords import find_skills

# Characters to trim from both ends of a word before comparing it.
_TRIM = "\"'“”‘’()[]{}<>,;:!?*•"
_SENTENCE_END = (".", "!", "?")

_NUMBER = re.compile(r"^\d[\d,.]*(%|[kKmMbB]|\+)?$")
_WORDS = re.compile(r"[a-z]+")

NUMBER_WORDS = {
    "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
    "twenty", "thirty", "forty", "fifty", "hundred", "hundreds", "thousand", "thousands",
    "million", "millions", "billion", "dozen", "dozens", "double", "triple", "half",
}  # fmt: skip

# Everyday words that carry no claim of their own.
STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "onto", "over", "under", "using", "used",
    "use", "uses", "via", "per", "its", "their", "our", "your", "his", "her", "was", "were", "are", "has",
    "have", "had", "been", "being", "also", "both", "each", "than", "then", "when", "while", "which",
    "who", "whose", "where", "all", "any", "can", "not", "but", "out", "off", "about", "across", "after",
    "before", "between", "through", "within", "without", "such", "these", "those", "other", "more",
    "most", "some", "one", "new", "etc",
}  # fmt: skip

MAX_NEW_WORDS = 2  # a verb swap, or a verb and a noun: no more
MAX_LENGTH_RATIO = 1.2
LENGTH_SLACK = 2  # words


def _clean(token: str) -> str:
    token = token.strip(_TRIM)
    while token.endswith("."):
        token = token[:-1]
    return token.strip(_TRIM)


def _tokens(text: str) -> list[tuple[str, bool]]:
    """Each word, cleaned, with whether it starts a sentence."""
    result: list[tuple[str, bool]] = []
    starts = True
    for raw in text.split():
        token = _clean(raw)
        if token:
            result.append((token, starts))
        starts = raw.endswith(_SENTENCE_END)
    return result


def _is_number(token: str) -> bool:
    return bool(_NUMBER.match(token))


def _is_name_like(token: str, starts_sentence: bool) -> bool:
    """A word that looks like a name, a product or a technology: 'React', 'Node.js', 'C++', 'REST', 'iOS'."""
    letters = [ch for ch in token if ch.isalpha()]
    if not letters or _is_number(token):
        return False
    if any(ch.isdigit() for ch in token) or any(ch in token for ch in "+#/@"):
        return True
    if re.search(r"[A-Za-z]\.[A-Za-z]", token):  # Node.js
        return True
    if len(letters) >= 2 and token.isupper():  # REST, SQL
        return True
    if any(ch.isupper() for ch in token[1:]):  # GitHub, iOS
        return True
    return token[0].isupper() and not starts_sentence and len(letters) > 1  # React, Express


def _forms(token: str) -> set[str]:
    low = token.lower()
    return {low, low[:-1]} if low.endswith("s") else {low, low + "s"}


def _stem(word: str) -> str:
    for suffix in ("ations", "ation", "ings", "ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def _content_stems(text: str) -> set[str]:
    return {
        _stem(word)
        for word in _WORDS.findall(text.lower())
        if len(word) >= 3 and word not in STOPWORDS
    }


def check_rewording(original: str, proposed: str, context: str = "") -> list[str]:
    """What is wrong with `proposed` as a rewording of `original`. An empty list means it passes.

    `context` is the rest of what the profile says about the same role or project (its title, its
    technologies, its other bullets). A name that appears there may be used; a number may not.
    """
    problems: list[str] = []
    original_tokens = _tokens(original)
    proposed_tokens = _tokens(proposed)
    known_forms: set[str] = set()
    for token, _ in [*original_tokens, *_tokens(context)]:
        known_forms |= _forms(token)

    # 1. Numbers must come from the original bullet.
    original_numbers = {t.replace(",", "") for t, _ in original_tokens if _is_number(t)}
    original_words = {t.lower() for t, _ in original_tokens}
    added_numbers = []
    for token, _ in proposed_tokens:
        if _is_number(token) and token.replace(",", "") not in original_numbers and token not in added_numbers:
            added_numbers.append(token)
        elif token.lower() in NUMBER_WORDS and token.lower() not in original_words and token not in added_numbers:
            added_numbers.append(token)
    if added_numbers:
        problems.append("adds " + _quote(added_numbers) + " (a number the original does not have)")

    # 2. Names, products and technologies must be ones the role or project already mentions.
    added_names: list[str] = []
    for token, starts in proposed_tokens:
        if _is_name_like(token, starts) and not _forms(token) & known_forms and token not in added_names:
            added_names.append(token)
    # 3. So must any skill from Jobviously's list, even when it is written as an ordinary word.
    known_skills = find_skills(original + "\n" + context)
    for skill in find_skills(proposed):
        if skill not in known_skills and not any(skill.lower() in name.lower() for name in added_names):
            added_names.append(skill)
    if added_names:
        problems.append("names " + _quote(added_names) + ", which the original and its role or project do not mention")

    # 4. Only a light rewording: a few new ordinary words at most.
    original_stems = _content_stems(original)
    new_words = sorted(_content_stems(proposed) - original_stems - {_stem(n.lower()) for n in added_names})
    if len(new_words) > MAX_NEW_WORDS:
        problems.append("adds new wording (" + ", ".join(new_words) + ") beyond a light rewording")

    # 5. It should not grow.
    if len(proposed.split()) > len(original.split()) * MAX_LENGTH_RATIO + LENGTH_SLACK:
        problems.append("is much longer than the original")

    return problems


def _quote(items: list[str]) -> str:
    return ", ".join(f"“{item}”" for item in items)