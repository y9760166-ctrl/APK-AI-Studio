from PIL import Image, ImageDraw
from pathlib import Path

# Create a crisp multi-size Windows application icon.
S = 256
im = Image.new("RGBA", (S, S), (8, 19, 36, 255))
d = ImageDraw.Draw(im)
d.rounded_rectangle((8, 8, 248, 248), radius=54, fill=(17, 48, 69, 255), outline=(22, 166, 161, 255), width=8)
# App window
d.rounded_rectangle((48, 88, 208, 214), radius=22, fill=(10, 24, 43, 255), outline=(66, 217, 207, 255), width=8)
# Android head
d.rounded_rectangle((72, 44, 184, 139), radius=42, fill=(151, 226, 75, 255))
d.rectangle((72, 91, 184, 137), fill=(151, 226, 75, 255))
# Antennae
d.line((96, 53, 78, 27), fill=(151, 226, 75, 255), width=10)
d.line((160, 53, 178, 27), fill=(151, 226, 75, 255), width=10)
# Eyes
d.ellipse((99, 78, 113, 92), fill=(8, 30, 37, 255))
d.ellipse((143, 78, 157, 92), fill=(8, 30, 37, 255))
# AI sparkle / plus
d.line((128, 148, 128, 192), fill=(255, 255, 255, 255), width=10)
d.line((106, 170, 150, 170), fill=(255, 255, 255, 255), width=10)
d.ellipse((190, 42, 207, 59), fill=(250, 204, 21, 255))
im.save("apk_ai_studio.ico", format="ICO", sizes=[(256,256),(128,128),(64,64),(48,48),(32,32),(16,16)])
