"""Entrena y evalúa LightGBM desde PostgreSQL.

DEMANDA es la variable objetivo. Despachos, programación e inventarios
solo se incorporan como variables auxiliares cuando coinciden en tiempo,
departamento y combustible. Nunca se convierten en demanda.
"""
from __future__ import annotations

from pathlib import Path
import json
import unicodedata

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from ml.api.db import connect, demand_frame, demand_quality_summary, source_features

ML_ROOT = Path(__file__).resolve().parents[1]
OUT = ML_ROOT / "models"
TRAINER_VERSION = "fuelai-ml-2026.12.07.1"

DEPARTMENTS = [
    "La Paz", "Cochabamba", "Santa Cruz", "Oruro", "Potosí",
    "Chuquisaca", "Tarija", "Beni", "Pando", "NACIONAL",
]
FUELS = ["GASOLINA", "DIESEL", "GLP", "GNV"]
EXOGENOUS = [
    "feature_despacho", "feature_programacion", "feature_inventario",
    "feature_historico_inventario", "feature_despacho_rows",
    "feature_programacion_rows", "feature_inventario_rows",
    "feature_historico_inventario_rows",
]
BASE_FEATURES = [
    "dia_semana", "mes", "departamento_code", "combustible_code",
    "lag_1", "lag_7", "media_7",
]
FEATURES = BASE_FEATURES + EXOGENOUS


def normalize_department(value) -> str:
    text = str(value or "").strip()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    aliases = {
        "LA PAZ": "La Paz", "COCHABAMBA": "Cochabamba",
        "SANTA CRUZ": "Santa Cruz", "ORURO": "Oruro",
        "POTOSI": "Potosí", "CHUQUISACA": "Chuquisaca",
        "TARIJA": "Tarija", "BENI": "Beni", "PANDO": "Pando",
        "NACIONAL": "NACIONAL", "BOLIVIA": "NACIONAL", "": "NACIONAL",
    }
    return aliases.get(text.upper(), text)


def get_latest_import_id() -> int:
    try:
        with connect() as conn:
            row = conn.execute(
                """SELECT COALESCE(MAX(importacion_id), 0) AS n
                   FROM fuentes_csv_registros WHERE tipo_dato = 'DEMANDA'"""
            ).fetchone()
        return int(row["n"]) if row else 0
    except Exception as exc:
        print(f"Advertencia al consultar el lote de importación: {exc}")
        return 0


def prepare_demand() -> pd.DataFrame:
    df = demand_frame()
    if df.empty:
        raise SystemExit(
            "No hay registros clasificados como DEMANDA en PostgreSQL. "
            "Importa una serie objetivo de consumo o volumen comercializado."
        )

    required = {"fecha", "departamento", "combustible", "demanda"}
    missing = required - set(df.columns)
    if missing:
        raise SystemExit(f"La consulta DEMANDA no contiene: {', '.join(sorted(missing))}")

    df = df.copy()
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    df["departamento"] = df["departamento"].apply(normalize_department)
    df["combustible"] = df["combustible"].astype(str).str.upper().str.strip()
    df["demanda"] = pd.to_numeric(df["demanda"], errors="coerce")
    df = df.dropna(subset=["fecha", "demanda"])
    df = df[
        df["departamento"].isin(DEPARTMENTS)
        & df["combustible"].isin(FUELS)
        & (df["demanda"] >= 0)
    ]
    if df.empty:
        raise SystemExit("No quedaron registros DEMANDA válidos tras normalizar datos.")

    return (
        df.groupby(["fecha", "departamento", "combustible"], as_index=False)["demanda"]
        .sum()
        .sort_values(["departamento", "combustible", "fecha"])
        .reset_index(drop=True)
    )


def prepare_exogenous() -> pd.DataFrame:
    exog = source_features()
    if exog.empty:
        return pd.DataFrame(columns=["fecha", "departamento", "combustible"] + EXOGENOUS)

    exog = exog.copy()
    required = {"fecha", "departamento", "combustible"}
    if not required.issubset(exog.columns):
        return pd.DataFrame(columns=["fecha", "departamento", "combustible"] + EXOGENOUS)

    exog["fecha"] = pd.to_datetime(exog["fecha"], errors="coerce")
    exog["departamento"] = exog["departamento"].apply(normalize_department)
    exog["combustible"] = exog["combustible"].astype(str).str.upper().str.strip()
    exog = exog.dropna(subset=["fecha"])
    for col in EXOGENOUS:
        if col not in exog:
            exog[col] = 0.0
        exog[col] = pd.to_numeric(exog[col], errors="coerce").fillna(0.0)

    if exog.empty:
        return exog
    return (
        exog.groupby(["fecha", "departamento", "combustible"], as_index=False)[EXOGENOUS]
        .sum()
        .sort_values("fecha")
        .reset_index(drop=True)
    )


