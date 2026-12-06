"""Constants for the Photon Geocoding integration."""

DOMAIN = "photon_geocoding"

CONF_BASE_URL = "base_url"
CONF_LANGUAGE = "language"
CONF_RADIUS = "radius"
CONF_TRACKED_ENTITIES = "tracked_entities"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_BASE_URL = "https://photon.komoot.io"
DEFAULT_LANGUAGE = "de"
DEFAULT_RADIUS = 1.0
DEFAULT_SCAN_INTERVAL = 300
DEFAULT_TIMEOUT = 10
DEFAULT_CACHE_TTL = 86400
COORD_PRECISION = 4

SUPPORTED_LANGUAGES = ["de", "en", "id", "fr", "es", "it", "nl"]

SERVICE_REVERSE = "reverse"
SERVICE_FORWARD = "forward"

STORAGE_KEY = f"{DOMAIN}_cache"
STORAGE_VERSION = 1
