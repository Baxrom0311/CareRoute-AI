from __future__ import annotations

import json
import math
import os
from urllib import error, request


TEXT_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
FIELD_MASK = ",".join(
    [
        "places.id",
        "places.displayName",
        "places.formattedAddress",
        "places.location",
        "places.googleMapsUri",
        "places.rating",
        "places.userRatingCount",
        "places.currentOpeningHours",
        "places.regularOpeningHours",
        "places.nationalPhoneNumber",
        "places.websiteUri",
    ]
)


SPECIALIST_QUERIES = {
    "family_physician": "family doctor clinic",
    "pulmonology": "pulmonologist clinic",
    "cardiology": "cardiologist clinic",
    "neurology": "neurologist clinic",
    "gastroenterology": "gastroenterologist clinic",
    "dentistry": "dentist clinic",
    "dermatology": "dermatologist clinic",
    "otolaryngology": "ENT clinic",
    "urology": "urologist clinic",
    "orthopedics": "orthopedic clinic",
    "psychiatry": "psychiatrist clinic",
    "general_surgery": "general surgery hospital",
    "emergency": "emergency hospital",
    "pediatrics": "pediatric clinic",
}


SPECIALIST_LABELS = {
    "family_physician": "Terapevt / Family doctor",
    "pulmonology": "Pulmonolog",
    "cardiology": "Kardiolog",
    "neurology": "Nevrolog",
    "gastroenterology": "Gastroenterolog",
    "dentistry": "Stomatolog",
    "dermatology": "Dermatolog",
    "otolaryngology": "LOR / ENT",
    "urology": "Urolog",
    "orthopedics": "Ortoped yoki travmatolog",
    "psychiatry": "Psixiatr yoki klinik psixolog",
    "general_surgery": "Umumiy jarroh",
    "emergency": "Shoshilinch yordam bo'limi",
    "pediatrics": "Pediatr",
}


TYPE_HINTS = {
    "family_physician": "doctor",
    "pulmonology": "doctor",
    "cardiology": "doctor",
    "neurology": "doctor",
    "gastroenterology": "doctor",
    "dentistry": "dentist",
    "dermatology": "doctor",
    "otolaryngology": "doctor",
    "urology": "doctor",
    "orthopedics": "doctor",
    "psychiatry": "doctor",
    "general_surgery": "hospital",
    "emergency": "hospital",
    "pediatrics": "doctor",
}


REGION_CODES = {
    "Uzbekistan": "UZ",
    "Turkey": "TR",
    "United Arab Emirates": "AE",
    "United Kingdom": "GB",
    "United States": "US",
    "South Korea": "KR",
    "Singapore": "SG",
}


def haversine_km(lat1, lon1, lat2, lon2):
    radius_km = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return radius_km * c


def opening_hours_label(place: dict):
    current = place.get("currentOpeningHours") or {}
    regular = place.get("regularOpeningHours") or {}

    open_now = current.get("openNow")
    if open_now is True:
        return "Open now"
    if open_now is False:
        return "Closed now"

    descriptions = regular.get("weekdayDescriptions") or []
    if descriptions:
        return descriptions[0]
    return "Hours unavailable"


def build_text_query(location: dict, specialist_key: str, urgency: str):
    mode = location.get("mode")
    city = location.get("city")
    country = location.get("country")
    base_query = SPECIALIST_QUERIES.get(specialist_key, "medical clinic")

    if mode == "browser" and location.get("latitude") is not None and location.get("longitude") is not None:
        return base_query
    if urgency == "emergency":
        return f"{base_query} near {city or ''} {country or ''}".strip()
    if city and country:
        return f"{base_query} near {city}, {country}"
    if city:
        return f"{base_query} near {city}"
    if country:
        return f"{base_query} in {country}"
    return base_query


def normalize_google_place(place: dict, location: dict, specialist_key: str):
    coordinates = place.get("location") or {}
    latitude = coordinates.get("latitude")
    longitude = coordinates.get("longitude")
    request_lat = location.get("latitude")
    request_lon = location.get("longitude")

    distance_km = None
    if all(value is not None for value in [request_lat, request_lon, latitude, longitude]):
        distance_km = round(haversine_km(request_lat, request_lon, latitude, longitude), 1)

    return {
        "id": place.get("id") or place.get("name"),
        "name": (place.get("displayName") or {}).get("text", "Unknown clinic"),
        "city": location.get("city", ""),
        "country": location.get("country", ""),
        "latitude": latitude,
        "longitude": longitude,
        "address": place.get("formattedAddress", ""),
        "rating": place.get("rating", 0),
        "user_rating_count": place.get("userRatingCount", 0),
        "price_band": "Google Maps",
        "open_hours": opening_hours_label(place),
        "specialties": [specialist_key],
        "specialty_labels": [SPECIALIST_LABELS.get(specialist_key, specialist_key)],
        "distance_km": distance_km,
        "maps_url": place.get("googleMapsUri") or place.get("websiteUri") or "",
        "phone_number": place.get("nationalPhoneNumber"),
        "website_uri": place.get("websiteUri"),
        "source": "google_maps",
    }


def fetch_google_places(location: dict, specialist_key: str, urgency: str, limit: int = 3):
    api_key = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not api_key:
        return None

    payload = {
        "textQuery": build_text_query(location, specialist_key, urgency),
        "maxResultCount": max(5, limit * 2),
        "languageCode": "en",
        "includedType": TYPE_HINTS.get(specialist_key, "doctor"),
        "strictTypeFiltering": False,
        "rankPreference": "DISTANCE" if location.get("latitude") is not None and location.get("longitude") is not None else "RELEVANCE",
    }

    region_code = REGION_CODES.get(location.get("country"))
    if region_code:
        payload["regionCode"] = region_code

    if location.get("latitude") is not None and location.get("longitude") is not None:
        payload["locationBias"] = {
            "circle": {
                "center": {
                    "latitude": location["latitude"],
                    "longitude": location["longitude"],
                },
                "radius": 30000.0 if urgency == "emergency" else 15000.0,
            }
        }

    req = request.Request(
        TEXT_SEARCH_URL,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": FIELD_MASK,
        },
    )

    try:
        with request.urlopen(req, timeout=12) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (error.HTTPError, error.URLError, TimeoutError, json.JSONDecodeError):
        return None

    places = data.get("places") or []
    if not places:
        return None

    normalized = [normalize_google_place(place, location, specialist_key) for place in places]
    normalized.sort(
        key=lambda item: (
            item["distance_km"] if item["distance_km"] is not None else 99999,
            -(item.get("rating") or 0),
        )
    )
    return normalized[:limit]
