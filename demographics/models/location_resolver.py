"""
demographics/models/location_resolver.py
------------------------------------------
Resolves raw location strings to structured location data.

The problem:
  Users write locations in many formats:
    "NYC", "New York City", "NY, USA", "New York",
    "Riyadh 🇸🇦", "KSA", "Saudi Arabia", "الرياض",
    "London, UK", "London, England", "LDN"

We need to normalize all of these to:
    { "country": "United States", "city": "New York",
      "country_code": "US", "lat": 40.71, "lon": -74.00 }

APPROACH:
  1. First: try our local lookup dictionary (fast, no API needed)
  2. Then: try GeoNames API (requires free account)
  3. Fallback: extract country-level info only using simple patterns

WHY NO GOOGLE MAPS API?
  Google Maps API costs money. GeoNames is free.
  Our local dictionary covers the most common locations.
"""

import os
import re
import json
import time
from typing import Optional, Dict, Any
from loguru import logger

try:
    import httpx
    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False

# Simple in-memory cache: location_string → resolved result
# Avoids repeating the same lookups
_location_cache: Dict[str, dict] = {}


class LocationResolver:
    """
    Resolves raw location strings to structured location data.

    Usage:
        resolver = LocationResolver()
        result = resolver.resolve("NYC")
        # Returns: {"country": "United States", "city": "New York",
        #           "country_code": "US", "lat": 40.71, "lon": -74.00}
    """

    def __init__(self):
        """Build the location lookup dictionary."""

        # ── Local lookup dictionary ───────────────────────────
        # Common location aliases → structured data
        # Format: "alias" → (city, country, country_code, lat, lon)
        self.location_lookup = {
            # United States
            "nyc":           ("New York",      "United States", "US",  40.71, -74.00),
            "new york":      ("New York",      "United States", "US",  40.71, -74.00),
            "new york city": ("New York",      "United States", "US",  40.71, -74.00),
            "ny":            ("New York",      "United States", "US",  40.71, -74.00),
            "la":            ("Los Angeles",   "United States", "US",  34.05, -118.24),
            "los angeles":   ("Los Angeles",   "United States", "US",  34.05, -118.24),
            "sf":            ("San Francisco", "United States", "US",  37.77, -122.42),
            "san francisco": ("San Francisco", "United States", "US",  37.77, -122.42),
            "bay area":      ("San Francisco", "United States", "US",  37.77, -122.42),
            "chicago":       ("Chicago",       "United States", "US",  41.88, -87.63),
            "houston":       ("Houston",       "United States", "US",  29.76, -95.37),
            "miami":         ("Miami",         "United States", "US",  25.77, -80.19),
            "seattle":       ("Seattle",       "United States", "US",  47.61, -122.33),
            "boston":        ("Boston",        "United States", "US",  42.36, -71.06),
            "dc":            ("Washington DC", "United States", "US",  38.91, -77.04),
            "washington dc": ("Washington DC", "United States", "US",  38.91, -77.04),
            "usa":           (None,            "United States", "US",  37.09, -95.71),
            "united states": (None,            "United States", "US",  37.09, -95.71),
            "us":            (None,            "United States", "US",  37.09, -95.71),
            "america":       (None,            "United States", "US",  37.09, -95.71),
            "austin":        ("Austin",        "United States", "US",  30.27, -97.74),
            "dallas":        ("Dallas",        "United States", "US",  32.78, -96.80),
            "denver":        ("Denver",        "United States", "US",  39.74, -104.99),
            "atlanta":       ("Atlanta",       "United States", "US",  33.75, -84.39),

            # United Kingdom
            "london":        ("London",        "United Kingdom","GB",  51.51,  -0.13),
            "ldn":           ("London",        "United Kingdom","GB",  51.51,  -0.13),
            "manchester":    ("Manchester",    "United Kingdom","GB",  53.48,  -2.24),
            "birmingham":    ("Birmingham",    "United Kingdom","GB",  52.49,  -1.90),
            "uk":            (None,            "United Kingdom","GB",  55.38,  -3.44),
            "england":       (None,            "United Kingdom","GB",  52.36,  -1.17),
            "britain":       (None,            "United Kingdom","GB",  55.38,  -3.44),

            # Saudi Arabia
            "riyadh":        ("Riyadh",        "Saudi Arabia",  "SA",  24.69,  46.72),
            "jeddah":        ("Jeddah",        "Saudi Arabia",  "SA",  21.54,  39.17),
            "mecca":         ("Mecca",         "Saudi Arabia",  "SA",  21.39,  39.86),
            "medina":        ("Medina",        "Saudi Arabia",  "SA",  24.47,  39.61),
            "ksa":           (None,            "Saudi Arabia",  "SA",  23.89,  45.08),
            "saudi arabia":  (None,            "Saudi Arabia",  "SA",  23.89,  45.08),
            "saudi":         (None,            "Saudi Arabia",  "SA",  23.89,  45.08),
            "الرياض":        ("Riyadh",        "Saudi Arabia",  "SA",  24.69,  46.72),
            "السعودية":      (None,            "Saudi Arabia",  "SA",  23.89,  45.08),

            # UAE
            "dubai":         ("Dubai",         "UAE",           "AE",  25.20,  55.27),
            "abu dhabi":     ("Abu Dhabi",     "UAE",           "AE",  24.47,  54.37),
            "uae":           (None,            "UAE",           "AE",  23.42,  53.85),
            "دبي":           ("Dubai",         "UAE",           "AE",  25.20,  55.27),

            # Egypt
            "cairo":         ("Cairo",         "Egypt",         "EG",  30.04,  31.24),
            "egypt":         (None,            "Egypt",         "EG",  26.82,  30.80),
            "مصر":           (None,            "Egypt",         "EG",  26.82,  30.80),
            "القاهرة":       ("Cairo",         "Egypt",         "EG",  30.04,  31.24),

            # India
            "mumbai":        ("Mumbai",        "India",         "IN",  19.08,  72.88),
            "delhi":         ("Delhi",         "India",         "IN",  28.61,  77.21),
            "bangalore":     ("Bangalore",     "India",         "IN",  12.97,  77.59),
            "india":         (None,            "India",         "IN",  20.59,  78.96),

            # Canada
            "toronto":       ("Toronto",       "Canada",        "CA",  43.65, -79.38),
            "vancouver":     ("Vancouver",     "Canada",        "CA",  49.25, -123.12),
            "canada":        (None,            "Canada",        "CA",  56.13, -106.35),

            # Germany
            "berlin":        ("Berlin",        "Germany",       "DE",  52.52,  13.41),
            "munich":        ("Munich",        "Germany",       "DE",  48.14,  11.58),
            "germany":       (None,            "Germany",       "DE",  51.17,  10.45),

            # France
            "paris":         ("Paris",         "France",        "FR",  48.86,   2.35),
            "france":        (None,            "France",        "FR",  46.23,   2.21),

            # Australia
            "sydney":        ("Sydney",        "Australia",     "AU", -33.87, 151.21),
            "melbourne":     ("Melbourne",     "Australia",     "AU", -37.81, 144.96),
            "australia":     (None,            "Australia",     "AU", -25.27, 133.78),

            # Turkey
            "istanbul":      ("Istanbul",      "Turkey",        "TR",  41.01,  28.95),
            "turkey":        (None,            "Turkey",        "TR",  38.96,  35.24),

            # Pakistan
            "karachi":       ("Karachi",       "Pakistan",      "PK",  24.86,  67.01),
            "lahore":        ("Lahore",        "Pakistan",      "PK",  31.55,  74.35),
            "pakistan":      (None,            "Pakistan",      "PK",  30.38,  69.35),

            # Nigeria
            "lagos":         ("Lagos",         "Nigeria",       "NG",   6.45,   3.47),
            "nigeria":       (None,            "Nigeria",       "NG",   9.08,   8.68),

            # Global / Remote
            "worldwide":     (None,            "Global",        "XX",   0.0,    0.0),
            "global":        (None,            "Global",        "XX",   0.0,    0.0),
            "remote":        (None,            "Remote",        "XX",   0.0,    0.0),
            "earth":         (None,            "Global",        "XX",   0.0,    0.0),
            "🌍":            (None,            "Global",        "XX",   0.0,    0.0),
            "🌎":            (None,            "Global",        "XX",   0.0,    0.0),
        }

        # GeoNames username from environment
        self.geonames_user = os.getenv(
            "GEONAMES_USERNAME", ""
        )

        logger.info(
            f"LocationResolver initialized "
            f"({len(self.location_lookup)} locations in local dict)"
        )

    def _local_lookup(self, location_str: str) -> Optional[dict]:
        """
        Checks our local dictionary first (instant, no API needed).
        Tries the full string, then each word individually.
        """
        # Try full string first
        key = location_str.lower().strip()
        if key in self.location_lookup:
            city, country, code, lat, lon = self.location_lookup[key]
            return {
                "city":         city,
                "country":      country,
                "country_code": code,
                "latitude":     lat,
                "longitude":    lon,
                "source":       "local_dict",
            }

        # Try each comma-separated part
        parts = [p.strip().lower() for p in location_str.split(",")]
        for part in parts:
            if part in self.location_lookup:
                city, country, code, lat, lon = self.location_lookup[part]
                return {
                    "city":         city,
                    "country":      country,
                    "country_code": code,
                    "latitude":     lat,
                    "longitude":    lon,
                    "source":       "local_dict_partial",
                }

        # Try individual words
        words = location_str.lower().split()
        for word in words:
            word = word.strip(".,!?🌍🌎🌏")
            if word in self.location_lookup:
                city, country, code, lat, lon = self.location_lookup[word]
                return {
                    "city":         city,
                    "country":      country,
                    "country_code": code,
                    "latitude":     lat,
                    "longitude":    lon,
                    "source":       "local_dict_word",
                }

        return None

    def _geonames_lookup(
        self, location_str: str
    ) -> Optional[dict]:
        """
        Calls the GeoNames API for locations not in local dict.

        Requires: GEONAMES_USERNAME in .env file
        Free account: https://www.geonames.org/login

        Quota: 1000 requests/hour, 10000/day
        """
        if not self.geonames_user or not HTTPX_AVAILABLE:
            return None

        try:
            url = "http://api.geonames.org/searchJSON"
            params = {
                "q":            location_str,
                "maxRows":      1,
                "username":     self.geonames_user,
                "featureClass": "P",  # Populated places only
                "style":        "SHORT",
            }

            response = httpx.get(url, params=params, timeout=5.0)
            data = response.json()

            geonames = data.get("geonames", [])
            if not geonames:
                return None

            place = geonames[0]
            return {
                "city":         place.get("name"),
                "country":      place.get("countryName"),
                "country_code": place.get("countryCode"),
                "latitude":     float(place.get("lat", 0)),
                "longitude":    float(place.get("lng", 0)),
                "source":       "geonames_api",
            }

        except Exception as e:
            logger.debug(f"GeoNames API failed for '{location_str}': {e}")
            return None

    def _extract_country_only(
        self, location_str: str
    ) -> Optional[dict]:
        """
        Last resort: tries to extract just a country name
        using regex patterns for common country formats.
        """
        # Country code patterns (ISO 2-letter codes)
        country_code_pattern = re.compile(r"\b([A-Z]{2})\b")
        matches = country_code_pattern.findall(location_str.upper())

        # Common ISO country codes
        code_to_country = {
            "US": "United States",   "GB": "United Kingdom",
            "CA": "Canada",          "AU": "Australia",
            "DE": "Germany",         "FR": "France",
            "IN": "India",           "SA": "Saudi Arabia",
            "AE": "UAE",             "EG": "Egypt",
            "PK": "Pakistan",        "NG": "Nigeria",
            "TR": "Turkey",          "JP": "Japan",
            "CN": "China",           "BR": "Brazil",
            "MX": "Mexico",          "ZA": "South Africa",
            "KW": "Kuwait",          "QA": "Qatar",
            "BH": "Bahrain",         "OM": "Oman",
            "JO": "Jordan",          "LB": "Lebanon",
            "IQ": "Iraq",            "MA": "Morocco",
        }

        for code in matches:
            if code in code_to_country:
                return {
                    "city":         None,
                    "country":      code_to_country[code],
                    "country_code": code,
                    "latitude":     None,
                    "longitude":    None,
                    "source":       "country_code_pattern",
                }

        return None

    def resolve(
        self, location_raw: Optional[str]
    ) -> dict:
        """
        Main resolution function. Tries all methods.

        Args:
            location_raw: Raw location string from user profile

        Returns:
            dict with:
              city:         City name or None
              country:      Country name or None
              country_code: ISO 2-letter code or None
              latitude:     Float or None
              longitude:    Float or None
              source:       How we resolved it

        Example:
            result = resolver.resolve("NYC, USA")
            # Returns: {"city": "New York", "country": "United States",
            #           "country_code": "US", "latitude": 40.71,
            #           "longitude": -74.00, "source": "local_dict"}
        """
        # Return empty result for empty input
        if not location_raw or not location_raw.strip():
            return {
                "city":         None,
                "country":      None,
                "country_code": None,
                "latitude":     None,
                "longitude":    None,
                "source":       "empty_input",
            }

        # ── Check cache first ─────────────────────────────────
        cache_key = location_raw.lower().strip()
        if cache_key in _location_cache:
            logger.debug(f"Location cache hit: '{location_raw}'")
            return _location_cache[cache_key]

        # ── Try resolution methods ────────────────────────────
        result = None

        # Method 1: Local dictionary (instant)
        result = self._local_lookup(location_raw)

        # Method 2: GeoNames API (if local fails)
        if not result:
            result = self._geonames_lookup(location_raw)

        # Method 3: Country code extraction (last resort)
        if not result:
            result = self._extract_country_only(location_raw)

        # Method 4: Complete fallback
        if not result:
            result = {
                "city":         None,
                "country":      None,
                "country_code": None,
                "latitude":     None,
                "longitude":    None,
                "source":       "unresolved",
            }
            logger.debug(
                f"Could not resolve location: '{location_raw}'"
            )
        else:
            logger.debug(
                f"Location resolved: '{location_raw}' → "
                f"{result.get('city')}, {result.get('country')} "
                f"[{result.get('source')}]"
            )

        # ── Cache result for future calls ─────────────────────
        _location_cache[cache_key] = result

        # Limit cache size to avoid memory issues
        if len(_location_cache) > 5000:
            # Remove oldest half when cache gets too large
            keys = list(_location_cache.keys())
            for k in keys[:2500]:
                del _location_cache[k]

        return result

    def get_cache_stats(self) -> dict:
        """Returns cache statistics for debugging."""
        return {
            "cached_locations": len(_location_cache),
            "local_dict_size":  len(self.location_lookup),
            "geonames_enabled": bool(self.geonames_user),
        }


# Singleton instance
location_resolver = LocationResolver()
