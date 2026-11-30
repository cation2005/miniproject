import os
import re
import pickle
import warnings

import numpy as np
import pandas as pd

from sklearn.metrics import mean_absolute_error, mean_squared_error
from statsmodels.tsa.arima.model import ARIMA

warnings.filterwarnings("ignore")

RAW_FILE = "data/raw_openaq.csv"

MODEL_DIR = "models/arima_stable"
REPORT_FILE = "report/arima_stable_comparison.csv"
BACKTEST_FILE = "data/arima_stable_backtest.csv"
FUTURE_FILE = "data/arima_stable_future.csv"

CANDIDATE_ORDERS = [
    (1, 0, 1),
    (2, 0, 1),
    (1, 1, 1)
]

HORIZON = 72
VALIDATION_HORIZON = 72

MIN_OBSERVATIONS = 300
MIN_TRAIN_OBSERVATIONS = 200
MIN_VALIDATION_POINTS = 36

os.makedirs(MODEL_DIR, exist_ok=True)
os.makedirs("report", exist_ok=True)
os.makedirs("data", exist_ok=True)


def prepare_series(group):
    group = group.copy()

    group["timestamp"] = pd.to_datetime(
        group["timestamp"], utc=True
    )

    group["value"] = pd.to_numeric(
        group["value"], errors="coerce"
    )

    group = group.dropna(subset=["timestamp", "value"])
    group = group.sort_values("timestamp")

    series = (
        group.set_index("timestamp")["value"]
        .groupby(level=0).mean()
        .resample("1h").mean()
    )

    series = series.interpolate(
        method="time",
        limit=2,
        limit_area="inside"
    )

    return series


def fit_model(series, order):
    model = ARIMA(
        series,
        order=order,
        enforce_stationarity=True,
        enforce_invertibility=True
    )

    fitted = model.fit()

    converged = fitted.mle_retvals.get("converged", True)

    if not converged:
        raise ValueError("Model did not converge")

    return fitted


def valid_forecast(values):
    values = np.asarray(values, dtype=float)

    return (
        len(values) == HORIZON
        and np.isfinite(values).all()
        and (values >= 0).all()
    )


def select_order(train):
    if len(train) <= VALIDATION_HORIZON + MIN_TRAIN_OBSERVATIONS:
        raise ValueError("Insufficient data for validation")

    core_train = train.iloc[:-VALIDATION_HORIZON]
    validation = train.iloc[-VALIDATION_HORIZON:]

    best_order = None
    best_mae = float("inf")

    for order in CANDIDATE_ORDERS:
        try:
            fitted = fit_model(core_train, order)

            prediction = fitted.forecast(
                steps=VALIDATION_HORIZON
            )

            values = prediction.to_numpy(dtype=float)

            if not np.isfinite(values).all() or (values < 0).any():
                continue

            actual = validation.to_numpy(dtype=float)

            mask = np.isfinite(actual) & np.isfinite(values)

            if mask.sum() < MIN_VALIDATION_POINTS:
                continue

            score = mean_absolute_error(
                actual[mask],
                values[mask]
            )

            if score < best_mae:
                best_mae = score
                best_order = order

        except Exception:
            continue

    if best_order is None:
        raise ValueError("No stable ARIMA configuration found")

    return best_order, best_mae


def calculate_metrics(actual, predicted, horizon):
    actual_values = actual.iloc[:horizon].to_numpy(dtype=float)
    predicted_values = predicted.iloc[:horizon].to_numpy(dtype=float)

    mask = (
        np.isfinite(actual_values)
        & np.isfinite(predicted_values)
    )

    actual_values = actual_values[mask]
    predicted_values = predicted_values[mask]

    minimum = {6: 3, 24: 12, 72: 36}[horizon]

    if len(actual_values) < minimum:
        return None, None, len(actual_values)

    mae = mean_absolute_error(
        actual_values, predicted_values
    )

    rmse = np.sqrt(
        mean_squared_error(actual_values, predicted_values)
    )

    return mae, rmse, len(actual_values)


