
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional
from pathlib import Path
import pandas as pd
import json
import subprocess
import sys
import unicodedata

from ml.api.services import forecast, optimize
from ml.api.db import connect, demand_frame


TRAINER_VERSION = "fuelai-ml-2026.12.07.1"

app = FastAPI(
    title="FuelAI API",
    version="0.3.0",
    description="Servicio académico de pronóstico y optimización con datos importados."
)


# ============================================================
# NORMALIZACIÓN DE DEPARTAMENTOS
# ============================================================

DEPARTMENTS = {
    "LA PAZ": "La Paz",
    "COCHABAMBA": "Cochabamba",
    "SANTA CRUZ": "Santa Cruz",
    "ORURO": "Oruro",
    "POTOSI": "Potosí",
    "CHUQUISACA": "Chuquisaca",
    "TARIJA": "Tarija",
    "BENI": "Beni",
    "PANDO": "Pando",
}


def normalize_text(value):
    text = str(value or "").strip().upper()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(text.split())


def normalize_department(value):
    """
    Devuelve el nombre oficial del departamento.
    None significa ámbito nacional.
    """
    if value is None:
        return None

    normalized = normalize_text(value)

    if normalized in ("", "NACIONAL", "BOLIVIA", "TODOS", "TODO"):
        return None

    # Corrige algunos textos que pueden llegar con codificación incorrecta.
    normalized = normalized.replace("Ã­", "I").replace("Ã", "")

    if normalized not in DEPARTMENTS:
        raise ValueError(f"Departamento no reconocido: {value}")

    return DEPARTMENTS[normalized]


def normalize_fuel(value):
    return normalize_text(value)


# ============================================================
# DATOS OBSERVADOS
# ============================================================

def observed_frame(fuel: str):
    """Obtiene DEMANDA diaria reciente; nunca convierte datos mensuales en 7 días."""
    try:
        frame = demand_frame()
        if frame.empty:
            return None

        frame = frame.copy()
        frame["combustible"] = frame["combustible"].apply(normalize_fuel)
        frame = frame[frame["combustible"] == normalize_fuel(fuel)]
        if frame.empty:
            return None

        frame["fecha"] = pd.to_datetime(frame["fecha"], errors="coerce")
        frame["demanda"] = pd.to_numeric(frame["demanda"], errors="coerce")
        frame = frame.dropna(subset=["fecha", "demanda"])
        frame["departamento"] = frame["departamento"].apply(
            lambda value: normalize_department(value) or "NACIONAL"
        )
        if frame.empty:
            return None

        # Solo aceptar series realmente diarias y con cobertura reciente suficiente.
        # Un dato mensual/aislado nunca se interpreta como demanda de siete días.
        last_date = frame["fecha"].max()
        window_start = last_date - pd.Timedelta(days=6)
        frame = frame[frame["fecha"] >= window_start]
        daily_parts = []
        for _, group in frame.groupby("departamento"):
            dates = group["fecha"].drop_duplicates().sort_values()
            gaps = dates.diff().dt.days.dropna()
            if len(dates) < 5:
                continue
            if not gaps.empty and (float(gaps.median()) > 3 or int(gaps.max()) > 3):
                continue
            daily_parts.append(group)

        if not daily_parts:
            return None
        return pd.concat(daily_parts, ignore_index=True)

    except Exception:
        return None


def observed_demand(fuel: str, department: Optional[str] = None):
    """
    Devuelve demanda observada por departamento.

    Si se selecciona un departamento, devuelve únicamente ese.
    Si el ámbito es nacional, devuelve los departamentos disponibles.
    No exige que existan los nueve departamentos.
    """
    frame = observed_frame(fuel)

    if frame is None:
        return None

    if department:
        selected = normalize_department(department)

        if selected is None:
            department = None
        else:
            frame = frame[frame["departamento"] == selected]

            if frame.empty:
                return None

            values = frame.groupby("departamento")["demanda"].sum().to_dict()
            return {selected: float(values[selected])} if selected in values else None

    frame = frame[frame["departamento"] != "NACIONAL"]

    if frame.empty:
        return None

    values = frame.groupby("departamento")["demanda"].sum().to_dict()

    return {
        str(name): float(value)
        for name, value in values.items()
    } or None


