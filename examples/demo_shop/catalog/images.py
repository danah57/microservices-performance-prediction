"""Check uploaded product images and convert them to one safe, small format."""

from hashlib import sha256
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 40_000_000
MAX_SIDE = 1000
FORMATS = ("JPEG", "PNG", "WEBP")


def prepare_image(data: bytes) -> tuple[bytes, str]:
    """Return WebP data and a version string, or raise ValueError with a clear message.

    Re-encoding guarantees the stored file really is an image, and drops metadata such as the
    location where a photo was taken.
    """
    if len(data) > MAX_BYTES:
        raise ValueError("The image must be 5 MB or smaller")
    try:
        with Image.open(BytesIO(data), formats=FORMATS) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ValueError("The image must be 40 megapixels or smaller")
            picture = ImageOps.exif_transpose(image).convert("RGBA")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as exc:
        raise ValueError("Upload a JPEG, PNG or WebP image") from exc
    picture.thumbnail((MAX_SIDE, MAX_SIDE))
    output = BytesIO()
    picture.save(output, "WEBP", quality=82)
    result = output.getvalue()
    return result, sha256(result).hexdigest()[:16]
