"""Async HTTP client and in-memory/persistent cache for an external Photon server."""

from __future__ import annotations

import asyncio
import time
from typing import Any
from urllib.parse import urlparse

import aiohttp

from .const import COORD_PRECISION, DEFAULT_CACHE_TTL, DEFAULT_TIMEOUT


class PhotonClientError(Exception):
    """Raised when querying the external Photon instance fails."""


def normalize_base_url(url: str) -> str:
    """Validate and normalize a Photon server base URL."""
    cleaned = url.strip().rstrip("/")
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Invalid Photon server URL")
    return cleaned


def format_photon_address(props: dict[str, Any]) -> str:
    """Format GeoJSON Photon feature properties into a readable address string."""
    street = props.get("street") or props.get("name") or ""
    housenumber = props.get("housenumber") or ""
    street_part = f"{street} {housenumber}".strip()

    postcode = props.get("postcode") or ""
    city = (
        props.get("city")
        or props.get("town")
        or props.get("village")
        or props.get("municipality")
        or props.get("county")
        or ""
    )
    city_part = f"{postcode} {city}".strip()

    parts = [p for p in (street_part, city_part) if p]
    if not parts:
        country = props.get("country") or ""
        state = props.get("state") or ""
        parts = [p for p in (state, country) if p]
    return ", ".join(parts) if parts else "Unknown"


def parse_photon_feature(feature: dict[str, Any], cached: bool = False) -> dict[str, Any]:
    """Convert a GeoJSON feature from Photon into a normalized dictionary."""
    props = feature.get("properties") or {}
    coords = (feature.get("geometry") or {}).get("coordinates") or []
    lon = float(coords[0]) if len(coords) >= 2 else None
    lat = float(coords[1]) if len(coords) >= 2 else None
    return {
        "formatted": format_photon_address(props),
        "name": props.get("name"),
        "street": props.get("street"),
        "housenumber": props.get("housenumber"),
        "postcode": props.get("postcode"),
        "city": props.get("city") or props.get("town") or props.get("village"),
        "district": props.get("district"),
        "state": props.get("state"),
        "country": props.get("country"),
        "countrycode": props.get("countrycode"),
        "osm_type": props.get("osm_type"),
        "osm_id": props.get("osm_id"),
        "latitude": lat,
        "longitude": lon,
        "cached": cached,
    }


class PhotonCache:
    """Coordinate-rounded cache with TTL and offline stale-entry fallback."""

    def __init__(self, ttl: int = DEFAULT_CACHE_TTL, initial_data: dict[str, Any] | None = None) -> None:
        self._ttl = ttl
        self._entries: dict[str, dict[str, Any]] = dict(initial_data or {})

    @staticmethod
    def make_reverse_key(lat: float, lon: float, lang: str) -> str:
        """Build a rounded coordinate cache key."""
        return f"rev:{round(lat, COORD_PRECISION)}:{round(lon, COORD_PRECISION)}:{lang}"

    def get(self, key: str, allow_stale: bool = False) -> dict[str, Any] | None:
        """Return cached payload if present (and fresh unless allow_stale=True)."""
        entry = self._entries.get(key)
        if not entry:
            return None
        age = time.time() - float(entry.get("ts", 0))
        if not allow_stale and age > self._ttl:
            return None
        result = dict(entry["data"])
        result["cached"] = True
        return result

    def set(self, key: str, data: dict[str, Any]) -> None:
        """Store a payload with the current timestamp."""
        self._entries[key] = {"ts": time.time(), "data": dict(data)}

    def export_data(self) -> dict[str, Any]:
        """Export cache dictionary for persistent storage."""
        return dict(self._entries)


class PhotonClient:
    """Thin async HTTP client for an external Photon geocoding instance."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        base_url: str,
        language: str = "de",
        radius: float = 1.0,
        timeout: int = DEFAULT_TIMEOUT,
        cache: PhotonCache | None = None,
    ) -> None:
        self._session = session
        self._base_url = normalize_base_url(base_url)
        self._language = language
        self._radius = radius
        self._timeout = timeout
        self._cache = cache or PhotonCache()

    @property
    def cache(self) -> PhotonCache:
        """Return the client's cache instance."""
        return self._cache

    async def _get_json(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        url = f"{self._base_url}{path}"
        try:
            async with asyncio.timeout(self._timeout):
                async with self._session.get(url, params=params) as resp:
                    if resp.status >= 400:
                        raise PhotonClientError(f"Photon HTTP {resp.status} for {path}")
                    return await resp.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
            raise PhotonClientError(f"Photon request failed: {err}") from err

    async def reverse(
        self,
        latitude: float,
        longitude: float,
        language: str | None = None,
        radius: float | None = None,
    ) -> dict[str, Any]:
        """Resolve coordinates to an address via /reverse, using cache and stale fallback."""
        lang = language or self._language
        rad = radius if radius is not None else self._radius
        cache_key = PhotonCache.make_reverse_key(latitude, longitude, lang)

        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached

        params = {
            "lat": f"{latitude:.6f}",
            "lon": f"{longitude:.6f}",
            "lang": lang,
            "radius": f"{rad}",
        }
        try:
            payload = await self._get_json("/reverse", params)
        except PhotonClientError:
            stale = self._cache.get(cache_key, allow_stale=True)
            if stale is not None:
                return stale
            raise

        features = payload.get("features") or []
        if not features:
            return {
                "formatted": f"{latitude:.4f}, {longitude:.4f}",
                "latitude": latitude,
                "longitude": longitude,
                "cached": False,
            }

        parsed = parse_photon_feature(features[0], cached=False)
        parsed["latitude"] = latitude
        parsed["longitude"] = longitude
        self._cache.set(cache_key, parsed)
        return parsed

    async def forward(
        self,
        query: str,
        language: str | None = None,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """Resolve a free-text address or place query to coordinates via /api."""
        cleaned = query.strip()
        if not cleaned:
            raise ValueError("Query must not be empty")
        lang = language or self._language
        params = {
            "q": cleaned,
            "lang": lang,
            "limit": str(max(1, min(20, limit))),
        }
        payload = await self._get_json("/api", params)
        return [parse_photon_feature(feat, cached=False) for feat in (payload.get("features") or [])]

    async def check_connection(self) -> None:
        """Verify that the configured external Photon server responds."""
        await self.forward("Berlin", limit=1)