def observed_stations(
    fuel: str,
    department: Optional[str] = None
):
    """
    Obtiene demanda observada por estación.
    Cuando hay ámbito departamental, filtra las estaciones
    para no enviar registros de otros departamentos.
    """
    try:
        with connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    departamento,
                    codigo_estacion AS station,
                    SUM(cantidad)::double precision AS demand
                FROM fuentes_csv_registros
                WHERE tipo_dato = 'DEMANDA'
                  AND UPPER(TRIM(combustible)) = UPPER(TRIM(%s))
                  AND fecha >= (
                      SELECT MAX(fecha) - INTERVAL '6 days'
                      FROM fuentes_csv_registros
                      WHERE tipo_dato = 'DEMANDA'
                        AND UPPER(TRIM(combustible)) = UPPER(TRIM(%s))
                  )
                  AND departamento IS NOT NULL
                  AND codigo_estacion IS NOT NULL
                  AND TRIM(codigo_estacion) <> ''
                  AND cantidad IS NOT NULL
                  AND cantidad >= 0
                GROUP BY departamento, codigo_estacion
                """,
                (fuel, fuel)
            ).fetchall()

        if not rows:
            return None

        selected = normalize_department(department) if department else None
        stations = []

        for row in rows:
            row_department = normalize_department(row["departamento"])

            # Ignorar registros sin departamento identificable.
            if row_department is None:
                continue

            # En ámbito departamental, excluir los demás departamentos.
            if selected and row_department != selected:
                continue

            stations.append({
                "department": row_department,
                "station": str(row["station"]),
                "demand": float(row["demand"]),
                "capacity": None
            })

        return stations or None

    except Exception:
        return None


def observed_station_data(fuel: str, department: Optional[str], demand):
    """No mezcla estaciones importadas con demanda sintética de otro ámbito."""
    if not demand:
        return None
    if department:
        return observed_stations(fuel, department)

    required = set(DEPARTMENTS.values())
    if not required.issubset(set(demand)):
        return None
    return observed_stations(fuel, None)


def observed_capacities(fuel: str):
    # Todavía no existe una fuente confiable de capacidades por estación.
    return None


# ============================================================
# CONFIGURACIÓN GENERAL
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)


# ============================================================
# MODELOS DE SOLICITUD
# ============================================================

class ForecastRequest(BaseModel):
    fuel: str = "GASOLINA"
    department: str = "La Paz"
    horizon_days: int = Field(default=7, ge=1, le=7)


class OptimizationRequest(BaseModel):
    fuel: str = "GASOLINA"
    department: Optional[str] = None
    availability: float = Field(default=85000, gt=0)
    use_priorities: bool = True
    use_capacity: bool = True


class ScenarioRequest(BaseModel):
    fuel: str = "GASOLINA"
    department: Optional[str] = None
    availability: float = Field(default=85000, gt=0)
    reduction_percentage: float = Field(default=20, ge=0, le=90)


# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/api/v1/health")
def health():
    try:
        with connect() as conn:
            count = conn.execute(
                """
                SELECT COUNT(*) AS n
                FROM fuentes_csv_registros
                WHERE tipo_dato = 'DEMANDA'
                  AND fecha IS NOT NULL
                  AND cantidad IS NOT NULL
                """
            ).fetchone()["n"]

        return {
            "status": "ok",
            "service": "FuelAI API",
            "data_mode": "postgresql",
            "imported_dataset_available": count > 0,
            "demand_rows": int(count),
            "storage": "PostgreSQL"
        }

    except Exception as error:
        return {
            "status": "degraded",
            "service": "FuelAI API",
            "data_mode": "database_unavailable",
            "database_error": str(error)
        }


# ============================================================
# PRONÓSTICOS
# ============================================================

@app.post("/api/v1/predictions/forecast")
def run_forecast(req: ForecastRequest):
    try:
        department = normalize_department(req.department)

        if department is None:
            raise ValueError(
                "El pronóstico requiere seleccionar un departamento específico."
            )

        return forecast.build_forecast(
            req.fuel,
            department,
            req.horizon_days
        )

    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Error al generar el pronóstico: {error}"
        )


# ============================================================
# OPTIMIZACIÓN DE DISTRIBUCIÓN
# ============================================================

@app.post("/api/v1/optimization/run")
def run_optimization(req: OptimizationRequest):
    try:
        department = normalize_department(req.department)

        demand = observed_demand(
            req.fuel,
            department
        )

        stations = observed_station_data(
            req.fuel,
            department,
            demand,
        )

        return optimize.solve(
            req.fuel,
            req.availability,
            req.use_priorities,
            req.use_capacity,
            demand,
            stations,
            observed_capacities(req.fuel),
            department=department
        )

    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Error en la optimización: {error}"
        )


# ============================================================
# SIMULACIÓN DE ESCENARIOS
# ============================================================

@app.post("/api/v1/scenarios/simulate")
def run_scenario(req: ScenarioRequest):
    try:
        department = normalize_department(req.department)

        reduced = req.availability * (
            1 - req.reduction_percentage / 100
        )

        demand = observed_demand(
            req.fuel,
            department
        )

        stations = observed_station_data(
            req.fuel,
            department,
            demand,
        )

        result = optimize.solve(
            req.fuel,
            reduced,
            True,
            True,
            demand,
            stations,
            observed_capacities(req.fuel),
            department=department
        )

        base_note = result.get("note", "")

        result.update({
            "original_availability": round(req.availability, 2),
            "reduced_availability": round(reduced, 2),
            "reduction_percentage": req.reduction_percentage,
            "note": (
                "Escenario hipotético: aplica una reducción a la "
                "disponibilidad ingresada y recalcula el plan; "
                "no representa un pronóstico de crisis real. "
                + base_note
            )
        })

        return result

    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Error al simular el escenario: {error}"
        )


# ============================================================
# ESTADO DE LOS MODELOS
# ============================================================

@app.get("/api/v1/models/status")
def model_status():
    model_dir = Path(__file__).resolve().parents[1] / "models"
    metrics_path = model_dir / "metrics.json"

    try:
        with connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS rows,
                    COUNT(DISTINCT fecha::date) AS days,
                    COUNT(
                        DISTINCT COALESCE(
                            NULLIF(departamento, ''),
                            'NACIONAL'
                        )
                    ) AS series,
                    (
                        SELECT COALESCE(MAX(importacion_id), 0)
                        FROM fuentes_csv_registros
                        WHERE tipo_dato = 'DEMANDA'
                    ) AS latest_import_id
                FROM fuentes_csv_registros
                WHERE tipo_dato = 'DEMANDA'
                  AND fecha IS NOT NULL
                  AND cantidad IS NOT NULL
                  AND cantidad >= 0
                  AND combustible IS NOT NULL
                """
            ).fetchone()

        available = int(row["rows"]) > 0

        metadata_path = model_dir / "metadata.json"
        metadata = (
            json.loads(metadata_path.read_text(encoding="utf-8"))
            if metadata_path.exists()
            else {}
        )

        trained = (
            (model_dir / "lightgbm_demand.joblib").exists()
            and metrics_path.exists()
            and metadata.get("source") == "postgresql"
            and metadata.get("trainer_version") == TRAINER_VERSION
            and int(metadata.get("latest_import_id", -1))
            == int(row["latest_import_id"])
        )

        model_exists = (model_dir / "lightgbm_demand.joblib").exists()
        stale = available and model_exists and not trained
        version_outdated = bool(metadata) and metadata.get("trainer_version") != TRAINER_VERSION
        import_outdated = bool(metadata) and int(metadata.get("latest_import_id", -1)) != int(row["latest_import_id"])

        if stale and version_outdated:
            message = "El pipeline ML fue actualizado. Vuelve a entrenar para regenerar el modelo con las variables y validaciones corregidas."
        elif stale and import_outdated:
            message = "Hay nuevas importaciones desde el último entrenamiento. Vuelve a entrenar para actualizar el modelo."
        elif stale:
            message = "El artefacto del modelo no coincide con los metadatos actuales. Vuelve a entrenar."
        elif available:
            message = "PostgreSQL contiene DEMANDA importada. Puedes entrenar cuando exista suficiente histórico."
        else:
            message = (
                "No hay registros clasificados como DEMANDA en PostgreSQL. "
                "Los despachos, programación e inventarios se conservan "
                "como variables auxiliares, pero no sustituyen la variable objetivo."
            )

        return {
            "trained": trained,
            "stale": stale,
            "trainer_version": metadata.get("trainer_version"),
            "current_trainer_version": TRAINER_VERSION,
            "dataset_available": available,
            "storage": "PostgreSQL",
            "rows": int(row["rows"]),
            "dates": int(row["days"]),
            "series": int(row["series"]),
            "message": message,
            "metrics": (
                json.loads(metrics_path.read_text(encoding="utf-8"))
                if trained
                else None
            )
        }

    except Exception as error:
        return {
            "trained": False,
            "dataset_available": False,
            "storage": "PostgreSQL",
            "message": f"No se pudo consultar PostgreSQL: {error}"
        }