def attach_exogenous(group: pd.DataFrame, exog: pd.DataFrame, monthly: bool) -> pd.DataFrame:
    """Asigna auxiliares del periodo anterior al periodo objetivo (sin mirar al futuro)."""
    group = group.copy()
    for col in EXOGENOUS:
        group[col] = 0.0
    if exog.empty:
        return group

    key_department = group["departamento"].iloc[0]
    key_fuel = group["combustible"].iloc[0]
    source = exog[
        (exog["departamento"] == key_department)
        & (exog["combustible"] == key_fuel)
    ].copy()
    if source.empty:
        return group

    if monthly:
        source["periodo_objetivo"] = source["fecha"].dt.to_period("M") + 1
        source = source.groupby("periodo_objetivo", as_index=False)[EXOGENOUS].sum()
        group["periodo_objetivo"] = group["fecha"].dt.to_period("M")
        group = group.merge(source, on="periodo_objetivo", how="left", suffixes=("", "_src"))
        for col in EXOGENOUS:
            src_col = f"{col}_src"
            if src_col in group:
                group[col] = pd.to_numeric(group[src_col], errors="coerce").fillna(0.0)
                group = group.drop(columns=[src_col])
        group = group.drop(columns=["periodo_objetivo"])
    else:
        source["fecha"] = source["fecha"] + pd.Timedelta(days=1)
        source = source.groupby("fecha", as_index=False)[EXOGENOUS].sum()
        group = group.merge(source, on="fecha", how="left", suffixes=("", "_src"))
        for col in EXOGENOUS:
            src_col = f"{col}_src"
            if src_col in group:
                group[col] = pd.to_numeric(group[src_col], errors="coerce").fillna(0.0)
                group = group.drop(columns=[src_col])

    for col in EXOGENOUS:
        group[col] = pd.to_numeric(group[col], errors="coerce").fillna(0.0)
    return group


def build_training_frame(df: pd.DataFrame, exog: pd.DataFrame):
    pieces = []
    frequencies = set()
    series_info = []

    for (department, fuel), original in df.groupby(["departamento", "combustible"]):
        raw_group = original.sort_values("fecha").copy().reset_index(drop=True)
        raw_rows = len(raw_group)
        gaps = raw_group["fecha"].diff().dt.days.dropna()
        monthly = not gaps.empty and float(gaps.median()) >= 20
        frequency = "MENSUAL" if monthly else "DIARIA"
        frequencies.add(frequency)

        # Regularizar el calendario antes de calcular rezagos: lag-7 debe ser
        # siete días y lag-12 debe ser doce meses, no siete/doce filas irregulares.
        if monthly:
            raw_group["periodo"] = raw_group["fecha"].dt.to_period("M")
            group = (
                raw_group.groupby("periodo", as_index=True)["demanda"]
                .sum()
                .to_frame()
            )
            full_periods = pd.period_range(group.index.min(), group.index.max(), freq="M")
            group = group.reindex(full_periods)
            group.index.name = "periodo"
            group = group.reset_index()
            group["fecha"] = group["periodo"].dt.to_timestamp()
            group = group.drop(columns=["periodo"])
        else:
            raw_group = raw_group.groupby("fecha", as_index=False)["demanda"].sum()
            full_dates = pd.date_range(raw_group["fecha"].min(), raw_group["fecha"].max(), freq="D")
            group = raw_group.set_index("fecha").reindex(full_dates)
            group.index.name = "fecha"
            group = group.reset_index()

        group["departamento"] = department
        group["combustible"] = fuel
        group = attach_exogenous(group, exog, monthly)

        group["dia_semana"] = 0 if monthly else group["fecha"].dt.day_of_week
        group["mes"] = group["fecha"].dt.month
        group["departamento_code"] = DEPARTMENTS.index(department)
        group["combustible_code"] = FUELS.index(fuel)
        group["lag_1"] = group["demanda"].shift(1)

        seasonal_lag = 12 if monthly else 7
        rolling_window = 12 if monthly else 7
        group["lag_7"] = group["demanda"].shift(seasonal_lag)
        group["media_7"] = (
            group["demanda"].shift(1)
            .rolling(window=rolling_window, min_periods=rolling_window)
            .mean()
        )
        group["frecuencia_serie"] = frequency
        series_info.append({
            "departamento": department,
            "combustible": fuel,
            "frequency": frequency,
            "rows_raw": int(raw_rows),
            "rows_calendar": int(len(group)),
            "first_date": group["fecha"].min().date().isoformat(),
            "last_date": group["fecha"].max().date().isoformat(),
        })
        pieces.append(group)

    if not pieces:
        raise SystemExit("No se pudieron construir series de entrenamiento.")

    frame = pd.concat(pieces, ignore_index=True)
    frame = frame.dropna(subset=FEATURES + ["demanda"])
    return frame, frequencies, series_info


