"""Build the social preview from the current desktop map capture."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

preview = Path(__file__).resolve().parent.parent / "docs" / "assets" / "images"
source = Image.open(preview / "desktop.png").convert("RGB")
map_area = source.crop((42, 455, 866, 1023))
card = Image.new("RGB", (1200, 630), "#142c27")
card.paste(ImageOps.fit(map_area, (648, 630), centering=(0.48, 0.5)), (552, 0))
draw = ImageDraw.Draw(card)
serif = ImageFont.truetype("C:/Windows/Fonts/georgia.ttf", 78)
body = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 26)
small = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 18)
draw.text((42, 68), "SEATTLE, WASHINGTON", font=small, fill="#e0ba8d")
draw.multiline_text((42, 122), "Unverified\nGround.", font=serif, fill="#fffaf0")
draw.multiline_text((44, 359), "Wheelchair access around\nCapitol Hill Station.", font=body, fill="#d7e1d9", spacing=5)
draw.text((44, 526), "SIRI SUWANNATEE  /  SQLITE + ARCGIS PRO", font=small, fill="#e0ba8d")
draw.text((44, 575), "Map data: OSM contributors, SDOT, USGS",
          font=small, fill="#d7e1d9")
card.save(preview / "social.png")
