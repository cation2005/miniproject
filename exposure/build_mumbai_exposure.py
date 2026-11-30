import numpy as np
import pandas as pd
import rasterio

from rasterio.windows import Window
from scipy.spatial import cKDTree

RASTER = "data/worldpop/ind_ppp_2020_1km_Aggregated.tif"
FORECAST = "data/forecast.csv"
OUTPUT = "data/exposure.csv"

print("Loading Mumbai PM2.5 forecasts...")

fc = pd.read_csv(FORECAST)
fc["forecast_time"] = pd.to_datetime(
    fc["forecast_time"], format="mixed", utc=True
)

fc = fc[
    (fc["city"] == "Mumbai") &
    (fc["pollutant"].str.lower() == "pm25")
].copy()

if fc.empty:
    raise ValueError("No Mumbai PM2.5 forecasts found.")

fc = fc.dropna(subset=["lat", "lon", "value", "forecast_time"])

# Keep only timestamps supported by at least 5 distinct stations.
station_counts = fc.groupby("forecast_time")["station_id"].nunique()
reliable_times = station_counts[station_counts >= 5].index
fc = fc[fc["forecast_time"].isin(reliable_times)].copy()

if fc.empty:
    raise ValueError("No reliable Mumbai timestamps with at least 5 stations.")

print("Forecast rows:", len(fc))
print("Reliable forecast timestamps:", fc["forecast_time"].nunique())
print("Station count distribution:")
print(fc.groupby("forecast_time")["station_id"].nunique().value_counts().sort_index())

print("\nExtracting population grid...")

with rasterio.open(RASTER) as src:
    margin = 0.08

    lon_min = fc["lon"].min() - margin
    lon_max = fc["lon"].max() + margin
    lat_min = fc["lat"].min() - margin
    lat_max = fc["lat"].max() + margin

    r0, c0 = src.index(lon_min, lat_max)
    r1, c1 = src.index(lon_max, lat_min)

    r0 = max(0, r0)
    c0 = max(0, c0)
    r1 = min(src.height - 1, r1)
    c1 = min(src.width - 1, c1)

    height = r1 - r0 + 1
    width = c1 - c0 + 1

    population = src.read(
        1,
        window=Window(c0, r0, width, height)
    ).astype("float64")

    rows, cols = np.meshgrid(
        np.arange(r0, r1 + 1),
        np.arange(c0, c1 + 1),
        indexing="ij"
    )

    lons = src.transform.c + (cols.ravel() + 0.5) * src.transform.a
    lats = src.transform.f + (rows.ravel() + 0.5) * src.transform.e

    populations = population.ravel()

    valid = np.isfinite(populations) & (populations >= 0)

    if src.nodata is not None:
        valid &= populations != src.nodata

    lats = lats[valid]
    lons = lons[valid]
    populations = populations[valid]

print("Valid population cells:", len(populations))

if len(populations) == 0:
    raise ValueError("No valid population cells found.")

print("\nInterpolating station forecasts...")

# Scale longitude by latitude so distance is approximately geographic.
mean_lat = float(np.mean(lats))
cell_points = np.column_stack([
    lons * np.cos(np.radians(mean_lat)),
    lats
])

records = []

for timestamp, group in fc.groupby("forecast_time"):
    group = group.drop_duplicates("station_id", keep="last")

    station_points = np.column_stack([
        group["lon"].to_numpy() * np.cos(np.radians(mean_lat)),
        group["lat"].to_numpy()
    ])

    station_values = group["value"].to_numpy(dtype=float)

    tree = cKDTree(station_points)
    k = min(4, len(station_points))

    distances, indices = tree.query(cell_points, k=k)

    if k == 1:
        distances = distances[:, None]
        indices = indices[:, None]

    weights = 1 / np.maximum(distances, 1e-10) ** 2

    exact = distances[:, 0] < 1e-10

    interpolated = (
        np.sum(weights * station_values[indices], axis=1) /
        np.sum(weights, axis=1)
    )

    interpolated[exact] = station_values[indices[exact, 0]]

    frame = pd.DataFrame({
        "forecast_time": timestamp,
        "city": "Mumbai",
        "cell_id": [
            f"MUM_{i}_{j}" for i, j in zip(
                rows.ravel()[valid] - r0,
                cols.ravel()[valid] - c0
            )
        ],
        "lat": lats,
        "lon": lons,
        "population": np.round(populations, 1),
        "pollution_value": np.round(interpolated, 2),
        "exposure_score": np.round(
            populations * interpolated, 1
        ),
        "schools_count": 0.0,
        "hospitals_count": 0.0
    })

    records.append(frame)

    print(
        timestamp,
        "| cells:", len(frame),
        "| stations:", len(group)
    )

mumbai = pd.concat(records, ignore_index=True)

print("\nAppending Mumbai to exposure.csv...")

existing = pd.read_csv(OUTPUT)
existing = existing[existing["city"] != "Mumbai"]

combined = pd.concat(
    [existing, mumbai],
    ignore_index=True
)

combined.to_csv(OUTPUT, index=False)

print("\nSUCCESS")
print("Mumbai exposure rows:", len(mumbai))
print("Mumbai grid cells:", mumbai["cell_id"].nunique())
print("Mumbai timestamps:", mumbai["forecast_time"].nunique())
print("\nFinal city counts:")
print(combined.groupby("city").size())
