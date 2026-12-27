"""Ask the vision model what it sees in both photos: python scripts/check_photos.py"""

import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gullydesk.models import ModelError, TokenFactory


async def main() -> None:
    async with TokenFactory() as client:
        for name in ("mug_intact.png", "mug_cracked.png"):
            reply = await client.describe_image((ROOT / "assets" / name).read_bytes())
            if not reply.text:
                raise ModelError(f"empty description of {name}")
            print(f"{name}:\n{reply.text}\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(ROOT / ".env", encoding="utf-8")
    try:
        asyncio.run(main())
    except ModelError as error:
        sys.exit(f"check failed: {error}")