def main():
    print("Loading air-quality dataset...")

    df = pd.read_csv(RAW_FILE)

    df = df[
        df["parameter"].astype(str).str.lower() == "pm25"
    ].copy()

    df["value"] = pd.to_numeric(df["value"], errors="coerce")

    df = df.dropna(
        subset=["value", "station_id", "city"]
    )

    reports = []
    backtests = []
    futures = []

    successful = 0
    skipped = 0

    stations = df.groupby(["city", "station_id"])

    print("PM2.5 stations found:", len(stations))

    for (city, station_id), group in stations:

        print("\n" + "-" * 55)
        print(f"Processing {city} | Station {station_id}")

        try:
            series = prepare_series(group)

            observed = int(series.notna().sum())

            if observed < MIN_OBSERVATIONS:
                raise ValueError(
                    f"Only {observed} usable observations"
                )

            split = int(len(series) * 0.80)

            train = series.iloc[:split]
            test = series.iloc[split:split + HORIZON]

            if train.notna().sum() < MIN_TRAIN_OBSERVATIONS:
                raise ValueError("Insufficient training observations")

            if len(test) < HORIZON:
                raise ValueError("Insufficient test timeline")

            # Select configuration using validation data
            order, validation_mae = select_order(train)

            print(
                f"Selected ARIMA{order} | "
                f"Validation MAE: {validation_mae:.2f}"
            )

            # Final historical backtest
            backtest_fit = fit_model(train, order)

            prediction = backtest_fit.forecast(
                steps=HORIZON
            )

            prediction.index = test.index

            prediction_values = prediction.to_numpy(dtype=float)

            if not valid_forecast(prediction_values):
                raise ValueError(
                    "Historical forecast was invalid or negative"
                )

            # Calculate test metrics
            for horizon in [6, 24, 72]:

                mae, rmse, count = calculate_metrics(
                    test, prediction, horizon
                )

                if mae is not None:
                    reports.append({
                        "model": "arima",
                        "city": city,
                        "station_id": station_id,
                        "order": str(order),
                        "horizon_h": horizon,
                        "mae": mae,
                        "rmse": rmse,
                        "valid_test_points": count
                    })

            for timestamp, predicted in prediction.items():

                actual = test.loc[timestamp]

                backtests.append({
                    "forecast_time": timestamp,
                    "city": city,
                    "station_id": station_id,
                    "lat": group["lat"].iloc[0],
                    "lon": group["lon"].iloc[0],
                    "pollutant": "pm25",
                    "predicted_value": float(predicted),
                    "actual_value": (
                        float(actual)
                        if pd.notna(actual) else np.nan
                    ),
                    "model": "arima",
                    "order": str(order)
                })

            # Refit on all available observations
            future_fit = fit_model(series, order)

            future = future_fit.forecast(
                steps=HORIZON
            )

            future_values = future.to_numpy(dtype=float)

            if not valid_forecast(future_values):
                raise ValueError(
                    "Future forecast was invalid or negative"
                )

            safe_city = re.sub(
                r"[^a-zA-Z0-9_-]", "_", str(city)
            )

            safe_station = re.sub(
                r"[^a-zA-Z0-9_-]", "_", str(station_id)
            )

            model_path = os.path.join(
                MODEL_DIR,
                f"{safe_city}_{safe_station}_arima.pkl"
            )

            with open(model_path, "wb") as file:
                pickle.dump(future_fit, file)

            for step, (timestamp, value) in enumerate(
                future.items(), start=1
            ):
                futures.append({
                    "forecast_time": timestamp,
                    "city": city,
                    "station_id": station_id,
                    "lat": group["lat"].iloc[0],
                    "lon": group["lon"].iloc[0],
                    "pollutant": "pm25",
                    "value": float(value),
                    "horizon_hours": step,
                    "model": "arima",
                    "order": str(order)
                })

            successful += 1

            print(
                f"SUCCESS | Observations: {observed} | "
                f"6h/24h/72h forecasts generated"
            )

        except Exception as error:
            skipped += 1

            print(
                f"SKIPPED | {type(error).__name__}: {error}"
            )

    # Save station-level metrics
    if reports:
        report = pd.DataFrame(reports)
        report.to_csv(REPORT_FILE, index=False)

        print("\nSTATION-LEVEL PERFORMANCE")
        print(
            report.groupby("horizon_h")[
                ["mae", "rmse"]
            ].agg(["mean", "median"]).round(2)
        )

        # Weighted summary, based on valid test points
        print("\nWEIGHTED PERFORMANCE")

        for horizon, group in report.groupby("horizon_h"):
            weights = group["valid_test_points"]

            weighted_mae = np.average(
                group["mae"], weights=weights
            )

            weighted_rmse = np.sqrt(
                np.average(
                    group["rmse"] ** 2,
                    weights=weights
                )
            )

            print(
                f"{horizon}h | "
                f"MAE: {weighted_mae:.2f} | "
                f"RMSE: {weighted_rmse:.2f}"
            )

    if backtests:
        pd.DataFrame(backtests).to_csv(
            BACKTEST_FILE, index=False
        )

    if futures:
        pd.DataFrame(futures).to_csv(
            FUTURE_FILE, index=False
        )

    print("\n" + "=" * 55)
    print("ARIMA TRAINING COMPLETED")
    print("Successful stations:", successful)
    print("Skipped stations:", skipped)
    print("Models:", MODEL_DIR)
    print("Metrics:", REPORT_FILE)
    print("Backtests:", BACKTEST_FILE)
    print("Future forecasts:", FUTURE_FILE)


if __name__ == "__main__":
    main()
