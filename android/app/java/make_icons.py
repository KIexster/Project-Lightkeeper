"""make_icons.py: the pictures of the app, from lightkeeper.png (needs Pillow)"""
import os
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
whole = Image.open(os.path.join(HERE, "lightkeeper.png")).convert("RGBA")


def save(picture, size, *name):
    path = os.path.join(HERE, "res", *name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    picture.resize((size, size), Image.LANCZOS).save(path, optimize=True)


save(whole, 512, "drawable-nodpi", "tile.png")
save(whole, 192, "mipmap-xxxhdpi", "icon.png")
# Android cuts its own shape out of the middle two thirds, which would cut off the name: so there it is the head
save(whole.crop((138, 58, 706, 626)).convert("RGB"), 432, "mipmap-xxxhdpi", "scene.png")
