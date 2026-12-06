"""Unit tests for Photon Geocoding client, cache, and manifests."""

from __future__ import annotations

import importlib.util
import json
import sys
import types
import unittest
from pathlib import Path

import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
COMP_DIR = ROOT_DIR / "custom_components" / "photon_geocoding"

# Load const and client without requiring homeassistant package
pkg = types.ModuleType("photon_geocoding")
pkg.__path__ = [str(COMP_DIR)]
sys.modules["photon_geocoding"] = pkg

const_spec = importlib.util.spec_from_file_location("photon_geocoding.const", COMP_DIR / "const.py")
assert const_spec and const_spec.loader
const_mod = importlib.util.module_from_spec(const_spec)
sys.modules["photon_geocoding.const"] = const_mod
const_spec.loader.exec_module(const_mod)

client_spec = importlib.util.spec_from_file_location("photon_geocoding.client", COMP_DIR / "client.py")
assert client_spec and client_spec.loader
client_mod = importlib.util.module_from_spec(client_spec)
sys.modules["photon_geocoding.client"] = client_mod
client_spec.loader.exec_module(client_mod)


class _FakeResponse:
    def __init__(self, status: int, payload: dict) -> None:
        self.status = status
        self._payload = payload

    async def json(self, content_type=None):
        return self._payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


class _FakeSession:
    def __init__(self, handler) -> None:
        self._handler = handler
        self.calls: list[tuple[str, dict]] = []

    def get(self, url: str, params: dict | None = None):
        self.calls.append((url, params or {}))
        return self._handler(url, params or {})


class TestPhotonManifests(unittest.TestCase):
    """Validate manifest, services, and translation JSON/YAML files."""

    def test_manifests_and_translations(self) -> None:
        manifest = json.loads((COMP_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["domain"], "photon_geocoding")
        self.assertTrue(manifest["config_flow"])

        services = yaml.safe_load((COMP_DIR / "services.yaml").read_text(encoding="utf-8"))
        self.assertIn("reverse", services)
        self.assertIn("forward", services)

        for rel in ("strings.json", "translations/en.json", "translations/de.json"):
            data = json.loads((COMP_DIR / rel).read_text(encoding="utf-8"))
            self.assertIn("config", data)
            self.assertIn("options", data)

    def test_normalize_base_url(self) -> None:
        self.assertEqual(client_mod.normalize_base_url("https://photon.komoot.io/"), "https://photon.komoot.io")
        with self.assertRaises(ValueError):
            client_mod.normalize_base_url("ftp://example.com")
        with self.assertRaises(ValueError):
            client_mod.normalize_base_url("not-a-url")


class TestPhotonClient(unittest.IsolatedAsyncioTestCase):
    """Test reverse/forward geocoding, caching, and offline stale fallback."""

    async def test_reverse_caches_and_falls_back_when_offline(self) -> None:
        fail_mode = False

        def handler(_url: str, _params: dict):
            if fail_mode:
                return _FakeResponse(503, {})
            return _FakeResponse(
                200,
                {
                    "features": [
                        {
                            "geometry": {"coordinates": [13.405, 52.52]},
                            "properties": {
                                "street": "Karl-Liebknecht-Straße",
                                "housenumber": "1",
                                "postcode": "10178",
                                "city": "Berlin",
                                "country": "Germany",
                                "countrycode": "DE",
                            },
                        }
                    ]
                },
            )

        session = _FakeSession(handler)
        cache = client_mod.PhotonCache(ttl=60)
        client = client_mod.PhotonClient(session=session, base_url="https://photon.komoot.io", cache=cache)

        first = await client.reverse(52.52001, 13.40501)
        self.assertEqual(first["formatted"], "Karl-Liebknecht-Straße 1, 10178 Berlin")
        self.assertFalse(first["cached"])
        self.assertEqual(len(session.calls), 1)

        # Second call within rounded coordinate precision hits cache
        second = await client.reverse(52.52002, 13.40502)
        self.assertTrue(second["cached"])
        self.assertEqual(len(session.calls), 1)

        # Expire cache entry and simulate server outage -> stale fallback succeeds
        key = client_mod.PhotonCache.make_reverse_key(52.52001, 13.40501, "de")
        cache._entries[key]["ts"] = 0
        fail_mode = True
        stale = await client.reverse(52.52001, 13.40501)
        self.assertTrue(stale["cached"])
        self.assertEqual(stale["city"], "Berlin")

    async def test_forward_geocoding(self) -> None:
        session = _FakeSession(
            lambda _u, _p: _FakeResponse(
                200,
                {
                    "features": [
                        {
                            "geometry": {"coordinates": [13.4132, 52.5219]},
                            "properties": {
                                "name": "Alexanderplatz",
                                "city": "Berlin",
                                "country": "Germany",
                            },
                        }
                    ]
                },
            )
        )
        client = client_mod.PhotonClient(session=session, base_url="http://192.168.1.20:2322")
        results = await client.forward("Alexanderplatz Berlin", limit=1)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["latitude"], 52.5219)
        self.assertEqual(results[0]["longitude"], 13.4132)
        self.assertIn("Alexanderplatz", results[0]["formatted"])


if __name__ == "__main__":
    unittest.main()
