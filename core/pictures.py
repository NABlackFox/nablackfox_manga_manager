"""Opening a picture. Everything that looks into a picture file does it with open_picture."""
from PIL import Image

# Pillow goes by the content of a file, not by its name, and knows many rare formats. It may only try the ones a page
# can have (IMAGE_EXTENSIONS in core/files.py): less code that a bad file can attack.
FORMATS = ("JPEG", "PNG", "WEBP", "GIF", "BMP")


def open_picture(file):
  """Like Image.open: use it with "with". An error (OSError) when the file is not one of FORMATS."""
  return Image.open(file, formats=FORMATS)
