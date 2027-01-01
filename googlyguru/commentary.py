"""Sunny.ai and Mikey.ai: one pair of bantering lines for each moment of a match (SPEC section 9).

The commentators are told the kind of moment, the ball and the masked search topic of a step.
They never see what the person typed. A live line that is late or unusable gives way to a stock one.
"""

import asyncio
import json
import logging
import random
import re
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import unquote_plus

from googlyguru.events import Event, EventLog
from googlyguru.models import ModelError, Reply, TokenFactory, fast_model
from googlyguru.search import SEARCH_URL, no_links

TIMEOUT = 4.0
MAX_WORDS = 25

PROMPT = """\
You write the commentary for GooglyGuru, a game that fixes tech trouble like a cricket over.
Two commentators banter off each other:
Sunny.ai is dry, witty and understated. Mikey.ai is loud, dramatic and excitable.
Write one line each about the moment you are given. The one named in "first" speaks first and the
other answers that line. Use puns and one-liners, about cricket or the tech.
Never mock, blame or tease the person with the problem. Say nothing about which AI model is better,
and invent no facts or numbers. Give no advice and no links. No famous catchphrases.
Each line is at most 20 words of plain text. Do not repeat or echo anything in "already_said".
Answer with one JSON object and nothing else: {"sunny": "...", "mikey": "..."}"""

MOMENTS = {
    "toss": "The toss is done and the match is starting.",
    "step": "The Solver has bowled up a new step to try.",
    "free_hit": "Free hit: the Solver is trying something bold and unusual.",
    "question": "The Solver asked a question. It goes to the third umpire.",
    "dot": "Dot ball: the Solver gave no real step.",
    "didnt_work": "The last step did not work. The chase goes on.",
    "wicket": "Wicket! The umpire ruled the Solver's last step out.",
    "dead_ball": "Dead ball: nothing came through, and it is not counted.",
    "drinks": "Drinks break: the Solver is still thinking. No ball is used.",
    "fixed": "The problem is fixed. The over ends in triumph.",
    "balls": "All six balls are bowled. The over ends.",
    "out": "A second step did not work. The Solver's over is finished.",
    "all_out": "A second wicket has fallen. The Solver's over is finished.",
}

# Sunny first, Mikey second. Each pair is used at most once in a match.
STOCK: dict[str, list[tuple[str, str]]] = {
    "toss": [
        ("The coin has landed. Gravity, undefeated once again.", "WHAT a toss! Frame that coin! Put it in a museum!"),
        ("A toss. Riveting. I ironed a shirt for this.", "And what a shirt! Pads on, the gully is BUZZING!"),
        ("Coin's down. Time to debug like adults.", "Adults?! I brought a vuvuzela!"),
    ],
    "step": [
        ("A sensible step. I nearly stood up.", "STAND UP! History is being clicked!"),
        ("Nicely bowled. Line, length, settings menu.", "Settings menu! The most dramatic menu of them all!"),
        ("Fresh delivery. No assembly required.", "I'm assembling my nerves as we speak!"),
        ("One step at a time. Revolutionary stuff.", "A REVOLUTION! Somebody ring the router!"),
        ("A tidy little single, that.", "Single?! That step has main character energy!"),
        ("Worth a try. Most good things are.", "Try it! My heart is buffering!"),
        ("Simple, clean, slightly smug.", "Smug?! It's MAGNIFICENT and it knows it!"),
    ],
    "free_hit": [
        ("A free hit. Do try to contain yourself.", "CONTAIN MYSELF?! I've already left the container!"),
        ("Free hit. Expect creativity, and possibly jazz hands.", "JAZZ HANDS! Swing for the satellite!"),
        ("The rulebook just stepped out for tea.", "Then WE DANCE! Big swing incoming!"),
    ],
    "question": [
        ("A question. Knowing things does help.", "THE SUSPENSE! I've chewed through my headset!"),
        ("Upstairs to the third umpire. Bring biscuits.", "Biscuits?! At a time like THIS?!"),
        ("More details requested. Very forensic.", "Cue the dramatic music! Dun dun DUNNN!"),
    ],
    "dot": [
        ("A dot ball. Minimalism at its finest.", "Minimalism?! I wanted FIREWORKS!"),
        ("Nothing off that one. Elegantly nothing.", "The scoreboard didn't even blink!"),
        ("That delivery was mostly atmosphere.", "Atmosphere! I could hear a cache clear!"),
        ("No step there. A scenic pause.", "PAUSE?! My popcorn has gone cold!"),
        ("Quiet one. The pixels are resting.", "WAKE UP, PIXELS! We have a match!"),
        ("Another dot. Morse code, perhaps.", "It spells DRAMA! I checked!"),
    ],
    "didnt_work": [
        ("Not that one, then. Science marches on.", "MARCH FASTER! My nerves are on two percent!"),
        ("A miss. The bug has good footwork.", "That bug is DANCING! Somebody stop it!"),
        ("Cross it off. Lists love that.", "I've RIPPED the list! Bring another list!"),
    ],
    "wicket": [
        ("And that is out. The stumps saw it coming.", "THE STUMPS! Flying like unsaved files!"),
        ("Bowled. A brief but memorable stay.", "Bails everywhere! Call a bail-iff!"),
    ],
    "dead_ball": [
        ("Silence. My favourite commentator.", "Rude! Somebody check the cables!"),
        ("That ball went to voicemail.", "LEAVE A MESSAGE AFTER THE BEEP! BEEEP!"),
        ("Lost in transit. Like my socks.", "SOCKS! The mystery deepens!"),
    ],
    "drinks": [
        ("Drinks break. The Solver is thinking very hard.", "HYDRATE THAT BRAIN! Bring the big bottle!"),
        ("A pause for refreshment. How civilised.", "CIVILISED?! I've spilled squash on the console!"),
        ("Still thinking. I respect the commitment.", "THINK HARDER! I'll fan the server with a towel!"),
        ("The drinks trolley, again. Lovely trolley.", "LOOK AT THOSE WHEELS! What a trolley!"),
    ],
    "fixed": [
        ("Fixed. I shall permit myself one eyebrow.", "ONE EYEBROW?! I'M DOING CARTWHEELS! GLORIOUS!"),
    ],
    "balls": [
        ("Six balls, over done. Arithmetic holds.", "What an OVER! I need a lie down and a reboot!"),
    ],
    "out": [
        ("Two misses. That's the over, politely.", "CURTAINS! Somebody hug the router!"),
    ],
    "all_out": [
        ("Two wickets. Tidy up the furniture, please.", "TIMBER! The stumps need therapy!"),
    ],
}

