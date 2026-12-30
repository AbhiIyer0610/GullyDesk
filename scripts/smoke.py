"""Live check of Token Factory: python scripts/smoke.py"""

import asyncio
import io
import sys
from pathlib import Path

from dotenv import load_dotenv
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from googlyguru.models import ModelError, TokenFactory, fast_model, vision_model

ORDER_TOOL = {
    "type": "function",
    "function": {
        "name": "get_order",
        "description": "Look up an order by id.",
        "parameters": {
            "type": "object",
            "properties": {"order_id": {"type": "string"}},
            "required": ["order_id"],
        },
    },
}


def test_image() -> bytes:
    image = Image.new("RGB", (256, 256), "white")
    ImageDraw.Draw(image).ellipse((48, 48, 208, 208), fill="red")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


async def main() -> None:
    async with TokenFactory() as client:
        models = await client.list_models()
        print(f"{len(models)} models:", *models, sep="\n  ")
        for model in (fast_model(), vision_model()):
            print(f"{model}: {'listed' if model in models else 'NOT LISTED'}")

        question = [{"role": "user", "content": "Look up order 1001."}]
        reply = await client.chat(fast_model(), question, tools=[ORDER_TOOL])
        if not reply.tool_calls:
            raise ModelError(f"no tool call, model said: {reply.text[:200]!r}")
        call = reply.tool_calls[0]
        print(f"tool call: {call.name}({call.arguments})")

        described = await client.describe_image(test_image(), "What shape and colour is this?")
        if not described.text:
            raise ModelError("empty image description")
        print(f"image: {described.text}")

        usage = client.usage
        print(f"tokens: {usage.prompt_tokens} in, {usage.completion_tokens} out")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(ROOT / ".env", encoding="utf-8")
    try:
        asyncio.run(main())
    except ModelError as error:
        sys.exit(f"smoke failed: {error}")
