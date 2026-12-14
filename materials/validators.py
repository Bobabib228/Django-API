import re
from urllib.parse import urlsplit

from rest_framework.exceptions import ValidationError


DESCRIPTION_LINK = re.compile(
    r"(?:[a-z][a-z0-9+.-]*://|(?<!\w)//)[^\s<>\"']+"
    r"|(?<![\w@.-])(?:[\w-]+\.)+[^\W\d_]{2,63}\b(?:[/?#][^\s<>\"']*)?",
    re.IGNORECASE,
)


def validate_youtube_url(value):
    try:
        url = urlsplit(value)
        hostname = url.hostname or ""
    except ValueError as exc:
        raise ValidationError("Укажите корректную ссылку YouTube.") from exc

    if (
        url.scheme not in ("http", "https")
        or url.username is not None
        or not (hostname == "youtube.com" or hostname.endswith(".youtube.com"))
    ):
        raise ValidationError("В материалах разрешены только ссылки на youtube.com.")


def validate_description_links(value):
    for match in DESCRIPTION_LINK.finditer(value):
        link = match.group().rstrip(".,;:!?)]}")
        if link.startswith("//"):
            link = "https:" + link
        elif "://" not in link:
            link = "https://" + link
        validate_youtube_url(link)
