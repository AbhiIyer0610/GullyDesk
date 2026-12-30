"""Live check of the Solver's replies, 5 problems on both models: python scripts/check_replies.py"""

import asyncio
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from googlyguru.models import ModelError, Reply, TokenFactory
from googlyguru.solver import JSON_MODE, SOLVERS, SYSTEM_PROMPT, read_reply

PROBLEMS = [
    "My laptop is on the Wi-Fi but no page will load.",
    "My phone battery drains by lunchtime since yesterday.",
    "My printer says offline although it is switched on.",
    "My wireless earbuds connect, but only one side plays sound.",
    "My TV has sound but the screen stays black.",
]


def show(reply: Reply) -> None:
    """The raw reply is printed here and nowhere else."""
    print(
        f"    finish_reason={reply.finish_reason} reasoning={'yes' if reply.reasoned else 'no'} "
        f"tokens={reply.usage.prompt_tokens}+{reply.usage.completion_tokens}"
    )
    print(f"    raw: {reply.text!r}")


async def main() -> int:
    bad = 0
    async with TokenFactory() as client:
        for problem in PROBLEMS:
            print(f"\n{problem}")
            for name, model in SOLVERS.items():
                messages = [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": f"My problem:\n{problem}"},
                ]
                print(f"  {name}:")
                start = time.monotonic()
                try:
                    answer = await client.chat(
                        model(),
                        messages,
                        max_tokens=2048,
                        response_format=JSON_MODE,
                        read=read_reply,
                        seen=show,
                    )
                    print(f"    parsed: {answer.as_json()}")
                except ModelError as error:
                    bad += 1
                    print(f"    FAILED: {error}")
                print(f"    time={time.monotonic() - start:.1f}s")
    print(f"\n{bad} of {len(PROBLEMS) * len(SOLVERS)} rejected or failed")
    return bad


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(ROOT / ".env", encoding="utf-8")
    try:
        sys.exit(1 if asyncio.run(main()) else 0)
    except ModelError as error:
        sys.exit(f"check failed: {error}")
