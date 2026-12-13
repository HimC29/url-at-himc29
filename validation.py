import ipaddress
import string
from urllib.parse import urlparse

from config import BASE_URL, RISKY_EXTENSIONS
from db import _is_banned_domain

# Hostname of this shortener (from BASE_URL): links back to it are rejected
# so short codes cannot be chained into loops.
_BASE_HOSTNAME = (urlparse(BASE_URL).hostname or "").lower().rstrip(".")


def _is_raw_ip_hostname(hostname):
    try:
        ipaddress.ip_address(hostname)
        return True
    except ValueError:
        pass

    parts = [part for part in hostname.rstrip(".").split(".") if part]
    if not parts or len(parts) > 4:
        return False

    def _is_numeric_part(part):
        if part.lower().startswith("0x"):
            digits = part[2:]
            return bool(digits) and all(ch in string.hexdigits for ch in digits)
        return part.isascii() and part.isdigit()

    return all(_is_numeric_part(part) for part in parts)


def parse_url(data):
    if not isinstance(data, dict):
        return None, "Request body must be a JSON object."

    url = data.get("url")
    if not isinstance(url, str) or not url.strip():
        return None, "Url data cannot be empty."

    cleaned = url.strip()
    if len(cleaned) > 2048:
        return None, "Url is too long."

    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        return None, "Url must not contain whitespace or control characters."

    try:
        parsed = urlparse(cleaned)
        hostname = parsed.hostname
    except ValueError:
        return None, "Url must start with http:// or https://."

    if parsed.scheme not in ("http", "https") or not parsed.netloc or not hostname:
        return None, "Url must start with http:// or https://."

    if parsed.username or parsed.password:
        return None, "Url must not contain credentials."

    try:
        port = parsed.port
    except ValueError:
        return None, "Url has an invalid port."

    if port == 0:
        return None, "Url has an invalid port."

    if _BASE_HOSTNAME and hostname.lower().rstrip(".") == _BASE_HOSTNAME:
        return None, "Url must not point to this shortener."

    if _is_raw_ip_hostname(hostname):
        return None, "Url hostname must not be an IP address."

    if not hostname.isascii() or any(
        label.lower().startswith("xn--") for label in hostname.split(".")
    ):
        return None, "Url hostname is not allowed."

    if parsed.path.rstrip("/").lower().endswith(RISKY_EXTENSIONS):
        return None, "Url file type is not allowed."

    if _is_banned_domain(hostname):
        return None, "Url domain is banned."

    return cleaned, None
