import json
import numpy as np
import pandas as pd
import plotly.graph_objects as go


def _polygons(geometry):
    if not geometry:
        return []
    if geometry["type"] == "Polygon":
        return [geometry["coordinates"]]
    if geometry["type"] == "MultiPolygon":
        return geometry["coordinates"]
    return []


def _inside_ring(lon_grid, lat_grid, ring):
    lon = lon_grid.ravel()
    lat = lat_grid.ravel()

    coords = np.asarray(ring, dtype=float)
    if len(coords) < 4:
        return np.zeros(lon.shape, dtype=bool)

    xmin, ymin = coords[:, 0].min(), coords[:, 1].min()
    xmax, ymax = coords[:, 0].max(), coords[:, 1].max()

    candidates = np.where(
        (lon >= xmin) & (lon <= xmax) &
        (lat >= ymin) & (lat <= ymax)
    )[0]

    result = np.zeros(lon.shape, dtype=bool)
    if len(candidates) == 0:
        return result

    x = lon[candidates]
    y = lat[candidates]
    inside = np.zeros(len(candidates), dtype=bool)

    j = len(coords) - 1
    for i in range(len(coords)):
        xi, yi = coords[i]
        xj, yj = coords[j]

        crosses = ((yi > y) != (yj > y)) & (
            x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi
        )
        inside ^= crosses
        j = i

    result[candidates] = inside
    return result


def _xyz(lat, lon, center_lat, center_lon, radius=1.0):
    lat = np.radians(np.asarray(lat, dtype=float))
    lon = np.radians(np.asarray(lon, dtype=float))
    clat = np.radians(center_lat)
    clon = np.radians(center_lon)

    vx = np.cos(lat) * np.cos(lon)
    vy = np.cos(lat) * np.sin(lon)
    vz = np.sin(lat)

    east = -np.sin(clon) * vx + np.cos(clon) * vy
    north = (
        -np.sin(clat) * np.cos(clon) * vx
        - np.sin(clat) * np.sin(clon) * vy
        + np.cos(clat) * vz
    )
    front = (
        np.cos(clat) * np.cos(clon) * vx
        + np.cos(clat) * np.sin(clon) * vy
        + np.sin(clat) * vz
    )

    return radius * east, radius * north, radius * front


