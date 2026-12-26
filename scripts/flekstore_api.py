"""Small FlekStore Nest API client (reverse-engineered from HAR capture).

Endpoints confirmed in capture:
- GET  /category
- GET  /app?page=&search=&filter=
- GET  /news/published
- GET  /warning/{warning_id}
- POST /repo/get-json  {"link": "<repo url>"}
"""

from __future__ import annotations

from typing import Any

import requests

DEFAULT_BASE_URL = "https://nestapi.flekstore.com"
DEFAULT_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://flekstore.com",
    "Referer": "https://flekstore.com/",
}


class FlekStoreAPI:
    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        *,
        session: requests.Session | None = None,
        headers: dict[str, str] | None = None,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.session = session or requests.Session()
        self.timeout = timeout
        self.session.headers.update(DEFAULT_HEADERS)
        if headers:
            self.session.headers.update(headers)

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        url = self.base_url + "/" + path.lstrip("/")
        kwargs.setdefault("timeout", self.timeout)
        resp = self.session.request(method, url, **kwargs)
        resp.raise_for_status()
        if not resp.content:
            return None
        ctype = resp.headers.get("content-type", "")
        if "json" in ctype or resp.text[:1] in "[{":
            return resp.json()
        return resp.text

    def get_categories(self) -> list[dict[str, Any]]:
        """List app categories."""
        return self._request("GET", "/category")

    def list_apps(
        self,
        *,
        page: int = 0,
        search: str | bool = False,
        filter: str | None = "updates",
    ) -> list[dict[str, Any]]:
        """List/browse apps. `search` and `filter` match the captured query shape."""
        params: dict[str, Any] = {"page": page, "search": search}
        if filter is not None:
            params["filter"] = filter
        return self._request("GET", "/app", params=params)

    def get_news(self) -> list[dict[str, Any]]:
        """List published news items."""
        return self._request("GET", "/news/published")

    def get_warning(self, warning_id: int | str) -> dict[str, Any]:
        """Fetch a warning by id."""
        return self._request("GET", f"/warning/{warning_id}")

    def get_repo_json(self, link: str) -> dict[str, Any]:
        """Fetch/resolve an external AltStore-style repo via FlekStore backend."""
        return self._request("POST", "/repo/get-json", json={"link": link})


if __name__ == "__main__":
    api = FlekStoreAPI()
    cats = api.get_categories()
    apps = api.list_apps(page=0, search=False, filter="updates")
    news = api.get_news()
    print(f"categories={len(cats)} apps={len(apps)} news={len(news)}")
    print("first app:", apps[0]["name"] if apps else None)
