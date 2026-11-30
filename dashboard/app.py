import os

import folium
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from globe import build_globe_figure
from folium.plugins import HeatMap
from streamlit_folium import st_folium

st.set_page_config(page_title="Air Quality Risk Map", page_icon="", layout="wide")

st.markdown("""

<style>
.stApp {
    background: radial-gradient(ellipse at top left, #102943, #08111f 55%, #060b14);
    color: #eaf4ff;
}
.block-container {
    padding-top: 1.15rem;
    padding-bottom: 2.5rem;
    max-width: 1500px;
}
[data-testid="stHeader"] {
    background: rgba(8,17,31,.82);
}
.hero {
    background: linear-gradient(115deg, #122b47, #124b61 55%, #087f8c);
    padding: 1.5rem 1.7rem;
    border: 1px solid #35d8d0;
    border-radius: 18px;
    margin-bottom: 1.3rem;
    box-shadow: 0 12px 38px #00c6ff20;
}
.hero h1 {
    margin: 0;
    font-size: clamp(1.4rem, 3vw, 2rem);
    color: #ffffff;
    font-weight: 850;
    letter-spacing: -.03em;
}
.hero p {
    margin: .45rem 0 0;
    color: #d5f5ff;
    font-size: .98rem;
}
[data-testid="stMetric"] {
    background: linear-gradient(145deg, #13253a, #0d192a);
    border: 1px solid #294760;
    padding: .9rem 1rem;
    border-radius: 14px;
    box-shadow: 0 7px 22px #00000020;
    min-height: 110px;
}
[data-testid="stMetricLabel"] {
    color: #b5cce0 !important;
    font-weight: 600;
}
[data-testid="stMetricValue"] {
    color: #32e6d0 !important;
    font-weight: 800;
}
button[data-baseweb="tab"] {
    font-weight: 700;
    color: #b8cce0;
    border-radius: 10px 10px 0 0;
    padding-top: .7rem;
    padding-bottom: .7rem;
}
button[data-baseweb="tab"][aria-selected="true"] {
    color: #32e6d0;
    background: #153149;
    border-bottom: 2px solid #32e6d0;
}
[data-testid="stTabs"] [data-baseweb="tab-list"] {
    gap: .35rem;
    border-bottom: 1px solid #263b50;
}
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0e1d30, #091321);
    border-right: 1px solid #20364c;
}
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 {
    color: #eaf4ff;
}
[data-testid="stSidebar"] label {
    color: #c5d8e9 !important;
}
[data-testid="stDataFrame"],
[data-testid="stTable"] {
    border: 1px solid #263e54;
    border-radius: 12px;
    overflow: hidden;
}
[data-testid="stAlert"] {
    border-radius: 12px;
}
hr {
    border-color: #263b50;
}
@media (max-width: 700px) {
    .block-container {
        padding-left: 1rem;
        padding-right: 1rem;
    }
    .hero {
        padding: 1.1rem;
    }
}
</style>

<div class="hero"><h1> Spatiotemporal Atmospheric Risk Dashboard</h1>
<p>Forecast PM2.5 · hotspots · population exposure · Bangalore · Delhi · Mumbai</p></div>
""", unsafe_allow_html=True)


# PIXEL_THEME
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Press+Start+2P&family=VT323&display=swap');
*, *::before, *::after {border-radius:0 !important;}
.stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp button p
  {font-family:'VT323', monospace !important;}
.stApp p, .stApp li, .stApp label {font-size:1.25rem;}
h1, h2, h3, .hero h1, button[data-baseweb="tab"] p, [data-testid="stMetricLabel"] p
  {font-family:'Press Start 2P', monospace !important; line-height:1.6;}
