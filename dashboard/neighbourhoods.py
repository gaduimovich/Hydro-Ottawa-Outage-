"""
dashboard/neighbourhoods.py — Static mapping from 1-decimal lat/lng grid cells
to human-readable Ottawa neighbourhood names.

Grid cells are keyed by (round(lat, 1), round(lng, 1)) tuples, which correspond
to roughly 11km x 7km blocks at Ottawa's latitude.
"""

NEIGHBOURHOOD_MAP: dict[tuple[float, float], str] = {
    (45.4, -75.7): "Centretown/Downtown",
    (45.4, -75.6): "Sandy Hill/Lowertown",
    (45.3, -75.7): "Old Ottawa South/Glebe",
    (45.3, -75.8): "Nepean",
    (45.3, -75.9): "Barrhaven",
    (45.4, -75.8): "Westboro/Hintonburg",
    (45.5, -75.5): "Orleans",
    (45.5, -75.6): "Gloucester",
    (45.3, -75.6): "Alta Vista",
    (45.4, -75.9): "Bells Corners",
    (45.3, -76.0): "Stittsville",
    (45.5, -75.7): "Vanier/Overbrook",
    (45.3, -75.5): "Riverside South",
    (45.4, -75.5): "Blackburn Hamlet",
    (45.3, -76.1): "Kanata",
    (45.5, -75.9): "Kanata North",
    (45.5, -75.8): "Bridlewood",
    (45.2, -75.7): "Manotick",
    (45.2, -75.9): "Barrhaven South",
}


def lookup(lat: float, lng: float) -> str:
    """Return the neighbourhood name for the given coordinates.

    Rounds lat and lng to 1 decimal place and looks up in NEIGHBOURHOOD_MAP.
    Falls back to a formatted coordinate string like "45.4, -75.7" if not found.

    Args:
        lat: Latitude in decimal degrees.
        lng: Longitude in decimal degrees.

    Returns:
        Neighbourhood name string, or formatted coordinate fallback.
    """
    key = (round(lat, 1), round(lng, 1))
    if key in NEIGHBOURHOOD_MAP:
        return NEIGHBOURHOOD_MAP[key]
    return f"{key[0]}, {key[1]}"
