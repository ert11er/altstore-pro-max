from pathlib import Path
from urllib.parse import urlparse
import json, re, sys
import requests

from flekstore_api import FlekStoreAPI

ROOT = Path(__file__).resolve().parent.parent
LIST_FILE = ROOT / "list.txt"
OUTPUT_FILE = ROOT / "list.json"
CATEGORIES_DIR = ROOT / "categories"

SOURCES_REQUIRING_UA = {
    "https://ipa.cypwn.xyz/sidestore.json"
}
USER_AGENT = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko) Chrome/W.X.Y.Z Safari/537.36"

altsource = {
    "name": "Ert Source",
    "iconURL": "https://i.imgur.com/pqIZoZo.jpeg",
    "identifier": "com.ert.source",
    "sourceURL": "https://files-private.vercel.app/altsource.json",
    "apps": [],
    "news": [],
}


def load_sources(path: Path) -> list[str]:
    if not path.exists():
        print(f"Source list not found: {path}", file=sys.stderr)
        sys.exit(1)
    seen = set()
    sources = []
    for line in path.read_text(encoding="utf-8").splitlines():
        url = line.strip()
        if not url or url.startswith("#") or url in seen:
            continue
        seen.add(url)
        sources.append(url)
    return sources


def is_valid_url(url):
    if not url or not isinstance(url, str):
        return False
    try:
        result = urlparse(url)
        return all([result.scheme in ("http", "https"), result.netloc])
    except Exception:
        return False


def sanitize_app(app):
    if not isinstance(app, dict):
        return None

    def clean_text(text):
        if not text or not isinstance(text, str):
            return text
        return re.sub(r"[^\w\s]", "", text).strip()

    for key in ("name", "subtitle", "caption"):
        if key in app:
            app[key] = clean_text(app[key])

    if not app.get("name") or not app.get("bundleIdentifier"):
        return None

    if "iconURL" in app and not is_valid_url(app["iconURL"]):
        app["iconURL"] = "https://placehold.co/512x512"

    if "screenshotURLs" in app and isinstance(app["screenshotURLs"], list):
        app["screenshotURLs"] = [url for url in app["screenshotURLs"] if is_valid_url(url)]

    # AltStore crashes if an app has 0 version definitions
    if "versions" in app and isinstance(app["versions"], list) and app["versions"]:
        for version in app["versions"]:
            if version.get("size", 0) == 0:
                version["size"] = 40756573
    else:
        return None

    content_string = (app.get("name", "") + app.get("subtitle", "") + app.get("localizedDescription", "")).lower()
    if "patreon" in content_string:
        return None

    return app


def get_version_tuple(v):
    if not v:
        return (0,)
    parts = re.findall(r"\d+", str(v))
    return tuple(int(x) for x in parts) if parts else (0,)


def fetch_source_json(source_url: str, flekstore: FlekStoreAPI | None) -> dict | None:
    headers = {"User-Agent": USER_AGENT} if source_url in SOURCES_REQUIRING_UA else {}
    try:
        response = requests.get(source_url, headers=headers, timeout=10)
        response.raise_for_status()
        data = response.json()
        if isinstance(data, dict):
            return data
    except Exception as direct_err:
        print(f"  Direct fetch failed: {direct_err}")
        if flekstore is not None:
            try:
                data = flekstore.get_repo_json(source_url)
                if isinstance(data, dict):
                    print("  Fetched via FlekStore repo/get-json fallback")
                    return data
            except Exception as proxy_err:
                print(f"  FlekStore fallback failed: {proxy_err}")
    return None


def main():
    other_sources = load_sources(LIST_FILE)
    all_collected_apps = []
    flekstore = FlekStoreAPI()

    for source_url in other_sources:
        try:
            print(f"Fetching data from {source_url}")
            source_data = fetch_source_json(source_url, flekstore)
            if not isinstance(source_data, dict):
                print(f"  Skipping non-JSON response from: {source_url}")
                continue

            apps = source_data.get("apps")
            is_pal = source_data.get("isPAL") is True or (
                any(app.get("marketplaceID") for app in apps) if isinstance(apps, list) else False
            )
            if is_pal or "palsource" in source_url.lower():
                print(f"  Skipping AltStore PAL source: {source_url}")
                continue

            if isinstance(apps, list):
                count = 0
                for app in apps:
                    if app.get("paywall") or app.get("closedSource") or app.get("palOnly"):
                        continue
                    sanitized = sanitize_app(app)
                    if sanitized:
                        all_collected_apps.append(sanitized)
                        count += 1
                print(f"  Collected {count} apps from {source_data.get('name', source_url)}")
        except Exception as e:
            print(f"  Error fetching data from {source_url}: {e}")

    apps_by_bid = {}
    for app in all_collected_apps:
        bid = app.get("bundleIdentifier")
        apps_by_bid.setdefault(bid, []).append(app)

    final_apps = []
    used_bundle_identifiers = set()

    for group in apps_by_bid.values():
        group.sort(key=lambda x: get_version_tuple(x.get("version")), reverse=True)
        if not group:
            continue

        newest_version_tuple = get_version_tuple(group[0].get("version"))
        candidates = [a for a in group if get_version_tuple(a.get("version")) == newest_version_tuple]

        for i, app in enumerate(candidates):
            # Truncate history to avoid bloating AltStore client memory
            if "versions" in app and isinstance(app["versions"], list):
                app["versions"] = app["versions"][:1]

            if i > 0:
                app["name"] = f"{app.get('name')} {i}"
                app["bundleIdentifier"] = f"{app.get('bundleIdentifier')}{i}"

            current_bid = app["bundleIdentifier"]
            if current_bid not in used_bundle_identifiers:
                used_bundle_identifiers.add(current_bid)
                final_apps.append(app)

    altsource["apps"] = sorted(final_apps, key=lambda x: x.get("name", "").lower())

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(altsource, f, separators=(",", ":"), ensure_ascii=False)

    CATEGORIES_DIR.mkdir(exist_ok=True)
    for old in CATEGORIES_DIR.glob("*.json"):
        old.unlink()
    by_category: dict[str, list[dict]] = {}
    for app in altsource["apps"]:
        cat = app.get("category") or "uncategorized"
        if not isinstance(cat, str):
            cat = str(cat)
        cat = cat.strip() or "uncategorized"
        slug = re.sub(r"[^a-z0-9._-]+", "-", cat.lower()).strip("-") or "uncategorized"
        by_category.setdefault(slug, []).append(app)

    for slug, apps in sorted(by_category.items()):
        out = {**altsource, "apps": apps}
        with open(CATEGORIES_DIR / f"{slug}.json", "w", encoding="utf-8") as f:
            json.dump(out, f, separators=(",", ":"), ensure_ascii=False)

    print(f"\nGenerated {OUTPUT_FILE.name} with {len(final_apps)} apps and {len(by_category)} category files in {CATEGORIES_DIR.name}/.")


if __name__ == "__main__":
    main()
