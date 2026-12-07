"""Contact sheet: python contact.py OUT.png WIDTH img1 img2 ... (each scaled to the same height)."""
import sys
from PIL import Image

out, width, paths = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
images = [Image.open(p).convert("RGB") for p in paths]
height = min(im.height for im in images)
images = [im.resize((round(im.width * height / im.height), height), Image.LANCZOS) for im in images]
sheet = Image.new("RGB", (sum(im.width for im in images) + 8 * (len(images) - 1), height), (40, 40, 40))
x = 0
for im in images:
    sheet.paste(im, (x, 0))
    x += im.width + 8
sheet = sheet.resize((width, round(sheet.height * width / sheet.width)), Image.LANCZOS)
sheet.save(out)
