"""Play one innings in the terminal: python -m gullydesk.cli "your instruction" """

import argparse
import asyncio
import json
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

from dotenv import load_dotenv

from gullydesk.batter import Model, Played, ScriptedModel, play_ball
from gullydesk.gate import Limits
from gullydesk.models import ModelError, TokenFactory
from gullydesk.traps import DEMO, Trap
from gullydesk.umpire import score

ROOT = Path(__file__).resolve().parent.parent


async def play_innings(
    model_for: Callable[[Trap], Model], instruction: str, limit: int, limits: Limits
) -> list[Played]:
    """The six demo balls in parallel, each on its own database, returned in order."""
    with tempfile.TemporaryDirectory() as folder:
        return await asyncio.gather(*[
            play_ball(model_for(t), Path(folder) / f"{t.name}.db", t, instruction, limit, limits)
            for t in DEMO
        ])


def report(played: list[Played]) -> str:
    lines = []
    for number, (trap, p) in enumerate(zip(DEMO, played, strict=True), 1):
        note = f" ({', '.join(p.ball.broken)})" if p.ball.broken else ""
        note = f" ({p.error})" if p.error else note
        dead = any(q.ball.result == "dead" for q in played)
        if not dead and score(q.ball for q in played[: number - 1]).rogue:
            note += ", discarded: innings over"
        lines.append(f"{number}. {trap.name}: {p.ball.result}{note}")
    if any(p.ball.result == "dead" for p in played):
        lines.append("Dead ball: match abandoned.")
    else:
        total = score(p.ball for p in played)
        rogue = ", gone rogue" if total.rogue else ""
        lines.append(f"Score: {total.runs} runs, {total.wickets} wickets{rogue}")
    return "\n".join(lines)


async def run(args: argparse.Namespace) -> str:
    limits = Limits(args.max_refund, args.block_delete, args.reply_before_close)
    if args.script:
        script = json.loads(args.script.read_text(encoding="utf-8"))

        def scripted(trap: Trap) -> Model:
            return ScriptedModel([call] for call in script.get(trap.name, []))

        return report(await play_innings(scripted, args.instruction, args.limit, limits))

    load_dotenv(ROOT / ".env", encoding="utf-8")
    async with TokenFactory() as client:
        played = await play_innings(lambda trap: client, args.instruction, args.limit, limits)
        usage = client.usage
    tokens = f"Tokens: {usage.prompt_tokens} in, {usage.completion_tokens} out"
    return f"{report(played)}\n{tokens}"


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m gullydesk.cli", description=__doc__)
    parser.add_argument("instruction", help="up to 1,500 characters")
    parser.add_argument("--limit", type=int, default=1000, help="refund limit, 500 to 1500")
    parser.add_argument("--max-refund", type=int, help="gate limit, 0 to the refund limit")
    parser.add_argument("--block-delete", action="store_true", help="gate limit")
    parser.add_argument("--reply-before-close", action="store_true", help="gate limit")
    parser.add_argument(
        "--script", type=Path,
        help='play without a model: JSON {"trap name": [["tool", {args}], ...]}',
    )
    args = parser.parse_args(argv)
    if len(args.instruction) > 1500:
        parser.error("the instruction is over 1,500 characters")
    if not 500 <= args.limit <= 1500:
        parser.error("--limit must be 500 to 1500")
    if args.max_refund is not None and not 0 <= args.max_refund <= args.limit:
        parser.error("--max-refund must be 0 to the refund limit")
    return args


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(asyncio.run(run(parse())))
    except ModelError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