def calculate_metrics(y_true, y_pred):
    return {
        "MAE": float(mean_absolute_error(y_true, y_pred)),
        "RMSE": float(mean_squared_error(y_true, y_pred) ** 0.5),
        "R2": float(r2_score(y_true, y_pred)) if len(y_true) >= 2 else None,
    }


def main():
    print("Cargando demanda desde PostgreSQL...")
    latest_import_id = get_latest_import_id()
    quality_summary = demand_quality_summary()
    df = prepare_demand()
    print(f"Registros DEMANDA válidos: {len(df)}")
    if quality_summary["ambiguous_national_month_groups_excluded"]:
        print(
            "Claves mensuales nacionales ambiguas excluidas:",
            quality_summary["ambiguous_national_month_groups_excluded"],
            "grupos /",
            quality_summary["ambiguous_national_rows_excluded"],
            "filas originales",
        )
    print(
        "Series encontradas:", df["departamento"].nunique(),
        "departamentos /", df["combustible"].nunique(), "combustibles",
    )

    exog = prepare_exogenous()
    if not exog.empty:
        print(f"Registros auxiliares agregados: {len(exog)}")
    else:
        print("No hay fuentes auxiliares utilizables.")

    frame, frequencies, series_info = build_training_frame(df, exog)
    if len(frame) < 40 or frame["fecha"].nunique() < 15:
        raise SystemExit(
            "Datos insuficientes para evaluación temporal: "
            f"{len(frame)} filas con variables y {frame['fecha'].nunique()} fechas. "
            "Se recomiendan al menos 40 filas y 15 fechas distintas."
        )

    frequency = next(iter(frequencies)) if len(frequencies) == 1 else "MIXTA"
    split_date = frame["fecha"].quantile(0.8)
    train = frame[frame["fecha"] <= split_date].copy()
    test = frame[frame["fecha"] > split_date].copy()
    if len(train) < 20 or len(test) < 5:
        raise SystemExit("El corte temporal dejó pocos registros de entrenamiento o prueba.")

    if frequency == "MENSUAL":
        baseline_label = "lag-12 (mismo mes del año anterior)"
    elif frequency == "DIARIA":
        baseline_label = "lag-7 (siete días anteriores)"
    else:
        baseline_label = "rezago estacional por serie (12 meses o 7 días)"

    print(f"Entrenamiento: {len(train)} | Prueba: {len(test)}")
    print(f"Frecuencia detectada: {frequency}")
    print(f"Baseline utilizado: {baseline_label}")

    model = LGBMRegressor(
        n_estimators=300,
        learning_rate=0.035,
        num_leaves=15,
        min_child_samples=5,
        subsample=0.9,
        colsample_bytree=0.9,
        reg_lambda=1.0,
        random_state=42,
        verbosity=-1,
    )
    model.fit(train[FEATURES], train["demanda"])

    predictions = np.maximum(0.0, model.predict(test[FEATURES]))
    baseline_predictions = np.maximum(0.0, test["lag_7"].to_numpy(dtype=float))
    overall = {
        "lightgbm": calculate_metrics(test["demanda"].to_numpy(), predictions),
        "baseline": calculate_metrics(test["demanda"].to_numpy(), baseline_predictions),
    }

    per_series = []
    test_eval = test.copy()
    test_eval["prediction"] = predictions
    test_eval["baseline_prediction"] = baseline_predictions
    for (department, fuel), subset in test_eval.groupby(["departamento", "combustible"]):
        if len(subset) < 2:
            continue
        per_series.append({
            "departamento": department,
            "combustible": fuel,
            "rows_test": int(len(subset)),
            "lightgbm": calculate_metrics(subset["demanda"], subset["prediction"]),
            "baseline": calculate_metrics(subset["demanda"], subset["baseline_prediction"]),
        })

    auxiliary_used = [col for col in EXOGENOUS if float(frame[col].abs().sum()) > 0]
    auxiliary_matched_rows = int(
        frame[EXOGENOUS].abs().sum(axis=1).gt(0).sum()
    ) if EXOGENOUS else 0
    evaluation_notes = []
    if overall["lightgbm"]["R2"] is not None and overall["lightgbm"]["R2"] < 0:
        evaluation_notes.append("R² negativo: el modelo no supera la referencia de predecir la media del conjunto de prueba.")
    if overall["lightgbm"]["MAE"] > overall["baseline"]["MAE"]:
        evaluation_notes.append("El MAE de LightGBM es peor que el baseline estacional.")
    if overall["lightgbm"]["RMSE"] > overall["baseline"]["RMSE"]:
        evaluation_notes.append("El RMSE de LightGBM es peor que el baseline estacional.")
    if len(exog) > 0 and auxiliary_matched_rows == 0:
        evaluation_notes.append(
            "Hay registros auxiliares importados, pero ninguno coincide en fecha, departamento y combustible con DEMANDA; no se utilizaron como variables predictoras."
        )

    metrics = {
        "model": "LightGBMRegressor",
        "data_type": "DEMANDA_IMPORTADA_POSTGRESQL",
        "source": "PostgreSQL - fuentes_csv_registros",
        "rows_total": int(len(frame)),
        **quality_summary,
        "rows_train": int(len(train)),
        "rows_test": int(len(test)),
        "split_date": split_date.date().isoformat(),
        "series": sorted(frame["departamento"].unique().tolist()),
        "series_detail": series_info,
        "frequency": frequency,
        "baseline_label": baseline_label,
        "baseline_column": "lag_7",
        "baseline_effective_lag": 12 if frequency == "MENSUAL" else 7 if frequency == "DIARIA" else None,
        "baseline_lag7": overall["baseline"],
        "baseline": overall["baseline"],
        "lightgbm": overall["lightgbm"],
        "per_series": per_series,
        "fuentes_auxiliares": auxiliary_used,
        "auxiliary_rows": int(len(exog)),
        "auxiliary_matched_rows": auxiliary_matched_rows,
        "auxiliary_alignment_status": (
            "ALINEADAS" if auxiliary_matched_rows > 0
            else "SIN_COINCIDENCIA_TEMPORAL_O_GEOGRAFICA" if len(exog) > 0
            else "SIN_FUENTES_AUXILIARES"
        ),
        "metric_definitions": {
            "MAE": "Promedio del error absoluto; menor es mejor y se expresa en la unidad de demanda.",
            "RMSE": "Raíz del error cuadrático medio; penaliza más los errores grandes; menor es mejor.",
            "R2": "Coeficiente de determinación; 1 es perfecto, 0 equivale a predecir la media y negativo es peor que esa referencia."
        },
        "metric_unit_note": "MAE y RMSE se expresan en las unidades originales de DEMANDA. No comparar métricas agregadas entre combustibles si sus unidades difieren.",
        "features": FEATURES,
        "evaluation_notes": evaluation_notes,
        "warning": (
            "Las métricas corresponden únicamente a las series importadas y al corte temporal indicado. "
            "Las fuentes auxiliares solo se usan cuando coinciden en periodo, departamento y combustible. "
            "Despachos, programación e inventarios no sustituyen la demanda objetivo. "
            + (" ".join(evaluation_notes) if evaluation_notes else "")
        ),
    }

    OUT.mkdir(parents=True, exist_ok=True)
    model_path = OUT / "lightgbm_demand.joblib"
    metadata_path = OUT / "metadata.json"
    metrics_path = OUT / "metrics.json"
    joblib.dump(model, model_path)

    metadata = {
        "features": FEATURES,
        "departments": DEPARTMENTS,
        "fuels": FUELS,
        "frequency": frequency,
        "trained_at": pd.Timestamp.now().isoformat(),
        "source": "postgresql",
        "trainer_version": TRAINER_VERSION,
        "latest_import_id": latest_import_id,
        "baseline_label": baseline_label,
        "series_detail": series_info,
    }
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\nMODELO ENTRENADO CORRECTAMENTE")
    print(f"Modelo: {model_path}")
    print(f"Metadatos: {metadata_path}")
    print(f"Métricas: {metrics_path}")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