def build_globe_figure(
    city, ft, exposure, hotspots, forecast_time, layers,
    centres, zoom, yaw, pitch, country_file, station_names
):
    with open(country_file, "r", encoding="utf-8") as file:
        geo = json.load(file)

    focus_lat, focus_lon = centres[city]
    center_lat = float(np.clip(focus_lat + pitch, -80, 80))
    center_lon = focus_lon + yaw

    # Build a shaded globe surface using country polygons.
    latitudes = np.linspace(-88, 88, 48)
    longitudes = np.linspace(-180, 180, 96)
    lon_grid, lat_grid = np.meshgrid(longitudes, latitudes)
    land = np.zeros(lon_grid.shape, dtype=np.float32)

    flat_land = land.ravel()

    for feature in geo["features"]:
        properties = feature.get("properties", {})
        country_name = str(
            properties.get("ADMIN", properties.get("NAME", ""))
        ).lower()
        is_india = country_name == "india"

        for polygon in _polygons(feature.get("geometry")):
            if not polygon:
                continue
            inside = _inside_ring(lon_grid, lat_grid, polygon[0])
            if is_india:
                flat_land[inside] = 2
            else:
                flat_land[inside & (flat_land == 0)] = 1

    land = flat_land.reshape(lon_grid.shape)

    sx, sy, sz = _xyz(
        lat_grid, lon_grid, center_lat, center_lon, radius=1.0
    )

    fig = go.Figure()

    fig.add_trace(go.Surface(
        x=sx, y=sy, z=sz,
        surfacecolor=land,
        colorscale=[
            [0.0, "#071b32"], [0.333, "#071b32"],
            [0.334, "#263b50"], [0.666, "#263b50"],
            [0.667, "#101a2b"], [1.0, "#101a2b"],
        ],
        cmin=0, cmax=2,
        showscale=False,
        hoverinfo="skip",
        lighting=dict(
            ambient=0.85, diffuse=0.45,
            specular=0.15, roughness=0.9
        ),
        name="Earth",
    ))

    # Draw country borders, highlighting India's boundary.
    border_x, border_y, border_z = [], [], []
    india_x, india_y, india_z = [], [], []

    for feature in geo["features"]:
        properties = feature.get("properties", {})
        country_name = str(
            properties.get("ADMIN", properties.get("NAME", ""))
        ).lower()
        target = (
            (india_x, india_y, india_z)
            if country_name == "india"
            else (border_x, border_y, border_z)
        )

        for polygon in _polygons(feature.get("geometry")):
            for ring in polygon:
                if len(ring) < 2:
                    continue
                step = max(1, len(ring) // 180)
                points = ring[::step]
                if points[-1] != ring[-1]:
                    points.append(ring[-1])

                coords = np.asarray(points, dtype=float)
                x, y, z = _xyz(
                    coords[:, 1], coords[:, 0],
                    center_lat, center_lon, radius=1.004
                )
                target[0].extend(x.tolist() + [None])
                target[1].extend(y.tolist() + [None])
                target[2].extend(z.tolist() + [None])

    fig.add_trace(go.Scatter3d(
        x=border_x, y=border_y, z=border_z,
        mode="lines",
        line=dict(color="#536b80", width=1),
        hoverinfo="skip",
        name="Country boundaries",
    ))

    fig.add_trace(go.Scatter3d(
        x=india_x, y=india_y, z=india_z,
        mode="lines",
        line=dict(color="#72d9d2", width=3),
        hoverinfo="skip",
        name="India boundary",
    ))

    # Population exposure layer.
    if "Exposure" in layers and exposure is not None and len(exposure):
        exp = exposure.copy()
        for col in ["lat", "lon", "exposure_score"]:
            exp[col] = pd.to_numeric(exp[col], errors="coerce")
        exp = exp.dropna(subset=["lat", "lon", "exposure_score"])
        if len(exp) > 1200:
            exp = exp.iloc[::max(1, len(exp) // 1200)]

        if len(exp):
            x, y, z = _xyz(
                exp.lat, exp.lon, center_lat, center_lon, 1.018
            )
            fig.add_trace(go.Scatter3d(
                x=x, y=y, z=z,
                mode="markers",
                marker=dict(
                    size=3,
                    color=exp.exposure_score,
                    colorscale="YlOrRd",
                    opacity=0.75,
                    showscale=False,
                ),
                text=exp["population"].astype(str),
                hovertemplate=(
                    "Population: %{text}<br>"
                    "Exposure score: %{marker.color:.2f}"
                    "<extra>Exposure</extra>"
                ),
                name="Population exposure",
            ))

    # Forecast PM2.5 monitoring stations.
    if "Forecast PM2.5" in layers and ft is not None and len(ft):
        stations = ft.copy()
        for col in ["lat", "lon", "value"]:
            stations[col] = pd.to_numeric(stations[col], errors="coerce")
        stations = stations.dropna(subset=["lat", "lon", "value"])

        if len(stations):
            x, y, z = _xyz(
                stations.lat, stations.lon, center_lat, center_lon, 1.03
            )
            names = [
                station_names.get(str(s), f"Station {s}")
                for s in stations.station_id
            ]
            categories = [
                "Good" if v <= 30 else
                "Satisfactory" if v <= 60 else
                "Moderate" if v <= 90 else
                "Poor" if v <= 120 else
                "Very Poor" if v <= 250 else "Severe"
                for v in stations.value
            ]

            fig.add_trace(go.Scatter3d(
                x=x, y=y, z=z,
                mode="markers",
                marker=dict(
                    size=7,
                    color=stations.value,
                    colorscale=[
                        [0.0, "#00e676"], [0.2, "#c6ff00"],
                        [0.4, "#ffea00"], [0.6, "#ff9100"],
                        [0.8, "#ff1744"], [1.0, "#d500f9"],
                    ],
                    cmin=0,
                    cmax=max(250, float(stations.value.quantile(0.98))),
                    colorbar=dict(title="PM2.5", x=1.02),
                    line=dict(color="white", width=1),
                ),
                text=names,
                customdata=np.column_stack([
                    stations.station_id.astype(str),
                    stations.value.round(1).astype(str),
                    categories,
                ]),
                hovertemplate=(
                    "<b>%{text}</b><br>"
                    "Station: %{customdata[0]}<br>"
                    "PM2.5: %{customdata[1]} µg/m³<br>"
                    "Category: %{customdata[2]}"
                    "<extra></extra>"
                ),
                name="Forecast PM2.5",
            ))

    # Significant hotspots.
    if (
        "Hotspots" in layers and hotspots is not None
        and {"city", "forecast_time", "is_significant", "lat", "lon"}
        .issubset(hotspots.columns)
    ):
        h = hotspots[
            (hotspots["city"] == city)
            & (hotspots["forecast_time"] == forecast_time)
            & hotspots["is_significant"].astype(str).str.lower().isin(
                ["true", "1"]
            )
        ].copy()

        if len(h):
            h["lat"] = pd.to_numeric(h["lat"], errors="coerce")
            h["lon"] = pd.to_numeric(h["lon"], errors="coerce")
            h = h.dropna(subset=["lat", "lon"])
            if len(h):
                x, y, z = _xyz(h.lat, h.lon, center_lat, center_lon, 1.04)
                fig.add_trace(go.Scatter3d(
                    x=x, y=y, z=z,
                    mode="markers",
                    marker=dict(
                        size=12, color="#ff00e5",
                        symbol="diamond",
                        line=dict(color="white", width=1),
                    ),
                    text=["Significant hotspot"] * len(h),
                    hovertemplate="%{text}<extra></extra>",
                    name="Significant hotspots",
                ))

    # City-centre markers.
    city_lats = [centres[c][0] for c in centres]
    city_lons = [centres[c][1] for c in centres]
    x, y, z = _xyz(city_lats, city_lons, center_lat, center_lon, 1.045)

    fig.add_trace(go.Scatter3d(
        x=x, y=y, z=z,
        mode="markers+text",
        marker=dict(
            size=[12 if c == city else 7 for c in centres],
            color=["#ffffff" if c == city else "#8ca9c2" for c in centres],
            symbol="diamond",
            line=dict(color="#07111f", width=1),
        ),
        text=list(centres.keys()),
        textposition="top center",
        hovertemplate="<b>%{text}</b><extra>City centre</extra>",
        name="City centres",
    ))

    eye_z = max(1.18, 3.0 / float(zoom))

    fig.update_layout(
        height=900,
        margin=dict(l=0, r=25, t=10, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#eaf4ff"),
        legend=dict(
            orientation="h", y=0.02, x=0.02,
            bgcolor="rgba(5,15,28,0.55)"
        ),
        scene=dict(
            bgcolor="rgba(0,0,0,0)",
            xaxis=dict(visible=False, range=[-1.25, 1.25]),
            yaxis=dict(visible=False, range=[-1.25, 1.25]),
            zaxis=dict(visible=False, range=[-1.25, 1.25]),
            aspectmode="cube",
            dragmode="orbit",
            camera=dict(
                eye=dict(x=0, y=0, z=eye_z),
                up=dict(x=0, y=1, z=0),
            ),
        ),
        transition=dict(duration=250, easing="cubic-in-out"),
    )

    return fig
