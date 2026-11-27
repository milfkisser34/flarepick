import math
import warnings
from datetime import datetime

from PIL import ExifTags, Image


EXIF_FIELDS = {
    "Make": ExifTags.Base.Make,
    "Camera": ExifTags.Base.Model,
    "ISO": ExifTags.Base.ISOSpeedRatings,
    "Shutter": ExifTags.Base.ExposureTime,
    "Aperture": ExifTags.Base.FNumber,
    "Focal Length": ExifTags.Base.FocalLength,
    "Date Taken": ExifTags.Base.DateTimeOriginal,
}
MISSING_VALUE = "—"


def format_value(label, value):
    if value is None:
        return MISSING_VALUE
    if label in ("Make", "Camera", "Date Taken"):
        if isinstance(value, bytes):
            value = value.decode(errors="replace")
        text = str(value).strip().strip("\0").strip()
        if label == "Date Taken":
            return datetime.strptime(text, "%Y:%m:%d %H:%M:%S").isoformat(sep=" ")
        return text or MISSING_VALUE

    number = float(value)
    if not math.isfinite(number) or number <= 0:
        return MISSING_VALUE
    if label == "ISO":
        return f"ISO {number:g}"
    if label == "Shutter":
        if number < 1:
            reciprocal = 1 / number
            if math.isfinite(reciprocal):
                denominator = round(reciprocal)
                if abs(1 / denominator - number) / number <= 0.01:
                    return f"1/{denominator} s"
        return f"{number:.4g} s"
    rounded = f"{number:.1f}".removesuffix(".0")
    if label == "Aperture":
        return f"f/{rounded}"
    return f"{rounded} mm"


def read_exif(path):
    values = dict.fromkeys(EXIF_FIELDS, MISSING_VALUE)
    try:
        with warnings.catch_warnings(record=True) as issues, Image.open(path) as image:
            exif = image.getexif()
            nested = exif.get_ifd(ExifTags.IFD.Exif)
            for label, tag in EXIF_FIELDS.items():
                try:
                    values[label] = format_value(label, nested.get(tag, exif.get(tag)))
                except (ArithmeticError, TypeError, ValueError):
                    continue
    except (OSError, ValueError, TypeError, SyntaxError, Image.DecompressionBombError):
        return values, "Cannot read EXIF data"
    if issues and not any(value != MISSING_VALUE for value in values.values()):
        return values, "Cannot read EXIF data"
    return values, "" if exif else "No EXIF data"
