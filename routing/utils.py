import csv
import math
from functools import lru_cache
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent.parent
FUEL_DATA_PATH = BASE_DIR / "fuel_prices.csv"
USER_AGENT = "route-api/1.0 (github.com/yourorg)"


def load_fuel_stations():
    stations = []
    with FUEL_DATA_PATH.open(newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            stations.append(
                {
                    "name": row["name"],
                    "address": row["address"],
                    "city": row["city"],
                    "state": row["state"],
                    "latitude": float(row["latitude"]),
                    "longitude": float(row["longitude"]),
                    "price": float(row["price"]),
                }
            )
    return stations


@lru_cache(maxsize=1)
def get_fuel_stations():
    return load_fuel_stations()


def distance_miles(lat1, lon1, lat2, lon2):
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return 3958.7613 * c


def build_route_mile_markers(coords):
    miles = [0.0]
    for i in range(1, len(coords)):
        prev = coords[i - 1]
        current = coords[i]
        miles.append(miles[-1] + distance_miles(prev[1], prev[0], current[1], current[0]))
    return miles


def geocode_address(address):
    url = "https://nominatim.openstreetmap.org/search"
    params = {
        "q": address,
        "format": "json",
        "limit": 1,
        "countrycodes": "us",
    }
    headers = {"User-Agent": USER_AGENT}
    response = requests.get(url, params=params, headers=headers, timeout=15)
    response.raise_for_status()
    data = response.json()
    if not data:
        raise ValueError(f"Unable to geocode address: {address}")
    return float(data[0]["lat"]), float(data[0]["lon"])


def get_route_data(start_lat, start_lon, end_lat, end_lon):
    url = (
        "https://router.project-osrm.org/route/v1/driving/"
        f"{start_lon},{start_lat};{end_lon},{end_lat}"
    )
    params = {
        "overview": "full",
        "geometries": "geojson",
        "annotations": "distance,duration",
    }
    response = requests.get(url, params=params, timeout=20)
    response.raise_for_status()
    payload = response.json()
    if payload.get("code") != "Ok" or not payload.get("routes"):
        raise ValueError("Unable to retrieve route from OSRM")
    route = payload["routes"][0]
    geometry = route["geometry"]["coordinates"]
    return {
        "distance_miles": route["distance"] * 0.000621371,
        "duration_seconds": route["duration"],
        "geometry": geometry,
    }


def find_candidate_stations(route_geometry, corridor_miles=30.0):
    route_miles = build_route_mile_markers(route_geometry)
    candidates = []
    stations = get_fuel_stations()
    if not route_geometry or not route_miles:
        return []
    for station in stations:
        best_distance = float("inf")
        best_route_mile = 0.0
        for idx, point in enumerate(route_geometry):
            dist = distance_miles(station["latitude"], station["longitude"], point[1], point[0])
            if dist < best_distance:
                best_distance = dist
                best_route_mile = route_miles[idx]
        if best_distance <= corridor_miles:
            station_copy = station.copy()
            station_copy.update(
                {
                    "route_mile": best_route_mile,
                    "corridor_miles": best_distance,
                }
            )
            candidates.append(station_copy)
    return sorted(candidates, key=lambda s: s["route_mile"])


def select_fuel_stops(route_distance, candidates, mpg=10.0, max_range=500.0):
    if route_distance <= 0 or not candidates:
        return [], 0.0, 0.0

    total_gallons = route_distance / mpg
    stops = []
    start_station = None
    start_zone = [s for s in candidates if s["route_mile"] <= 20.0]
    if start_zone:
        start_station = min(start_zone, key=lambda s: s["price"])
    else:
        reachable = [s for s in candidates if s["route_mile"] <= max_range]
        if not reachable:
            raise ValueError("No fuel station reachable from origin within vehicle range.")
        start_station = min(reachable, key=lambda s: s["price"])
    stops.append(start_station)
    current_location = start_station["route_mile"]
    while current_location + max_range < route_distance:
        reachable = [
            s
            for s in candidates
            if s["route_mile"] > current_location + 0.1 and s["route_mile"] <= current_location + max_range
        ]
        if not reachable:
            raise ValueError("Unable to find a reachable fuel station before running out of range.")
        next_stop = min(reachable, key=lambda s: (s["price"], -s["route_mile"]))
        if next_stop["route_mile"] <= current_location:
            raise ValueError("Route station selection did not progress forward.")
        stops.append(next_stop)
        current_location = next_stop["route_mile"]

    total_cost = 0.0
    for idx, stop in enumerate(stops):
        next_mile = route_distance if idx == len(stops) - 1 else stops[idx + 1]["route_mile"]
        segment_distance = max(0.0, next_mile - stop["route_mile"])
        total_cost += (segment_distance / mpg) * stop["price"]

    return stops, round(total_cost, 2), round(total_gallons, 2)
