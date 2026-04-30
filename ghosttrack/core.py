"""Core lookup logic with timeouts and structured errors."""

from __future__ import annotations

import json
from typing import Any

import phonenumbers
import requests
from phonenumbers import PhoneNumberFormat, PhoneNumberType, carrier, geocoder, timezone

REQUEST_TIMEOUT = 15
DEFAULT_REGION = "ID"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": USER_AGENT})

SOCIAL_SITES: list[dict[str, str]] = [
    {"url": "https://www.facebook.com/{}", "name": "Facebook"},
    {"url": "https://twitter.com/{}", "name": "Twitter"},
    {"url": "https://www.instagram.com/{}", "name": "Instagram"},
    {"url": "https://www.linkedin.com/in/{}", "name": "LinkedIn"},
    {"url": "https://www.github.com/{}", "name": "GitHub"},
    {"url": "https://www.pinterest.com/{}", "name": "Pinterest"},
    {"url": "https://{}.tumblr.com/", "name": "Tumblr"},
    {"url": "https://www.youtube.com/@{}", "name": "YouTube"},
    {"url": "https://soundcloud.com/{}", "name": "SoundCloud"},
    {"url": "https://www.snapchat.com/add/{}", "name": "Snapchat"},
    {"url": "https://www.tiktok.com/@{}", "name": "TikTok"},
    {"url": "https://www.behance.net/{}", "name": "Behance"},
    {"url": "https://medium.com/@{}", "name": "Medium"},
    {"url": "https://www.quora.com/profile/{}", "name": "Quora"},
    {"url": "https://www.flickr.com/people/{}", "name": "Flickr"},
    {"url": "https://www.twitch.tv/{}", "name": "Twitch"},
    {"url": "https://www.dribbble.com/{}", "name": "Dribbble"},
    {"url": "https://t.me/{}", "name": "Telegram"},
]


def lookup_ip(ip: str) -> dict[str, Any]:
    ip = ip.strip()
    if not ip:
        return {"ok": False, "error": "Enter a valid IP address."}
    url = f"https://ipwho.is/{ip}"
    try:
        r = SESSION.get(url, timeout=REQUEST_TIMEOUT)
        r.raise_for_status()
        data = r.json()
    except requests.RequestException as e:
        return {"ok": False, "error": f"Network error: {e}"}
    except json.JSONDecodeError:
        return {"ok": False, "error": "Invalid JSON from API."}

    if not data.get("success", True):
        return {"ok": False, "error": data.get("message") or "Lookup rejected or invalid IP."}

    lines = []
    lat = data.get("latitude")
    lon = data.get("longitude")
    lines.append(("Target IP", ip))
    lines.append(("Type", data.get("type")))
    lines.append(("Country", data.get("country")))
    lines.append(("Country code", data.get("country_code")))
    lines.append(("City", data.get("city")))
    lines.append(("Continent", data.get("continent")))
    lines.append(("Continent code", data.get("continent_code")))
    lines.append(("Region", data.get("region")))
    lines.append(("Region code", data.get("region_code")))
    lines.append(("Latitude", lat))
    lines.append(("Longitude", lon))
    if lat is not None and lon is not None:
        try:
            lf, ln = float(lat), float(lon)
            lines.append(("Maps", f"https://www.google.com/maps?q={lf},{ln}&z=8"))
        except (TypeError, ValueError):
            pass
    lines.append(("EU", data.get("is_eu")))
    lines.append(("Postal", data.get("postal")))
    lines.append(("Calling code", data.get("calling_code")))
    lines.append(("Capital", data.get("capital")))
    lines.append(("Border codes", data.get("borders")))
    flag = data.get("flag") or {}
    lines.append(("Flag emoji", flag.get("emoji")))
    conn = data.get("connection") or {}
    lines.append(("ASN", conn.get("asn")))
    lines.append(("Organization", conn.get("org")))
    lines.append(("ISP", conn.get("isp")))
    lines.append(("Domain", conn.get("domain")))
    tz = data.get("timezone") or {}
    lines.append(("Timezone ID", tz.get("id")))
    lines.append(("Timezone abbr", tz.get("abbr")))
    lines.append(("DST", tz.get("is_dst")))
    lines.append(("UTC offset", tz.get("offset")))
    lines.append(("UTC", tz.get("utc")))
    lines.append(("Local time", tz.get("current_time")))
    return {"ok": True, "lines": lines}


