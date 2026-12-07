from datetime import date, timedelta
from ml.api.db import demand_frame, source_features
from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "models" / "lightgbm_demand.joblib"
META = ROOT / "models" / "metadata.json"
FUEL_META = {"GASOLINA": {"unit":"L", "base":2450}, "DIESEL":{"unit":"L","base":2100}, "GLP":{"unit":"garrafas","base":190}, "GNV":{"unit":"m³","base":1650}}
DEPARTMENTS = ["La Paz", "Cochabamba", "Santa Cruz", "Oruro", "Potosí", "Chuquisaca", "Tarija", "Beni", "Pando", "NACIONAL"]
FUELS = ["GASOLINA", "DIESEL", "GLP", "GNV"]
TRAINER_VERSION = "fuelai-ml-2026.12.07.1"


def _load_series(fuel: str, department: str):
    """Carga una serie real sin transformar huecos largos en demanda ficticia."""
    try:
        df = demand_frame()
        if df.empty:
            return None

        df = df.copy()
        df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
        df["combustible"] = df["combustible"].astype(str).str.upper().str.strip()
        df = df[
            (df["combustible"] == fuel)
            & (df["departamento"].astype(str).str.strip() == department)
        ]
        df = df.dropna(subset=["fecha", "demanda"])
        if df.empty:
            return None

        series = df.groupby("fecha")["demanda"].sum().sort_index().astype(float)
        gaps = series.index.to_series().diff().dt.days.dropna()
        if not gaps.empty and float(gaps.median()) >= 20:
            # Se conserva para identificar frecuencia mensual; build_forecast la rechazará para 7 días.
            return series if len(series) >= 2 else None

        if len(series) < 14:
            return None

        # Una serie diaria con huecos largos no es adecuada para un pronóstico diario.
        if not gaps.empty and int(gaps.max()) > 3:
            return None

        daily_index = pd.date_range(series.index.min(), series.index.max(), freq="D")
        daily = series.reindex(daily_index).interpolate(limit=2, limit_area="inside")
        if daily.isna().any():
            return None
        return daily.astype(float)

    except Exception:
        return None


def build_forecast(fuel: str, department: str, horizon_days: int = 7):
    fuel = str(fuel).upper().strip()
    if fuel not in FUEL_META: raise ValueError(f"Combustible no soportado: {fuel}")
    if department not in DEPARTMENTS: raise ValueError(f"Departamento no soportado: {department}")
    series = _load_series(fuel, department)
    if series is not None and len(series.index)>1:
        gaps=series.index.to_series().diff().dt.days.dropna()
        if not gaps.empty and float(gaps.median()) >= 20:
            raise ValueError("La fuente disponible es mensual (INE). Puede entrenarse y evaluarse en Model Lab, pero no sustenta un pronóstico diario de 7 días. Para ese horizonte se necesita una serie diaria.")
    model_ready = MODEL.exists() and META.exists() and series is not None
    if model_ready:
        try:
            model = joblib.load(MODEL)
            meta = json.loads(META.read_text(encoding="utf-8"))
            if meta.get("source") != "postgresql":
                raise RuntimeError("El modelo anterior no usa PostgreSQL; vuelve a entrenar.")
            if meta.get("trainer_version") != TRAINER_VERSION:
                raise RuntimeError("El modelo fue generado por una versión anterior del pipeline; vuelve a entrenar.")
            dcode = meta["departments"].index(department)
            fcode = meta["fuels"].index(fuel)
            history = list(series.to_numpy(dtype=float))
            exog_values = {}
            try:
                exog = source_features()
                if not exog.empty:
                    exog = exog[(exog.departamento.astype(str)==department) &
                                (exog.combustible.astype(str).str.upper()==fuel)].sort_values("fecha")
                    if not exog.empty:
                        exog_values = {k: float(exog.iloc[-1][k]) for k in exog.columns
                                       if k.startswith("feature_") and pd.notna(exog.iloc[-1][k])}
            except Exception:
                exog_values = {}
            output=[]
            for step in range(horizon_days):
                target_date = date.today() + timedelta(days=step+1)
                feature_values = {
                    "dia_semana": target_date.weekday(), "mes": target_date.month,
                    "departamento_code": dcode, "combustible_code": fcode,
                    "lag_1": history[-1], "lag_7": history[-7], "media_7": float(np.mean(history[-7:]))
                }
                for name in meta["features"]:
                    feature_values.setdefault(name, exog_values.get(name, 0.0))
                features = pd.DataFrame([feature_values])[meta["features"]]
                prediction = max(0.0, float(model.predict(features)[0]))
                output.append({"date":target_date.isoformat(),"demand":round(prediction,2)})
                history.append(prediction)
            method="LightGBM entrenado · predicción recursiva"
            data_type="IMPORTADA"
            note="Modelo entrenado con demanda importada desde PostgreSQL y evaluado mediante corte temporal. Revisa metrics.json para comparar con baseline."
        except Exception as error:
            output=[]; model_ready=False
    if not model_ready:
        meta=FUEL_META[fuel]
        if series is not None:
            base=float(series.tail(7).mean())
            data_type="IMPORTADA_BASELINE"
            method="Baseline de media móvil (LightGBM no disponible o no entrenado)"
            note="Se utilizan registros importados; entrena LightGBM desde ml/training/train_lightgbm.py para activar el modelo."
        else:
            factor={"La Paz":1.15,"Cochabamba":1.0,"Santa Cruz":1.25,"Oruro":.58,"Potosí":.62,"Chuquisaca":.55,"Tarija":.57,"Beni":.45,"Pando":.28}[department]
            base=meta["base"]*factor
            data_type="SINTÉTICO"
            method="Baseline demostrativa (sin histórico importado ni modelo entrenado)"
            note="No hay suficiente demanda importada para este departamento y combustible. Esta estimación es sintética y no debe presentarse como predicción real."
        output=[{"date":(date.today()+timedelta(days=i+1)).isoformat(),"demand":round(base*(1+.025*((i%3)-1)),2)} for i in range(horizon_days)]
    return {"fuel":fuel,"department":department,"horizon_days":horizon_days,"daily_forecast":output,
            "total_forecast":round(sum(x["demand"] for x in output),2),"unit":FUEL_META[fuel]["unit"],
            "method":method,"data_type":data_type,"note":note}
