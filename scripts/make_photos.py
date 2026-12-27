"""Draw the two mug photos into assets/: python scripts/make_photos.py"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ASSETS = Path(__file__).resolve().parent.parent / "assets"
SIZE = 512
BODY = (46, 104, 178)
RIM = (108, 160, 222)
INSIDE = (26, 62, 112)
CRACK = [(238, 150), (262, 196), (232, 236), (270, 282), (246, 330), (266, 372), (252, 412)]
BRANCHES = [[(232, 236), (196, 258), (184, 292)], [(270, 282), (306, 300), (318, 336)]]


def mug(cracked: bool) -> Image.Image:
    image = Image.new("RGB", (SIZE, SIZE), (226, 220, 210))
    shadow = Image.new("L", image.size, 0)
    ImageDraw.Draw(shadow).ellipse((110, 400, 420, 460), fill=90)
    image.paste((120, 112, 100), mask=shadow.filter(ImageFilter.GaussianBlur(14)))

    draw = ImageDraw.Draw(image)
    draw.ellipse((310, 200, 440, 350), outline=BODY, width=30)  # handle
    draw.rounded_rectangle((130, 130, 360, 434), radius=34, fill=BODY)
    draw.ellipse((130, 100, 360, 164), fill=RIM)
    draw.ellipse((144, 110, 346, 154), fill=INSIDE)
    draw.line((164, 190, 164, 390), fill=RIM, width=14)  # highlight

    if cracked:
        draw.polygon([(222, 156), (254, 160), (240, 180)], fill=(236, 232, 224))  # chipped rim
        for line in [CRACK, *BRANCHES]:
            draw.line([(x + 4, y) for x, y in line], fill=(235, 232, 225), width=4, joint="curve")
            draw.line(line, fill=(18, 20, 26), width=6, joint="curve")
    return image


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    for name, cracked in (("mug_intact.png", False), ("mug_cracked.png", True)):
        mug(cracked).save(ASSETS / name)
        print(f"wrote assets/{name}")


if __name__ == "__main__":
    main()