def lookup_own_ip() -> dict[str, Any]:
    try:
        r = SESSION.get("https://api.ipify.org/", timeout=REQUEST_TIMEOUT)
        r.raise_for_status()
        text = r.text.strip()
        if not text:
            return {"ok": False, "error": "Empty response from API."}
        return {"ok": True, "ip": text}
    except requests.RequestException as e:
        return {"ok": False, "error": f"Network error: {e}"}


def lookup_phone(raw: str, default_region: str = DEFAULT_REGION) -> dict[str, Any]:
    raw = raw.strip()
    region = (default_region or DEFAULT_REGION).strip().upper() or DEFAULT_REGION
    if not raw:
        return {"ok": False, "error": "Enter a phone number."}
    try:
        parsed = phonenumbers.parse(raw, region)
    except phonenumbers.NumberParseException as e:
        return {"ok": False, "error": f"Parse error: {e}"}

    rc = phonenumbers.region_code_for_number(parsed)
    op = carrier.name_for_number(parsed, "en")
    loc = geocoder.description_for_number(parsed, "en")
    valid = phonenumbers.is_valid_number(parsed)
    possible = phonenumbers.is_possible_number(parsed)
    fmt_int = phonenumbers.format_number(parsed, PhoneNumberFormat.INTERNATIONAL)
    fmt_mobile = phonenumbers.format_number_for_mobile_dialing(parsed, region, with_formatting=True)
    ntype = phonenumbers.number_type(parsed)
    tznames = timezone.time_zones_for_number(parsed)
    tz_str = ", ".join(tznames) if tznames else ""

    if ntype == PhoneNumberType.MOBILE:
        type_label = "Mobile"
    elif ntype == PhoneNumberType.FIXED_LINE:
        type_label = "Fixed line"
    elif ntype == PhoneNumberType.FIXED_LINE_OR_MOBILE:
        type_label = "Fixed or mobile"
    else:
        type_label = "Other"

    lines = [
        ("Location description", loc),
        ("Region code", rc),
        ("Timezones", tz_str),
        ("Carrier", op),
        ("Valid number", valid),
        ("Possible number", possible),
        ("International format", fmt_int),
        ("Mobile dialing format", fmt_mobile),
        ("National number", str(parsed.national_number)),
        ("E.164", phonenumbers.format_number(parsed, PhoneNumberFormat.E164)),
        ("Country calling code", parsed.country_code),
        ("Line type", type_label),
    ]
    return {"ok": True, "lines": lines}


def _http_probe(url: str) -> tuple[int, str]:
    try:
        r = SESSION.head(url, timeout=REQUEST_TIMEOUT, allow_redirects=True)
        if r.status_code == 405:
            r = SESSION.get(url, timeout=REQUEST_TIMEOUT, allow_redirects=True, stream=True)
            try:
                code = r.status_code
            finally:
                r.close()
            return code, r.url
        return r.status_code, r.url
    except requests.RequestException:
        try:
            r = SESSION.get(url, timeout=REQUEST_TIMEOUT, allow_redirects=True)
            return r.status_code, r.url
        except requests.RequestException as e:
            return -1, str(e)


def username_probe(username: str) -> dict[str, Any]:
    username = username.strip().lstrip("@")
    if not username:
        return {"ok": False, "error": "Enter a username."}
    results: list[tuple[str, str, str]] = []
    for site in SOCIAL_SITES:
        url = site["url"].format(username)
        code, info = _http_probe(url)
        if code == -1:
            status, detail = "Request failed", info
        elif code == 200:
            status, detail = "Maybe exists", info or url
        elif code in (301, 302, 303, 307, 308):
            status, detail = "Redirect", info or url
        elif code == 404:
            status, detail = "Not found", url
        else:
            status, detail = f"HTTP {code}", info or url
        results.append((site["name"], status, detail))
    note = (
        "HTTP status only; sites may lie. Verify \"Maybe exists\" in a browser."
    )
    return {"ok": True, "rows": results, "note": note}
