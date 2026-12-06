# Home Assistant: Photon Geocoding

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2024.1%2B-41BDF5.svg)](https://www.home-assistant.io/)

A lightweight Home Assistant client integration for **reverse and forward geocoding** using an **existing external or self-hosted Photon instance** (OpenStreetMap-based, e.g. `https://photon.komoot.io` or your own LAN Photon server).

## Why Use This Integration?

- **No Heavy Local Server**: Connects strictly to an existing Photon API instead of hosting multi-gigabyte map databases inside Home Assistant.
- **Privacy & Control**: Point to your own self-hosted Photon instance or use a public endpoint with coordinate-rounded caching (~11 m) to minimize outbound requests.
- **Automatic Entity Enrichment**: Creates address sensors (`sensor.*_address`) with structured attributes (`street`, `housenumber`, `postcode`, `city`, `country`) for selected `person.*` and `device_tracker.*` entities.
- **Service Actions**: Exposes `photon_geocoding.reverse` and `photon_geocoding.forward` with response data for automations and dashboards.

## Installation (HACS)

1. Open **HACS → Integrations → ⋮ → Custom repositories**.
2. Add `https://github.com/adromir/ha-photon-geocoding` with category **Integration**.
3. Install **Photon Geocoding** and restart Home Assistant.
4. Go to **Settings → Devices & Services → Add Integration → Photon Geocoding**.

## Service Examples

### Reverse Geocoding

```yaml
action: photon_geocoding.reverse
data:
  latitude: 52.5200
  longitude: 13.4050
  language: de
response_variable: address
```

### Forward Geocoding

```yaml
action: photon_geocoding.forward
data:
  query: "Alexanderplatz Berlin"
  limit: 3
response_variable: places
```

## Disclaimer

This integration relies on the availability and rate limits of the configured Photon server. Always respect fair-use policies when using public endpoints.

## License

MIT License — Author: **Adromir** (<https://github.com/adromir>)