h2 {font-size:1.1rem !important;} h3 {font-size:.9rem !important;}
.hero {background:#3b5dc9 !important; border:4px solid #f4f4f4; box-shadow:6px 6px 0 #000 !important;}
.hero h1 {font-size:1.15rem !important; color:#ffcd75 !important; text-shadow:3px 3px 0 #000;}
.hero p {font-size:1.2rem !important; color:#f4f4f4 !important;}
div[data-testid="stMetric"] {background:#333c57 !important; border:4px solid #73eff7 !important;
  box-shadow:6px 6px 0 #000 !important;}
div[data-testid="stMetricLabel"] p {font-size:.55rem !important; color:#f4f4f4 !important;}
div[data-testid="stMetricValue"] {font-family:'Press Start 2P', monospace !important;
  font-size:1.3rem !important; color:#a7f070 !important;}
button[data-baseweb="tab"] {background:#333c57; border:3px solid #566c86; margin-right:6px;}
button[data-baseweb="tab"] p {font-size:.6rem !important;}
button[data-baseweb="tab"][aria-selected="true"] {background:#ffcd75; border-color:#fff;}
button[data-baseweb="tab"][aria-selected="true"] p {color:#1a1c2c !important;}
div[data-baseweb="tab-highlight"], div[data-baseweb="tab-border"] {display:none;}
section[data-testid="stSidebar"] {background:#29366f !important; border-right:4px solid #f4f4f4;}
.stButton button, div[data-baseweb="select"] > div, .stTextInput input, .stNumberInput input
  {border:3px solid #f4f4f4 !important; box-shadow:4px 4px 0 #000;}
div[data-testid="stAlert"] {border:3px solid #f4f4f4; box-shadow:4px 4px 0 #000;}
iframe {border:4px solid #f4f4f4; box-shadow:6px 6px 0 #000;}
.stApp::after {content:""; position:fixed; inset:0; pointer-events:none; z-index:9999;
  background:repeating-linear-gradient(0deg, rgba(0,0,0,.10) 0 2px, transparent 2px 4px);}
</style>""", unsafe_allow_html=True)


@st.cache_data
def load(path):
    return pd.read_csv(path) if os.path.exists(path) else None


fc = load("data/forecast.csv")
ex = load("data/exposure.csv")
hs = load("data/hotspots.csv")
cmp_ = load("report/arima_stable_comparison.csv")

# Normalize timestamps to UTC before comparing forecast and exposure data.
for frame in [fc, ex, hs]:
    if frame is not None and "forecast_time" in frame.columns:
        frame["forecast_time"] = pd.to_datetime(
            frame["forecast_time"], format="mixed", utc=True,
            errors="coerce"
        )
if fc is None:
    st.error("data/forecast.csv not found.")
    st.stop()

CENTRES = {"Bangalore": (12.9716, 77.5946), "Delhi": (28.6139, 77.2090), "Mumbai": (19.0760, 72.8777)}
BINS = [0, 30, 60, 90, 120, 250, 10000]
LABELS = ["Good", "Satisfactory", "Moderate", "Poor", "Very poor", "Severe"]
COLOURS = ["#00e676", "#c6ff00", "#ffea00", "#ff9100", "#ff1744", "#d500f9"]



def pm25_aqi(v):
    ranges = [
        (0, 30, 0, 50),
        (30, 60, 51, 100),
        (60, 90, 101, 200),
        (90, 120, 201, 300),
        (120, 250, 301, 400),
        (250, 500, 401, 500),
    ]
    v = max(0.0, float(v))
    for lo, hi, ilo, ihi in ranges:
        if v <= hi:
            return round(ilo + (v - lo) * (ihi - ilo) / (hi - lo))
    return 500


def pm25_category(v):
    if v <= 30:
        return "Good"
    if v <= 60:
        return "Satisfactory"
    if v <= 90:
        return "Moderate"
    if v <= 120:
        return "Poor"
    if v <= 250:
        return "Very Poor"
    return "Severe"


station_names = {}
try:
    _stations = pd.read_csv("data/stations.csv")
    if {"station_id", "station_name"}.issubset(_stations.columns):
        station_names = dict(zip(
            _stations["station_id"].astype(str),
            _stations["station_name"].astype(str)
        ))
except Exception:
    pass

def colour(v):
    return COLOURS[min(int(pd.cut([v], BINS, labels=False)[0]), 5)]


# ---------- sidebar ----------
# Apply a city selected on the globe before creating the sidebar widget.
if "pending_city" in st.session_state:
    st.session_state["selected_city"] = st.session_state.pop("pending_city")

st.session_state.setdefault("selected_city", list(CENTRES)[0])
st.session_state.setdefault("risk_map_open", False)
st.session_state.setdefault("globe_instance", 0)

st.sidebar.header("Controls")
city = st.sidebar.selectbox(
    "City", list(CENTRES), key="selected_city"
)
f = fc[(fc.city == city) & (fc.pollutant == "pm25")]
times = sorted(f.forecast_time.unique())
t = st.sidebar.select_slider("Forecast time", options=times, value=times[0])
layers = st.sidebar.multiselect(
    "Map layers", ["Forecast PM2.5", "Exposure", "Hotspots"],
    default=["Forecast PM2.5", "Exposure", "Hotspots"])
ft = f[f.forecast_time == t]
e = ex[(ex.city == city) & (ex.forecast_time == t)] if ex is not None else None

tab_map, tab_fc, tab_ex, tab_model, tab_alert, tab_plan, tab_about = st.tabs(
    ["Risk Map", "Forecast", "Exposure", "Model Comparison",
     "Alerts", "Rescue Planner", "About"])


# ---------- risk map ----------
with tab_map:
    if not st.session_state.risk_map_open:
        st.subheader("🌍 Select a City to Explore")
        st.caption(
            "Click Bangalore, Delhi or Mumbai on the globe to open "
            "its detailed pollution risk map."
        )

        globe_fig = build_globe_figure(
            city=city,
            ft=ft,
            exposure=e,
            hotspots=hs,
            forecast_time=t,
            layers=layers,
            centres=CENTRES,
            zoom=2.1,
            yaw=0,
            pitch=0,
            country_file="data/maps/countries.geojson",
            station_names=station_names,
        )

        globe_key = f"city_selection_globe_{st.session_state.globe_instance}"

        globe_event = st.plotly_chart(
            globe_fig,
            use_container_width=True,
            config={
                "scrollZoom": True,
                "displayModeBar": True,
                "displaylogo": False,
                "responsive": True,
            },
            on_select="rerun",
            selection_mode="points",
            key=globe_key,
        )

        # The city-centre trace is the final trace in the globe.
        selected_points = []
        try:
            selected_points = globe_event.selection.points
        except (AttributeError, TypeError):
            try:
                selected_points = globe_event.get("selection", {}).get("points", [])
            except AttributeError:
                pass

        city_names = list(CENTRES.keys())
        city_trace_number = len(globe_fig.data) - 1

        for point in selected_points:
            if point.get("curve_number") == city_trace_number:
                point_index = point.get(
                    "point_index", point.get("pointNumber")
                )
                if point_index is not None and 0 <= int(point_index) < len(city_names):
                    st.session_state["pending_city"] = city_names[int(point_index)]
                    st.session_state["risk_map_open"] = True
                    st.rerun()

        st.markdown("### Or choose a city")
        city_columns = st.columns(len(city_names))

        for index, name in enumerate(city_names):
            if city_columns[index].button(
                f"Explore {name}",
                key=f"explore_{name}_{st.session_state.globe_instance}",
                use_container_width=True,
            ):
                st.session_state["pending_city"] = name
                st.session_state["risk_map_open"] = True
                st.rerun()

        st.caption(
            "Drag the globe to rotate it. Use the mouse wheel to zoom. "
            "Select a city marker or use the city buttons."
        )

    else:
        if st.button("← Back to Globe", key="back_to_globe"):
            st.session_state.risk_map_open = False
            st.session_state.globe_instance += 1
            st.rerun()

        st.subheader(f"Pollution Risk Map — {city}")

        c1, c2, c3, c4, c5 = st.columns(5)

        station_count = ft.station_id.nunique()
        average_pm25 = ft.value.mean()
        highest_pm25 = ft.value.max()
        stations_over_15 = int(
            ft.groupby("station_id").value.max().gt(15).sum()
        )

        if hs is not None and {
            "city", "forecast_time", "is_significant"
        }.issubset(hs.columns):
            selected_hotspots = hs[
                (hs["city"] == city)
                & (hs["forecast_time"] == t)
                & (
                    hs["is_significant"]
                    .astype(str)
                    .str.lower()
                    .isin(["true", "1"])
                )
            ]
            hotspot_count = len(selected_hotspots)
        else:
            hotspot_count = 0

        c1.metric("Monitoring Stations", f"{station_count}")
        c2.metric("Average PM2.5", f"{average_pm25:.1f} µg/m³")
        c3.metric("Highest Forecast", f"{highest_pm25:.1f} µg/m³")
        c4.metric("Stations Above 15", f"{stations_over_15}")
        c5.metric("Significant Hotspots", f"{hotspot_count}")

        if e is not None and len(e):
            poor = e[e.pollution_value > 90].population.sum()
            st.metric("Population in Poor-or-Worse Areas", f"{poor:,.0f}")

        st.caption(
            f"Selected forecast time: {t} · "
            "Station values are forecasts, not guaranteed real-time measurements."
        )

        # Detailed interactive city map.
        m = folium.Map(
            location=CENTRES[city],
            zoom_start=11,
            tiles="OpenStreetMap",
        )

        m.get_root().html.add_child(folium.Element(
            "<style>.leaflet-tile-pane{filter:invert(1) "
            "hue-rotate(180deg) brightness(1.1) contrast(.9);}</style>"
        ))

        if "Exposure" in layers and e is not None and len(e):
            eh = e[e.exposure_score > 0.05 * e.exposure_score.max()]
            if len(eh):
                weights = (
                    eh.exposure_score / eh.exposure_score.max()
                ).values
                HeatMap(
                    [[a, b, c] for a, b, c in zip(eh.lat, eh.lon, weights)],
                    radius=14,
                    blur=18,
                    min_opacity=0.35,
                    gradient={
                        0.2: "#00e5ff",
                        0.5: "#ffea00",
                        0.8: "#ff6d00",
                        1.0: "#ff1744",
                    },
                ).add_to(m)

        if "Forecast PM2.5" in layers:
            for r in ft.itertuples():
                station_name = station_names.get(
                    str(r.station_id), f"Station {r.station_id}"
                )
                category = pm25_category(float(r.value))

                popup_html = (
                    f"<b>{station_name}</b><br>"
                    f"Station ID: {r.station_id}<br>"
                    f"PM2.5: {float(r.value):.1f} µg/m³<br>"
                    f"Estimated PM2.5 AQI sub-index: {pm25_aqi(r.value)}<br>"
                    f"Category: {category}<br>"
                    f"Coordinates: {float(r.lat):.5f}, {float(r.lon):.5f}<br>"
                    f"Forecast time: {t}"
                )

                folium.CircleMarker(
                    location=(r.lat, r.lon),
                    radius=9,
                    color="#ffffff",
                    weight=2,
                    fill_color=colour(r.value),
                    fill=True,
                    fill_opacity=1,
                    popup=folium.Popup(popup_html, max_width=320),
                    tooltip=f"Click for details: {station_name}",
                ).add_to(m)

        if "Hotspots" in layers:
            if hs is None:
                st.info("hotspots.csv is not available yet.")
            else:
                h = hs[
                    (hs.city == city)
                    & (hs.forecast_time == t)
                    & (
                        hs.is_significant.astype(str)
                        .str.lower()
                        .isin(["true", "1"])
                    )
                ]

                for r in h.itertuples():
                    folium.CircleMarker(
                        location=(r.lat, r.lon),
                        radius=18,
                        color="#ff00e5",
                        weight=4,
                        fill=False,
                        tooltip=f"Significant hotspot (Gi* z={r.gi_zscore:.1f})",
                    ).add_to(m)

        st.markdown("### Interactive City Map")
        st.caption(
            "Zoom and pan around the city. Click a coloured station marker "
            "to open its detailed information."
        )

        map_data = st_folium(
            m,
            height=600,
            use_container_width=True,
            key=f"risk_map_{city}",
        )

        # Show the nearest station's details after a map click.
        clicked = (
            map_data.get("last_object_clicked")
            if isinstance(map_data, dict)
            else None
        )

        if clicked and len(ft):
            try:
                clicked_lat = float(clicked["lat"])
                clicked_lon = float(clicked["lng"])

                station_data = ft.copy()
                station_data["lat"] = pd.to_numeric(
                    station_data["lat"], errors="coerce"
                )
                station_data["lon"] = pd.to_numeric(
                    station_data["lon"], errors="coerce"
                )
                station_data = station_data.dropna(
                    subset=["lat", "lon", "value"]
                )

                if len(station_data):
                    lat_distance = station_data["lat"] - clicked_lat
                    lon_distance = (
                        station_data["lon"] - clicked_lon
                    ) * 0.9
                    distances = (
                        lat_distance ** 2 + lon_distance ** 2
                    ) ** 0.5

                    nearest_index = distances.idxmin()
                    nearest_distance = float(distances.loc[nearest_index])

                    if nearest_distance < 0.03:
                        station = station_data.loc[nearest_index]
                        station_id = str(station["station_id"])
                        station_name = station_names.get(
                            station_id, f"Station {station_id}"
                        )

                        st.markdown("### Selected Station Details")
                        d1, d2, d3 = st.columns(3)
                        d1.metric("Station", station_name)
                        d2.metric(
                            "PM2.5",
                            f"{float(station['value']):.1f} µg/m³",
                        )
                        d3.metric(
                            "AQI Sub-index",
                            str(pm25_aqi(float(station["value"]))),
                        )

                        st.write(
                            f"**Station ID:** {station_id}  \n"
                            f"**Category:** {pm25_category(float(station['value']))}  \n"
                            f"**Coordinates:** {float(station['lat']):.5f}, "
                            f"{float(station['lon']):.5f}  \n"
                            f"**Forecast time:** {t}"
                        )
            except (KeyError, TypeError, ValueError):
                pass

        st.markdown("""
        <div style="
            background: linear-gradient(135deg, #10243a, #0b1727);
            border: 1px solid #294760;
            border-radius: 14px;
            padding: 16px 18px;
            margin-top: 12px;
        ">
          <h4 style="margin:0 0 12px 0;color:#eaf4ff;">
             Map Legend
          </h4>
          <div style="display:flex;flex-wrap:wrap;gap:12px 22px;color:#d5e6f5;">
            <span><b>0–30</b> · Good</span>
            <span><b>31–60</b> · Satisfactory</span>
            <span><b>61–90</b> · Moderate</span>
            <span><b>91–120</b> · Poor</span>
            <span><b>121–250</b> · Very Poor</span>
            <span><b>Above 250</b> · Severe</span>
            <span><b>Pink ring</b> · Significant hotspot</span>
            <span><b>Heat layer</b> · Relative population exposure</span>
          </div>
          <p style="margin:12px 0 0;color:#a9c1d6;font-size:0.85rem;">
            Marker colours show PM2.5 concentration categories.
            Hotspots are shown only when supported by the hotspot dataset.
            The heat layer represents relative exposure intensity.
          </p>
        </div>
        """, unsafe_allow_html=True)

        st.caption(
            "Forecasts are estimates, not live measurements. "
            "Map coverage depends on available monitoring stations and data."
        )

# ---------- forecast ----------
with tab_fc:
    st.subheader(f"PM2.5 forecast by station: {city}")
    top = f[f.horizon_hours == f.horizon_hours.max()].nlargest(5, "value").station_id.tolist()
    pick = st.multiselect("Stations", sorted(f.station_id.astype(str).unique()),
                          default=[str(s) for s in top])
    piv = (f.assign(station_id=f.station_id.astype(str))
             .pivot_table(index="forecast_time", columns="station_id", values="value"))
    if pick:
        st.line_chart(piv[pick])
    st.markdown(f"**Stations at {t}**")
    tbl = ft[["station_id", "value", "lat", "lon"]].sort_values("value", ascending=False).copy()
    tbl["category"] = pd.cut(tbl.value, BINS, labels=LABELS)
    st.dataframe(tbl.rename(columns={"value": "PM2.5 (µg/m³)"}),
                 use_container_width=True, hide_index=True)

# ---------- exposure ----------
with tab_ex:
    st.subheader(f"Population exposure: {city}")

    if ex is None or ex.empty:
        st.warning("Exposure dataset is unavailable.")
    else:
        city_exposure = ex[ex["city"] == city].copy()

        if city_exposure.empty:
            st.warning(f"No exposure data available for {city}.")
        else:
            exposure_times = sorted(
                city_exposure["forecast_time"].dropna().unique()
            )

            if not exposure_times:
                st.warning("No valid exposure timestamps found.")
            else:
                selected_exposure_time = st.select_slider(
                    "Exposure forecast time",
                    options=exposure_times,
                    value=exposure_times[-1],
                    format_func=lambda x: x.strftime(
                        "%d %b %Y, %H:%M UTC"
                    ),
                    key="exposure_time"
                )

                e_view = city_exposure[
                    city_exposure["forecast_time"] == selected_exposure_time
                ].copy()

                e_view["category"] = pd.cut(
                    e_view["pollution_value"], BINS, labels=LABELS
                )

                total_population = e_view["population"].sum()

                exposed_population = e_view.loc[
                    e_view["category"].isin(
                        ["Poor", "Very poor", "Severe"]
                    ),
                    "population"
                ].sum()

                exposure_percentage = (
                    exposed_population / total_population * 100
                    if total_population > 0 else 0
                )

                st.caption(
                    f"Showing {len(e_view):,} population grid cells · "
                    f"{selected_exposure_time.strftime('%d %b %Y, %H:%M UTC')}"
                )

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Mapped population",
                    f"{total_population:,.0f}"
                )
                col2.metric(
                    "Population in Poor-or-worse areas",
                    f"{exposed_population:,.0f}"
                )
                col3.metric(
                    "Population exposure",
                    f"{exposure_percentage:.2f}%"
                )

                st.markdown("**People by air-quality category**")
                st.bar_chart(
                    e_view.groupby(
                        "category", observed=False
                    )["population"].sum()
                )

                st.markdown("**10 highest-exposure cells**")
                st.dataframe(
                    e_view.nlargest(10, "exposure_score")[
                        [
                            "lat", "lon", "population",
                            "pollution_value", "exposure_score",
                            "schools_count", "hospitals_count"
                        ]
                    ],
                    use_container_width=True,
                    hide_index=True
                )

# ---------- model comparison ----------
with tab_model:
    st.subheader("ARIMA Forecast Accuracy — PM2.5")

    if cmp_ is None:
        st.error("ARIMA comparison report not found.")
    else:
        required = {
            "city", "horizon_h", "mae", "rmse", "valid_test_points"
        }

        if not required.issubset(cmp_.columns):
            st.error("ARIMA comparison report has an unexpected format.")
        else:
            metrics = cmp_.copy()

            for col in ["mae", "rmse", "valid_test_points", "horizon_h"]:
                metrics[col] = pd.to_numeric(metrics[col], errors="coerce")

            metrics = metrics.dropna(
                subset=["mae", "rmse", "valid_test_points", "horizon_h"]
            )

            metrics["mae_weighted"] = (
                metrics["mae"] * metrics["valid_test_points"]
            )
            metrics["rmse_weighted"] = (
                metrics["rmse"] * metrics["valid_test_points"]
            )

            summary = (
                metrics.groupby("horizon_h")
                .agg(
                    total_points=("valid_test_points", "sum"),
                    mae_total=("mae_weighted", "sum"),
                    rmse_total=("rmse_weighted", "sum"),
                )
                .reset_index()
            )

            summary["Weighted MAE"] = (
                summary["mae_total"] / summary["total_points"]
            )
            summary["Weighted mean station RMSE"] = (
                summary["rmse_total"] / summary["total_points"]
            )

            st.markdown("#### Overall accuracy")

            a, b, c = st.columns(3)

            for col, horizon in zip([a, b, c], [6, 24, 72]):
                row = summary[summary["horizon_h"] == horizon]

                if not row.empty:
                    col.metric(
                        f"{horizon}-hour MAE",
                        f"{row.iloc[0]['Weighted MAE']:.2f}"
                    )

            chart = summary.set_index("horizon_h")[
                ["Weighted MAE", "Weighted mean station RMSE"]
            ]

            st.markdown("#### Error by forecast horizon")
            st.line_chart(chart)

            st.dataframe(
                summary[
                    [
                        "horizon_h",
                        "total_points",
                        "Weighted MAE",
                        "Weighted mean station RMSE",
                    ]
                ].rename(columns={
                    "horizon_h": "Forecast horizon (hours)",
                    "total_points": "Validation points",
                }).round(2),
                use_container_width=True,
                hide_index=True,
            )

            st.markdown("#### City-wise performance")

            city_summary = (
                metrics.groupby(["city", "horizon_h"])
                .agg(
                    total_points=("valid_test_points", "sum"),
                    mae_total=("mae_weighted", "sum"),
                    rmse_total=("rmse_weighted", "sum"),
                )
                .reset_index()
            )

            city_summary["Weighted MAE"] = (
                city_summary["mae_total"] / city_summary["total_points"]
            )
            city_summary["Weighted mean station RMSE"] = (
                city_summary["rmse_total"] / city_summary["total_points"]
            )

            st.dataframe(
                city_summary[
                    [
                        "city",
                        "horizon_h",
                        "total_points",
                        "Weighted MAE",
                        "Weighted mean station RMSE",
                    ]
                ].round(2),
                use_container_width=True,
                hide_index=True,
            )

            st.caption(
                "Metrics are weighted by the number of validation points. "
                "Weighted mean station RMSE is an average of station-level "
                "RMSE values; it is not the pooled RMSE across all observations. "
                "Results are based on the available validation data."
            )

# ---------- alerts ----------
with tab_alert:
    st.subheader(f" Air Quality Alert Centre — {city}")
    st.caption(
        "Alerts are calculated from available forecast data. "
        "Thresholds below are configurable project settings."
    )

    a1, a2 = st.columns(2)
    lead = a1.selectbox(
        "Look-ahead window (hours)",
        [6, 12, 24, 48, 72],
        index=0,
        key="alert_lead"
    )
    thr = a2.slider(
        "Alert threshold, PM2.5 (µg/m³)",
        min_value=5,
        max_value=30,
        value=15,
        step=1,
        key="alert_threshold"
    )

    win = f[f.horizon_hours <= lead]

    if win.empty:
        st.warning("No forecast records are available for this time window.")
    else:
        peak = (
            win.groupby("station_id")["value"]
            .max()
            .rename("peak")
            .reset_index()
        )

        first = (
            win[win.value > thr]
            .sort_values("horizon_hours")
            .groupby("station_id")["horizon_hours"]
            .first()
            .rename("first_exceeds_h")
            .reset_index()
        )

        res = peak.merge(first, on="station_id", how="left")
        res["category"] = res["peak"].apply(pm25_category)
        res["severity"] = res["peak"].apply(
            lambda v: (
                "Very High" if v > 90
                else "High" if v > 60
                else "Moderate" if v > 30
                else "Low"
            )
        )

        alerts = (
            res[res["peak"] > thr]
            .sort_values("peak", ascending=False)
            .copy()
        )

        total_stations = res["station_id"].nunique()
        alert_count = alerts["station_id"].nunique()
        highest = res["peak"].max()

        m1, m2, m3 = st.columns(3)
        m1.metric(" Stations checked", total_stations)
        m2.metric(" Stations above threshold", alert_count)
        m3.metric(" Highest forecast PM2.5", f"{highest:.1f} µg/m³")

        if alerts.empty:
            st.success(
                f"No station exceeds {thr} µg/m³ within the next {lead} hours."
            )
        else:
            st.warning(
                f"{alert_count} of {total_stations} stations exceed "
                f"{thr} µg/m³ within the next {lead} hours."
            )

            severity_counts = (
                alerts["severity"]
                .value_counts()
                .reindex(["Low", "Moderate", "High", "Very High"], fill_value=0)
            )

            st.markdown("#### Alert severity breakdown")
            st.bar_chart(severity_counts)

            st.markdown("#### Stations requiring attention")

            display = alerts.rename(
                columns={
                    "station_id": "Station",
                    "peak": "Peak PM2.5 (µg/m³)",
                    "first_exceeds_h": "First exceedance (hours)",
                    "category": "PM2.5 category",
                    "severity": "Project alert level",
                }
            )

            columns = [
                "Station",
                "Peak PM2.5 (µg/m³)",
                "First exceedance (hours)",
                "PM2.5 category",
                "Project alert level",
            ]

            st.dataframe(
                display[columns],
                use_container_width=True,
                hide_index=True
            )

    if hs is not None and {
        "city", "alert_flag", "station_id"
    }.issubset(hs.columns):
        flagged = hs[
            (hs.city == city)
            & (hs.alert_flag.astype(str).str.lower().isin(["true", "1"]))
        ]
        st.markdown("####  Hotspot module summary")
        st.metric(
            "Stations flagged by hotspot module",
            flagged.station_id.nunique()
        )

    st.caption(
        "Look-ahead hours are measured from the forecast start time. "
        "Alert levels are project-defined and should not be interpreted "
        "as official medical or regulatory advice."
    )


# ---------- clean-air rescue planner ----------
with tab_plan:
    st.subheader(" Clean-Air Rescue Planner")
    st.write(
        "Explore which mapped locations should receive attention first "
        "under different, transparent prioritisation strategies."
    )

    st.info(
        "This is a decision-support demonstration. Scores are relative "
        "to the selected dataset and are not official health-risk scores "
        "or real-world emergency dispatch instructions."
    )

    # Give the Rescue Planner its own exposure timestamp.
    city_exposure = (
        ex[ex["city"] == city].copy()
        if ex is not None else pd.DataFrame()
    )

    planner_times = (
        sorted(city_exposure["forecast_time"].dropna().unique())
        if not city_exposure.empty else []
    )

    if planner_times:
        planner_t = st.select_slider(
            "Exposure forecast time",
            options=planner_times,
            value=planner_times[-1],
            format_func=lambda x: pd.Timestamp(x).strftime(
                "%d %b %Y, %H:%M UTC"
            ),
            key="planner_exposure_time",
        )
        planner_e = city_exposure[
            city_exposure["forecast_time"] == planner_t
        ].copy()
    else:
        planner_t = None
        planner_e = pd.DataFrame()

    if planner_e.empty:
        st.warning(
            "No exposure-grid records are available for this city. "
            "Check data/exposure.csv."
        )
    else:
        import numpy as np

        plan = planner_e.copy().reset_index(drop=True)

        required = {"lat", "lon", "population", "pollution_value"}
        missing = required - set(plan.columns)

        if missing:
            st.error(
                "The exposure data is missing required columns: "
                + ", ".join(sorted(missing))
            )
        else:
            # Clean numeric inputs.
            for col in [
                "lat", "lon", "population", "pollution_value",
                "exposure_score", "schools_count", "hospitals_count"
            ]:
                if col in plan.columns:
                    plan[col] = pd.to_numeric(plan[col], errors="coerce").fillna(0)

            plan["population"] = plan["population"].clip(lower=0)
            plan["pollution_value"] = plan["pollution_value"].clip(lower=0)

            if "exposure_score" not in plan.columns:
                plan["exposure_score"] = (
                    plan["population"] * plan["pollution_value"]
                )

            if "schools_count" not in plan.columns:
                plan["schools_count"] = 0

            if "hospitals_count" not in plan.columns:
                plan["hospitals_count"] = 0

            # Scale each component to 0–1 so the components are comparable.
            def normalise(series):
                series = pd.to_numeric(series, errors="coerce").fillna(0).clip(lower=0)
                maximum = series.max()
                if maximum <= 0:
                    return pd.Series(0.0, index=series.index)
                return series / maximum

            plan["pollution_component"] = normalise(plan["pollution_value"])
            plan["exposure_component"] = normalise(plan["exposure_score"])

            facilities = (
                plan["schools_count"] + plan["hospitals_count"]
            )
            plan["facility_component"] = normalise(facilities)

            # Give locations near significant hotspots a proximity component.
            plan["hotspot_component"] = 0.0
            hotspot_count = 0

            if hs is not None and {
                "city", "forecast_time", "is_significant", "lat", "lon"
            }.issubset(hs.columns):
                hotspot_rows = hs[
                    (hs["city"] == city)
                    & (hs["forecast_time"] == planner_t)
                    & (
                        hs["is_significant"]
                        .astype(str).str.lower().isin(["true", "1"])
                    )
                ].copy()

                hotspot_rows["lat"] = pd.to_numeric(
                    hotspot_rows["lat"], errors="coerce"
                )
                hotspot_rows["lon"] = pd.to_numeric(
                    hotspot_rows["lon"], errors="coerce"
                )
                hotspot_rows = hotspot_rows.dropna(subset=["lat", "lon"])
                hotspot_count = len(hotspot_rows)

                if hotspot_count:
                    # Approximate distance in kilometres to the nearest hotspot.
                    cell_lat = np.radians(plan["lat"].to_numpy())[:, None]
                    cell_lon = np.radians(plan["lon"].to_numpy())[:, None]
                    hot_lat = np.radians(hotspot_rows["lat"].to_numpy())[None, :]
                    hot_lon = np.radians(hotspot_rows["lon"].to_numpy())[None, :]

                    dlat = hot_lat - cell_lat
                    dlon = hot_lon - cell_lon

                    a = (
                        np.sin(dlat / 2) ** 2
                        + np.cos(cell_lat) * np.cos(hot_lat)
                        * np.sin(dlon / 2) ** 2
                    )
                    distance_km = 6371 * 2 * np.arcsin(
                        np.sqrt(np.clip(a, 0, 1))
                    )

                    nearest_km = distance_km.min(axis=1)
                    plan["hotspot_component"] = np.exp(-nearest_km / 3.0)

            strategies = {
                "Balanced priority": {
                    "pollution_component": 0.35,
                    "exposure_component": 0.30,
                    "facility_component": 0.20,
                    "hotspot_component": 0.15,
                },
                "Highest pollution first": {
                    "pollution_component": 0.75,
                    "exposure_component": 0.10,
                    "facility_component": 0.05,
                    "hotspot_component": 0.10,
                },
                "Population exposure first": {
                    "pollution_component": 0.15,
                    "exposure_component": 0.65,
                    "facility_component": 0.10,
                    "hotspot_component": 0.10,
                },
                "Protect schools and hospitals": {
                    "pollution_component": 0.20,
                    "exposure_component": 0.20,
                    "facility_component": 0.45,
                    "hotspot_component": 0.15,
                },
            }

            p1, p2 = st.columns(2)

            strategy = p1.selectbox(
                "Prioritisation strategy",
                list(strategies.keys()),
                key="rescue_strategy"
            )

            max_teams = max(1, min(20, len(plan)))
            teams = p2.slider(
                "Available response teams / priority slots",
                min_value=1,
                max_value=max_teams,
                value=min(3, max_teams),
                key="rescue_team_count"
            )

            weights = strategies[strategy]

            plan["priority_score"] = sum(
                plan[column] * weight
                for column, weight in weights.items()
            ) * 100

            plan = plan.sort_values(
                ["priority_score", "pollution_value"],
                ascending=False
            ).reset_index(drop=True)

            plan["priority_rank"] = np.arange(1, len(plan) + 1)

            # Label selected rows as planning candidates, not confirmed emergencies.
            plan["planning_status"] = np.where(
                plan["priority_rank"] <= teams,
                "Selected for priority review",
                "Lower relative priority"
            )

            selected = plan.head(teams)

            k1, k2, k3 = st.columns(3)
            k1.metric(" Mapped locations", len(plan))
            k2.metric(" Priority slots", teams)
            k3.metric(" Significant hotspots nearby", hotspot_count)

            st.markdown("###  Recommended priority locations")
            st.caption(
                "The ranking changes with the selected strategy. "
                "A higher score means higher relative priority within this dataset."
            )

            display = selected[
                [
                    "priority_rank", "lat", "lon", "pollution_value",
                    "population", "schools_count", "hospitals_count",
                    "priority_score", "planning_status"
                ]
            ].rename(
                columns={
                    "priority_rank": "Rank",
                    "lat": "Latitude",
                    "lon": "Longitude",
                    "pollution_value": "PM2.5 (µg/m³)",
                    "population": "Population estimate",
                    "schools_count": "Mapped schools",
                    "hospitals_count": "Mapped hospitals",
                    "priority_score": "Relative score / 100",
                    "planning_status": "Planning status",
                }
            )

            st.dataframe(
                display.round(2),
                use_container_width=True,
                hide_index=True
            )

            st.markdown("###  Compare prioritisation strategies")

            comparison_rows = []
            for name, weights_for_strategy in strategies.items():
                scored = sum(
                    plan[column] * weight
                    for column, weight in weights_for_strategy.items()
                ) * 100

                temp = plan.copy()
                temp["comparison_score"] = scored
                temp = temp.sort_values(
                    ["comparison_score", "pollution_value"],
                    ascending=False
                ).head(teams)

                comparison_rows.append({
                    "Strategy": name,
                    "Priority locations selected": len(temp),
                    "Average PM2.5 in selected locations": round(
                        temp["pollution_value"].mean(), 2
                    ),
                    "Estimated population across selected cells": round(
                        temp["population"].sum()
                    ),
                    "Mapped schools across selected cells": int(
                        temp["schools_count"].sum()
                    ),
                    "Mapped hospitals across selected cells": int(
                        temp["hospitals_count"].sum()
                    ),
                })

            comparison = pd.DataFrame(comparison_rows)
            st.dataframe(
                comparison,
                use_container_width=True,
                hide_index=True
            )

            st.markdown("###  Why were these locations prioritised?")

            explanation = (
                f"The selected strategy is **{strategy}**. "
                f"It assigns these weights: pollution "
                f"{weights['pollution_component']:.0%}, population exposure "
                f"{weights['exposure_component']:.0%}, mapped schools/hospitals "
                f"{weights['facility_component']:.0%}, and hotspot proximity "
                f"{weights['hotspot_component']:.0%}. "
                "Each component is scaled relative to the current dataset. "
                "These are design choices for comparison, not scientifically "
                "validated emergency-response weights."
            )
            st.write(explanation)

            # Explain the actual score for an individual location.
            st.markdown("####  Explain an individual location")

            location_labels = {
                idx: (
                    f"Rank {int(row['priority_rank'])} — "
                    f"({row['lat']:.5f}, {row['lon']:.5f})"
                )
                for idx, row in plan.iterrows()
            }

            chosen_idx = st.selectbox(
                "Choose a location to explain",
                options=list(location_labels.keys()),
                format_func=lambda idx: location_labels[idx],
                key="explain_location_selector",
            )

            chosen = plan.loc[chosen_idx]

            factor_details = [
                (
                    "Pollution",
                    "pollution_component",
                    "pollution_value",
                ),
                (
                    "Population exposure",
                    "exposure_component",
                    "exposure_score",
                ),
                (
                    "Schools and hospitals",
                    "facility_component",
                    None,
                ),
                (
                    "Hotspot proximity",
                    "hotspot_component",
                    None,
                ),
            ]

            contribution_rows = []

            for label, component, source in factor_details:
                normalised_value = float(chosen[component])
                weight = float(weights[component])

                contribution_rows.append({
                    "Factor": label,
                    "Normalised value (0–1)": normalised_value,
                    "Strategy weight (%)": weight * 100,
                    "Points contributed": normalised_value * weight * 100,
                })

            contributions = pd.DataFrame(contribution_rows)

            metric1, metric2, metric3 = st.columns(3)
            metric1.metric(
                "Current rank",
                f"{int(chosen['priority_rank'])} / {len(plan)}",
            )
            metric2.metric(
                "Priority score",
                f"{float(chosen['priority_score']):.2f} / 100",
            )
            metric3.metric(
                "Planning status",
                str(chosen["planning_status"]),
            )

            st.caption(
                "Each factor's contribution equals its normalised value "
                "multiplied by its weight. The contributions add up to "
                "the location's priority score."
            )

            st.dataframe(
                contributions.round(2),
                use_container_width=True,
                hide_index=True,
            )

            st.bar_chart(
                contributions.set_index("Factor")[["Points contributed"]]
            )

            strongest = contributions.loc[
                contributions["Points contributed"].idxmax()
            ]

            st.info(
                f"**Biggest contributor:** {strongest['Factor']} adds "
                f"{strongest['Points contributed']:.2f} points under "
                f"the **{strategy}** strategy. This describes the "
                "calculation, not proof of actual health risk."
            )

            st.markdown("#####  How does this location compare across strategies?")

            strategy_rows = []

            for strategy_name, strategy_weights in strategies.items():
                scores = sum(
                    plan[column] * weight
                    for column, weight in strategy_weights.items()
                ) * 100

                ranked_indices = plan.assign(
                    _comparison_score=scores
                ).sort_values(
                    ["_comparison_score", "pollution_value"],
                    ascending=False,
                ).index.tolist()

                strategy_rows.append({
                    "Strategy": strategy_name,
                    "Location score": float(scores.loc[chosen_idx]),
                    "Location rank": ranked_indices.index(chosen_idx) + 1,
                })

            st.dataframe(
                pd.DataFrame(strategy_rows).round(2),
                use_container_width=True,
                hide_index=True,
            )

            st.caption(
                "Scores are relative to the current dataset. The weights "
                "are prototype design choices, not scientifically validated "
                "emergency-response rules."
            )

            st.download_button(
                "⬇ Download strategy comparison (CSV)",
                data=comparison.to_csv(index=False).encode("utf-8"),
                file_name="clean_air_strategy_comparison.csv",
                mime="text/csv"
            )

            st.caption(
                "Important: population and facility counts are estimates from "
                "the mapped cells. Adjacent cells may represent the same "
                "population or facilities, so totals should not be interpreted "
                "as unique people or unique facilities without deduplication. "
                "This prototype does not model travel time, road access, "
                "response capacity, or the effect of interventions."
            )

# ---------- about ----------
with tab_about:
    st.markdown("""
**Project:** AI-Driven Spatiotemporal Intelligence Framework for
Atmospheric Risk Characterization and Exposure Analytics.

**Data:** OpenAQ air-quality station measurements, WorldPop 2020
population estimates, and OpenStreetMap school and hospital features.

**Cities:** Bangalore, Delhi and Mumbai.

**Methods:** ARIMA time-series forecasting, DBSCAN and Getis-Ord Gi*
hotspot analysis, inverse-distance interpolation, and population-weighted
pollution exposure analysis.

**Limitations:**
- The newest raw observation in this dataset is from 25 October 2026.
  Forecasts extend beyond that date but are historical, not live.
- Forecast coverage depends on available monitoring stations.
- Bangalore and Mumbai have uneven station coverage, so interpolated
  surfaces should be interpreted cautiously.
- OpenStreetMap counts are mapped feature counts, not official
  facility numbers.
- Population exposure estimates may include overlapping mapped cells.
- Forecasts and prioritisation scores are decision-support estimates,
  not official medical or regulatory advice.
""")
