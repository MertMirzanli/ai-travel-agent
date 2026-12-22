"""Finds freely licensed photos of cities and sights through Wikipedia."""
import re
from urllib.parse import quote

import requests

from mcp_server import WIKIPEDIA_API, WIKIPEDIA_BATCH, WIKIPEDIA_HEADERS

TURKISH_WIKIPEDIA_API = "https://tr.wikipedia.org/w/api.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
# Logos, maps and coats of arms are SVG or PNG files; collages look broken when cropped.
PHOTO_FILE = re.compile(r"^(?!.*(?:montage|collage)).*\.jpe?g$", re.IGNORECASE)


def _query(api: str, titles: list[str], **params) -> dict:
    response = requests.get(
        api,
        params={"action": "query", "format": "json", "formatversion": 2, "titles": "|".join(titles), **params},
        headers=WIKIPEDIA_HEADERS, timeout=6,
    )
    response.raise_for_status()
    return response.json().get("query", {})


def _plain(value: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", value).split())


def _credits(files: list[str]) -> dict[str, dict]:
    """Author, license and source page per file. If the lookup fails, the
    source page alone still leads to the author and the license."""
    result = {
        name: {"author": "Wikimedia Commons", "license": "", "source": f"https://commons.wikimedia.org/wiki/File:{quote(name)}"}
        for name in files
    }
    try:
        pages = _query(COMMONS_API, ["File:" + name for name in files],
                       prop="imageinfo", iiprop="extmetadata").get("pages", [])
    except (requests.RequestException, ValueError):
        return result
    for page in pages:
        name = page["title"].removeprefix("File:").replace(" ", "_")
        if name in result and page.get("imageinfo"):
            meta = page["imageinfo"][0].get("extmetadata", {})
            result[name]["author"] = _plain(meta.get("Artist", {}).get("value", ""))[:60] or "Wikimedia Commons"
            result[name]["license"] = _plain(meta.get("LicenseShortName", {}).get("value", ""))
    return result


def article_photos(titles: list[str], width: int = 960) -> dict[str, dict]:
    """The lead photo of each English Wikipedia article, keyed by the title as
    it was asked for: url, author, license, source page and coordinates."""
    result: dict[str, dict] = {}
    for start in range(0, len(titles), WIKIPEDIA_BATCH):
        batch = titles[start:start + WIKIPEDIA_BATCH]
        query = _query(WIKIPEDIA_API, batch, redirects=1, prop="pageimages|coordinates",
                       piprop="thumbnail|name", pilimit="max", pithumbsize=width, colimit="max")
        renamed = {r["from"]: r["to"] for r in query.get("normalized", []) + query.get("redirects", [])}
        pages = {page["title"]: page for page in query.get("pages", [])
                 if page.get("thumbnail") and PHOTO_FILE.match(page.get("pageimage", ""))}
        if not pages:
            continue
        credits = _credits(sorted({page["pageimage"] for page in pages.values()}))
        for asked in batch:
            title = renamed.get(asked, asked)  # normalized first, then redirected
            page = pages.get(renamed.get(title, title))
            if page:
                spot = (page.get("coordinates") or [None])[0]
                result[asked] = {
                    "url": page["thumbnail"]["source"].split("?")[0],
                    "at": (spot["lat"], spot["lon"]) if spot else None,
                    **credits[page["pageimage"]],
                }
    return result


def english_titles(destinations: list[str]) -> dict[str, str]:
    """English Wikipedia title of each destination as a traveler typed it.
    Turkish names go through Turkish Wikipedia: "Atina" is Athens there, but a
    small Italian town on the English one."""
    bare = {destination: destination.split(",")[0].strip().replace("|", " ") for destination in destinations}
    query = _query(TURKISH_WIKIPEDIA_API, sorted({name for name in bare.values() if name}), redirects=1,
                   prop="langlinks|coordinates", lllang="en", lllimit="max", colimit="max")
    renamed = {r["from"]: r["to"] for r in query.get("normalized", []) + query.get("redirects", [])}
    english = {page["title"]: page["langlinks"][0]["title"] for page in query.get("pages", [])
               if page.get("langlinks") and page.get("coordinates")}
    result = {}
    for destination, name in bare.items():
        title = renamed.get(name, name)
        result[destination] = english.get(renamed.get(title, title), name)
    return result


def city_photos(destinations: list[str], width: int = 1280) -> dict[str, dict]:
    """A photo per destination, for those that have one, along with the English
    name it was found under. Only articles about a
    place on the map count, not whatever else shares its name."""
    destinations = [d for d in destinations if d.split(",")[0].strip()][:WIKIPEDIA_BATCH]
    if not destinations:
        return {}
    titles = english_titles(destinations)
    # "Split, Croatia" as typed is more precise than "Split", so it is tried first.
    typed = [d.replace("|", " ") for d in destinations if "," in d]
    found = article_photos(sorted({*typed, *titles.values()}), width)
    result = {}
    for destination in destinations:
        for title in (destination, titles[destination]):
            photo = found.get(title)
            if photo and photo["at"]:
                result[destination] = {**photo, "name": title}
                break
    return result
