import os
import requests
import pandas as pd
from pathlib import Path

BASE = "https://api.openaq.org/v3"
HEADERS = {"X-API-Key": ""}

# Load API key
for line in Path(".env").read_text().splitlines():
    if line.strip().startswith("OPENAQ_API_KEY="):
        HEADERS["X-API-Key"] = line.split("=", 1)[1].strip().strip('"').strip("'")

if not HEADERS["X-API-Key"]:
    raise SystemExit("API key not found in .env")

# Match the existing dataset's date range
raw = pd.read_csv("data/raw_openaq.csv")
raw["timestamp"] = pd.to_datetime(raw["timestamp"], utc=True)
date_from = raw["timestamp"].min().strftime("%Y-%m-%dT%H:%M:%SZ")
date_to = raw["timestamp"].max().strftime("%Y-%m-%dT%H:%M:%SZ")

print("Downloading Mumbai PM2.5 data")
print("Date range:", date_from, "to", date_to)

# Find Mumbai-area monitoring locations
response = requests.get(
    f"{BASE}/locations",
    headers=HEADERS,
    params={
        "coordinates": "19.0760,72.8777",
        "radius": 25000,
        "parameters_id": 2,
        "limit": 1000
    },
    timeout=30
)
response.raise_for_status()
locations = response.json().get("results", [])

rows = []
seen_sensors = set()

for location in locations:
    coords = location.get("coordinates") or {}
    lat = coords.get("latitude")
    lon = coords.get("longitude")

    if lat is None or lon is None:
        continue

    for sensor in location.get("sensors", []):
        parameter = sensor.get("parameter", {}).get("name", "").lower()
        sensor_id = sensor.get("id")

        if parameter not in ("pm25", "pm2.5") or not sensor_id:
            continue
        if sensor_id in seen_sensors:
            continue

        seen_sensors.add(sensor_id)
        print("Fetching:", location.get("name"), "| sensor", sensor_id)

        page = 1
        while True:
            r = requests.get(
                f"{BASE}/sensors/{sensor_id}/hours",
                headers=HEADERS,
                params={
                    "datetime_from": date_from,
                    "datetime_to": date_to,
                    "limit": 1000,
                    "page": page
                },
                timeout=45
            )
            r.raise_for_status()
            payload = r.json()
            results = payload.get("results", [])

            if not results:
                break

            for item in results:
                period = item.get("period") or {}
                dt = (period.get("datetimeFrom") or {}).get("utc")
                value = item.get("value")

                if dt is None or value is None:
                    continue

                rows.append({
                    "timestamp": dt,
                    "city": "Mumbai",
                    "station_id": location.get("id"),
                    "station_name": location.get("name", "Unknown"),
                    "lat": lat,
                    "lon": lon,
                    "parameter": "pm25",
                    "value": value,
                    "units": item.get("parameter", {}).get("units", "µg/m³")
                })

            if len(results) < 1000:
                break
            page += 1

if not rows:
    raise SystemExit(
        "No historical Mumbai readings returned for this date range. "
        "Check sensor coverage or try a newer date range."
    )

mumbai = pd.DataFrame(rows)
mumbai["timestamp"] = pd.to_datetime(mumbai["timestamp"], utc=True)
mumbai["value"] = pd.to_numeric(mumbai["value"], errors="coerce")
mumbai = mumbai.dropna(subset=["timestamp", "value"])
mumbai = mumbai[mumbai["value"] >= 0]

# Merge duplicate sensors at the same location and hour
mumbai = (
    mumbai.groupby(
        ["timestamp", "city", "station_id", "station_name", "lat", "lon",
         "parameter", "units"],
        as_index=False
    )["value"].mean()
)

output = "data/mumbai_openaq.csv"
mumbai.to_csv(output, index=False)

print("\nMumbai download completed")
print("Readings:", len(mumbai))
print("Stations:", mumbai["station_id"].nunique())
print("Saved:", output)
print(mumbai.groupby("station_name").size().sort_values(ascending=False).head(15))
