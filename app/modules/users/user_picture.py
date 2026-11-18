"""Profile pictures on local disk, served as static files at PICTURE_URL_PREFIX.

An upload is never stored as sent: it is decoded, cropped to a square, resized and re-encoded as WebP.
Re-encoding drops EXIF (GPS location, camera serial) and any payload hidden in the file.
File names are generated (`<uuid>.webp`), a new one per upload, so a URL never changes content.
"""
import io
import os
import uuid
from pathlib import Path

from fastapi import UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import settings

PICTURE_URL_PREFIX = "/storage/pictures"
PICTURE_MAX_BYTES = 5 * 1024 * 1024
PICTURE_SIZE = 512 # px, square
PICTURE_QUALITY = 80

# Decoded size guard, checked before decoding: a small file can expand to gigabytes (decompression bomb)
_MAX_PIXELS = 40_000_000
_ACCEPTED_FORMATS = ("JPEG", "PNG", "WEBP")


def root() -> Path:
    return Path(settings.PICTURE_STORAGE_DIR)


def url_of(picture_id: str | None) -> str | None:
    return f"{PICTURE_URL_PREFIX}/{picture_id}.webp" if picture_id else None


def to_webp(file: UploadFile) -> bytes:
    """The upload as a PICTURE_SIZE square WebP; ValueError when it is too large or not a JPEG / PNG / WebP image. Blocking (CPU)."""
    file.file.seek(0)

    # One byte over the limit is enough to know it is too large, without reading a huge upload into memory
    content = file.file.read(PICTURE_MAX_BYTES + 1)
    if len(content) > PICTURE_MAX_BYTES:
        raise ValueError(f"must not exceed {PICTURE_MAX_BYTES // (1024 * 1024)} MB")

    try:
        # Reads the header only; the format is detected from the content, not the file name or content type
        with Image.open(io.BytesIO(content), formats = _ACCEPTED_FORMATS) as image:
            if image.width * image.height > _MAX_PIXELS:
                raise ValueError("image dimensions are too large")

            image = ImageOps.exif_transpose(image) # phones store rotation in EXIF, apply it before EXIF is dropped
            image = image.convert("RGBA" if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info else "RGB")
            image = ImageOps.fit(image, (PICTURE_SIZE, PICTURE_SIZE), Image.Resampling.LANCZOS) # center crop

            output = io.BytesIO()

            image.save(output, "WEBP", quality = PICTURE_QUALITY, method = 6)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError):
        # OSError / SyntaxError: truncated or corrupt data
        raise ValueError("must be a JPEG, PNG or WebP image")

    return output.getvalue()


def save(content: bytes) -> str:
    """Store a WebP picture and return its new picture_id. Temp file and rename: never a half written file under its real name."""
    picture_id = uuid.uuid4().hex

    target = root() / f"{picture_id}.webp"
    target.parent.mkdir(parents = True, exist_ok = True)

    temp = target.with_name(f".{target.name}.tmp")
    temp.write_bytes(content)

    os.replace(temp, target)

    return picture_id


def delete(picture_id: str | None) -> None:
    if picture_id:
        (root() / f"{picture_id}.webp").unlink(missing_ok = True)