# ============================================================
# ENTRENAMIENTO LIGHTGBM
# ============================================================

@app.post("/api/v1/models/train")
def train_model():
    try:
        with connect() as conn:
            count = conn.execute(
                """
                SELECT COUNT(*) AS n
                FROM fuentes_csv_registros
                WHERE tipo_dato = 'DEMANDA'
                  AND fecha IS NOT NULL
                  AND cantidad IS NOT NULL
                  AND cantidad >= 0
                """
            ).fetchone()["n"]

        if not count:
            return {
                "ok": False,
                "error": (
                    "No hay una variable objetivo DEMANDA en PostgreSQL. "
                    "Importa una serie de consumo o volumen comercializado "
                    "y clasifícala como DEMANDA."
                ),
                "code": "DEMAND_DATASET_MISSING",
                "storage": "PostgreSQL"
            }

    except Exception as error:
        return {
            "ok": False,
            "error": f"No se pudo conectar a PostgreSQL: {error}",
            "code": "DATABASE_UNAVAILABLE"
        }

    project_root = Path(__file__).resolve().parents[2]
    metrics_path = project_root / "ml" / "models" / "metrics.json"

    try:
        # Ejecutar como módulo desde la raíz conserva el paquete `ml` en sys.path.
        result = subprocess.run(
            [sys.executable, "-m", "ml.training.train_lightgbm"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=240,
            cwd=str(project_root),
        )

    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "error": "El entrenamiento superó el límite de cuatro minutos."
        }

    if result.returncode != 0:
        details = "\n".join(part for part in (result.stdout.strip(), result.stderr.strip()) if part)
        return {
            "ok": False,
            "error": details or "Entrenamiento no completado.",
        }

    try:
        if not metrics_path.exists():
            raise FileNotFoundError(f"No se generó {metrics_path}")

        return {
            "ok": True,
            "metrics": json.loads(
                metrics_path.read_text(encoding="utf-8")
            ),
            "message": "Modelo entrenado y métricas guardadas."
        }

    except Exception as error:
        return {
            "ok": False,
            "error": (
                "El entrenamiento terminó pero no se pudieron "
                f"leer métricas: {error}"
            )
        }
