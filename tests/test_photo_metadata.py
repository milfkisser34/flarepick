from PIL import ExifTags, Image, TiffImagePlugin

from modules.photo_metadata import EXIF_FIELDS, MISSING_VALUE, read_exif


def test_top_level_and_nested_exif_fields(tmp_path):
    path = tmp_path / "photo.jpg"
    exif = Image.Exif()
    exif[ExifTags.Base.Make] = "Test manufacturer"
    exif[ExifTags.Base.Model] = "Test camera"
    exif[ExifTags.IFD.Exif] = {
        ExifTags.Base.ISOSpeedRatings: 200,
        ExifTags.Base.ExposureTime: TiffImagePlugin.IFDRational(1, 250),
        ExifTags.Base.FNumber: TiffImagePlugin.IFDRational(56, 10),
        ExifTags.Base.FocalLength: TiffImagePlugin.IFDRational(50),
        ExifTags.Base.DateTimeOriginal: "2026:11:20 16:20:45",
    }
    Image.new("RGB", (64, 48)).save(path, exif=exif)

    values, message = read_exif(path)
    assert message == ""
    assert values == {
        "Make": "Test manufacturer",
        "Camera": "Test camera",
        "ISO": "ISO 200",
        "Shutter": "1/250 s",
        "Aperture": "f/5.6",
        "Focal Length": "50 mm",
        "Date Taken": "2026-11-20 16:20:45",
    }


def test_missing_invalid_and_unreadable_exif(tmp_path):
    path = tmp_path / "photo.png"
    image = Image.new("RGB", (64, 48))
    image.save(path)
    assert read_exif(path) == (dict.fromkeys(EXIF_FIELDS, MISSING_VALUE), "No EXIF data")

    path = tmp_path / "photo.jpg"
    exif = Image.Exif()
    exif[ExifTags.Base.ExposureTime] = TiffImagePlugin.IFDRational(3, 10)
    exif[ExifTags.Base.DateTimeOriginal] = "invalid"
    image.save(path, exif=exif)
    values, _ = read_exif(path)
    assert values["Shutter"] == "0.3 s"
    assert values["Date Taken"] == MISSING_VALUE

    path.write_bytes(b"broken")
    assert read_exif(path) == (dict.fromkeys(EXIF_FIELDS, MISSING_VALUE), "Cannot read EXIF data")