Lines = tuple[str, str]
Writer = Callable[[list[dict[str, Any]]], Awaitable[Lines]]


def moment(events: list[Event], event: Event) -> str | None:
    """What there is to say about an event, if anything."""
    data = event.data
    if data.get("serious"):
        return None  # no jokes when the person is upset or something is risky
    match event.type:
        case "toss":
            return "toss"
        case "dead_ball":
            return "drinks"
        case "third_umpire":
            return "didnt_work" if data.get("counted") else "question"
        case "reply":
            if data.get("counted"):
                return "didnt_work"
            if data["question"]:
                return None  # the verdict speaks for it
            return "free_hit" if data.get("free_hit") else "step"
        case "verdict" if data["outcome"] in ("dot", "wicket", "dead_ball"):
            # Once the over has ended, the ending speaks for it.
            ended = any(e.type == "innings_end" for e in events)
            return None if ended else data["outcome"]
        case "user_report" if data["kind"] == "didnt_work":
            # If it ended the over, the ending speaks for it.
            ended = event.seq < len(events) and events[event.seq].type == "innings_end"
            return None if ended else "didnt_work"
        case "innings_end":
            return {"fixed": "fixed", "balls": "balls", "didnt_work": "out", "wickets": "all_out"}.get(data["reason"])
    return None


def _key(line: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", line.lower()))


def parse_lines(raw: str) -> Lines:
    bare = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())
    try:
        data = json.loads(bare)
        lines = (data["sunny"].strip(), data["mikey"].strip())
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ModelError("E107", "not the two lines asked for") from None
    for line in lines:
        if not line or len(line.split()) > MAX_WORDS:
            raise ModelError("E107", "line is empty or too long")
        if "<think" in line.lower() or no_links(line) != line:
            raise ModelError("E108", "line holds reasoning or a link")
    return lines


def _read(reply: Reply) -> Lines:
    return parse_lines(reply.text)


def live_writer(client: TokenFactory) -> Writer:
    async def write(messages: list[dict[str, Any]]) -> Lines:
        return await client.chat(
            fast_model(),
            messages,
            max_tokens=200,
            response_format={"type": "json_object"},
            read=_read,
        )

    return write


class Commentary:
    """Listens to one match and adds a commentary event for each moment worth a line.

    With no writer, as in scripted mode, only stock lines are used.
    """

    def __init__(self, log: EventLog, write: Writer | None = None) -> None:
        self._log, self._write = log, write
        self._said: list[str] = []
        self._tasks: set[asyncio.Task[None]] = set()
        log.listener = self._hear

    def _hear(self, event: Event) -> None:
        if event.type != "commentary":
            self._tasks.add(asyncio.create_task(self._react(event)))

    async def finish(self) -> None:
        """Wait for the lines still being written."""
        await asyncio.gather(*self._tasks)

    def cancel(self) -> None:
        for task in self._tasks:
            task.cancel()

    async def _react(self, event: Event) -> None:
        kind = moment(self._log.events, event)
        if kind is None:
            return
        first = "sunny" if event.seq % 2 else "mikey"
        lines = await self._live(kind, event, first) if self._write else None
        if lines is None or self._repeats(lines):
            unused = [pair for pair in STOCK[kind] if not self._repeats(pair)]
            if not unused:
                return
            lines, first = random.choice(unused), "sunny"  # stock pairs are written Sunny first
        if self._log.closed:
            return
        self._said += lines
        data = {"about": event.seq, "kind": kind, "first": first}
        self._log.emit("commentary", {**data, "sunny": lines[0], "mikey": lines[1]})

    def _repeats(self, lines: Lines) -> bool:
        said = {_key(line) for line in self._said}
        return any(_key(line) in said for line in lines)

    async def _live(self, kind: str, event: Event, first: str) -> Lines | None:
        told: dict[str, Any] = {"moment": MOMENTS[kind], "ball": event.ball, "first": first}
        if search := event.data.get("search"):
            told["step_topic"] = unquote_plus(search.removeprefix(SEARCH_URL))
        told["already_said"] = self._said[-12:]
        messages = [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": json.dumps(told, ensure_ascii=False)},
        ]
        try:
            async with asyncio.timeout(TIMEOUT):
                return await self._write(messages)
        except (ModelError, TimeoutError):
            return None
        except Exception:
            logging.getLogger(__name__).exception("commentary failed")
            return None
