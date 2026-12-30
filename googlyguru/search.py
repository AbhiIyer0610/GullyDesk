"""What code does to a Solver step before it is shown: links, numbering and the search link."""

import re
from urllib.parse import quote_plus

SEARCH_URL = "https://duckduckgo.com/?q="
TOPIC_WORDS = 12

_NUMBER = re.compile(r"(?m)^[ \t]*\d+[.)][ \t]+")
_LINK = re.compile(
    r"(?i)\b(?:https?://|www\.)\S*[^\s.,;:!?)\]]"
    r"|(?<![@\w.-])(?:[a-z0-9-]+\.)+(?:com|net|org|io|info|app|dev|ai|co|in)\b"
    r"(?:/\S*[^\s.,;:!?)\]])?"
)
_ROUTER = re.compile(r"(?i)^(?:https?://)?(?:192\.168|10)\.[\d.]+(?:[:/]|$)")

_PERSONAL = [
    re.compile(pattern)
    for pattern in (
        r"\S+@\S+",  # email address or handle
        r"(?:[A-Za-z]:\\|\\\\|/(?:home|Users)/)\S*",  # file path
        r"\b(?:[0-9A-Fa-f]{1,4}[:-]){3,}[0-9A-Fa-f]{1,4}\b",  # MAC or IPv6 address
        r"\b\d{1,3}(?:\.\d{1,3}){3}\b",  # IPv4 address
        r"(?<!\w)\+?\d[\d ().-]{5,}\d",  # phone, card or account number
        r"\b[A-Z][\w-]*['’]s\b",  # someone's device: "Priya's"
        r"(?i)\b(?:named|called)\s+\S+",  # a network or device name
        r"(?!0x)\b(?=(?:[A-Za-z_-]*\d){4})[\w-]+",  # serials and IDs; 0x error codes stay
    )
]


def no_links(text: str) -> str:
    """Models never write links. A router's own address is not one."""
    return _LINK.sub(lambda m: m[0] if _ROUTER.match(m[0]) else "(link removed)", text)


def tidy(step: str) -> str:
    """A single action is not numbered."""
    return _NUMBER.sub("", step) if len(_NUMBER.findall(step)) == 1 else step


def mask(topic: str) -> str:
    topic = _LINK.sub(" ", topic)
    for pattern in _PERSONAL:
        topic = pattern.sub(" ", topic)
    return " ".join(topic.split()[:TOPIC_WORDS])


def search_url(topic: str, step: str) -> str | None:
    """The link for a step. With no usable topic, the step's first action is searched."""
    action = _NUMBER.search(step)
    first = step[action.end() if action else 0 :].split("\n")[0]
    words = mask(topic) or mask(first)
    return SEARCH_URL + quote_plus(words) if words else None
