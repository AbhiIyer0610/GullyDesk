from urllib.parse import unquote_plus

import pytest

from googlyguru.search import SEARCH_URL, mask, no_links, search_url, tidy


@pytest.mark.parametrize(
    "secret",
    [
        "priya@example.com", "+91 98765 43210", "192.168.1.20", "AA:BB:CC:DD:EE:FF",
        r"C:\Users\priya\file.txt", "Priya's", "SN48213XK", "named SharmaHome",
        "www.example.com/me",
    ],
)
def test_personal_details_are_masked(secret: str) -> None:
    assert mask(f"printer offline {secret} fix") == "printer offline fix"


def test_useful_words_stay() -> None:
    topic = "Windows 11 Wi-Fi error 0x80070057 iPhone 15"
    assert mask(topic) == topic


def test_url_is_built_by_code() -> None:
    url = search_url("phone won't charge & heats", "Clean the port.")
    assert url and url.startswith(SEARCH_URL)
    assert unquote_plus(url.removeprefix(SEARCH_URL)) == "phone won't charge & heats"
    assert search_url("", "Straight bat.\n1. Clean the port.\n2. Retry.") == (
        SEARCH_URL + "Clean+the+port."
    )


def test_model_links_are_removed_but_a_router_address_stays() -> None:
    assert no_links("See https://bad.example/x. Or get.tools.com now.") == (
        "See (link removed). Or (link removed) now."
    )
    assert no_links("Open http://192.168.0.1 first.") == "Open http://192.168.0.1 first."


def test_no_lone_number() -> None:
    assert tidy("Easy one.\n1. Restart it.") == "Easy one.\nRestart it."
    assert tidy("1. Off.\n2. On.") == "1. Off.\n2. On."
