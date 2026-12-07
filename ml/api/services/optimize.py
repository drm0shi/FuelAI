
from __future__ import annotations

import math
import unicodedata
from typing import Any, Optional

try:
    import pulp
except ImportError:
    pulp = None


# ============================================================
# CONFIGURACIÓN
# ============================================================

DEPARTMENTS = [
    ("La Paz", 1.15),
    ("Cochabamba", 1.00),
    ("Santa Cruz", 1.25),
    ("Oruro", 0.58),
    ("Potosí", 0.62),
    ("Chuquisaca", 0.55),
    ("Tarija", 0.57),
    ("Beni", 0.45),
    ("Pando", 0.28),
]

META = {
    "GASOLINA": ("L", 2450),
    "DIESEL": ("L", 2100),
    "GLP": ("garrafas", 190),
    "GNV": ("m³", 1650),
}


# ============================================================
# NORMALIZACIÓN
# ============================================================

def _normalize_text(value: Any) -> str:
    text = str(value or "").strip().upper()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(
        char for char in text
        if not unicodedata.combining(char)
    )
    return " ".join(text.split())


def _normalize_department(value: Any) -> Optional[str]:
    if value is None:
        return None

    normalized = _normalize_text(value)

    if normalized in ("", "NACIONAL", "BOLIVIA", "TODOS", "TODO"):
        return None

    departments = {
        _normalize_text(name): name
        for name, _ in DEPARTMENTS
    }

    if normalized not in departments:
        raise ValueError(
            f"Departamento no reconocido en el optimizador: {value}"
        )

    return departments[normalized]


def _valid_number(value: Any) -> Optional[float]:
    try:
        number = float(value)
        if math.isfinite(number) and number >= 0:
            return number
    except (TypeError, ValueError):
        pass

    return None


# ============================================================
# DISTRIBUCIÓN CON LÍMITES
# ============================================================

def _distribute(
    amount: float,
    weights: dict[str, float],
    capacities: Optional[dict[str, float]] = None,
) -> dict[str, float]:
    """
    Distribuye una cantidad proporcionalmente.
    Respeta capacidades individuales cuando están disponibles.
    """
    result = {name: 0.0 for name in weights}
    remaining = max(0.0, amount)
    active = set(weights)

    while active and remaining > 1e-8:
        total_weight = sum(
            max(0.0, weights[name])
            for name in active
        )

        if total_weight <= 0:
            proposals = {
                name: remaining / len(active)
                for name in active
            }
        else:
            proposals = {
                name: remaining * max(0.0, weights[name]) / total_weight
                for name in active
            }

        saturated = []

        if capacities is not None:
            saturated = [
                name for name in active
                if proposals[name] >= (
                    max(0.0, capacities[name] - result[name]) - 1e-8
                )
            ]

        if not saturated:
            for name, value in proposals.items():
                result[name] += value
            remaining = 0.0
            break

        for name in saturated:
            room = max(0.0, capacities[name] - result[name])
            result[name] += room
            remaining -= room
            active.remove(name)

    return result


def _weighted_waterfill(
    demand: dict[str, float],
    capacities: dict[str, float],
    weights: dict[str, float],
    availability: float,
) -> dict[str, float]:
    """Respaldo proporcional ponderado con límites de capacidad."""

    return _distribute(
        amount=availability,
        weights=weights,
        capacities=capacities,
    )


# ============================================================
# PREPARACIÓN DE DEMANDA
# ============================================================

def _prepare_demand(
    department: Optional[str],
    demand_by_department: Optional[dict[str, float]],
    base: float,
):
    """
    Ámbito departamental:
      - Usa demanda observada si existe para ese departamento.
      - Si no existe, usa una estimación sintética solo para ese departamento.

    Ámbito nacional:
      - Usa datos observados solamente si existen los nueve departamentos.
      - Si están incompletos, utiliza una demostración sintética nacional.
        Evita presentar datos parciales como demanda nacional completa.
    """

    factors = {
        name: factor
        for name, factor in DEPARTMENTS
    }

    observed = {}

    for key, value in (demand_by_department or {}).items():
        try:
            name = _normalize_department(key)
            number = _valid_number(value)

            if name is not None and number is not None:
                observed[name] = number
        except ValueError:
            continue

    if department:
        selected = department

        if selected in observed:
            demand = {selected: observed[selected]}
            source = "DEMANDA_IMPORTADA_ULTIMOS_7_DIAS"
            observed_used = True
        else:
            demand = {
                selected: base * factors[selected] * 7 * 8
            }
            source = "SINTETICA_DEMO_DEPARTAMENTO"
            observed_used = False

        return demand, source, observed_used

    all_departments = {
        name for name, _ in DEPARTMENTS
    }

    if all_departments.issubset(set(observed)):
        demand = {
            name: observed[name]
            for name, _ in DEPARTMENTS
        }
        source = "DEMANDA_IMPORTADA_ULTIMOS_7_DIAS"
        observed_used = True
    else:
        demand = {
            name: base * factor * 7 * 8
            for name, factor in DEPARTMENTS
        }
        source = "SINTETICA_DEMO_NACIONAL"
        observed_used = False

    return demand, source, observed_used


# ============================================================
# OPTIMIZADOR
# ============================================================

def solve(
    fuel: str,
    availability: float,
    use_priorities: bool = True,
    use_capacity: bool = True,
    demand_by_department: Optional[dict[str, float]] = None,
    station_demand: Optional[list[dict[str, Any]]] = None,
    capacity_by_department: Optional[dict[str, float]] = None,
    department: Optional[str] = None,
) -> dict[str, Any]:

    fuel = str(fuel).upper().strip()

    if fuel not in META:
        raise ValueError(f"Combustible no soportado: {fuel}")

    try:
        availability = float(availability)
    except (TypeError, ValueError):
        raise ValueError("La disponibilidad debe ser un número válido.")

    if not math.isfinite(availability) or availability < 0:
        raise ValueError(
            "La disponibilidad debe ser un número finito y no negativo."
        )

    department = _normalize_department(department)

    unit, base = META[fuel]

    # --------------------------------------------------------
    # 1. Seleccionar ámbito
    # --------------------------------------------------------

    if department:
        selected_departments = [
            item for item in DEPARTMENTS
            if item[0] == department
        ]
        scope = "DEPARTAMENTAL"
    else:
        selected_departments = DEPARTMENTS.copy()
        scope = "NACIONAL"

    if not selected_departments:
        raise ValueError("No se encontraron departamentos para optimizar.")

    department_names = {
        name for name, _ in selected_departments
    }

    # --------------------------------------------------------
    # 2. Obtener demanda observada o sintética
    # --------------------------------------------------------

    demand, demand_source, use_observed = _prepare_demand(
        department,
        demand_by_department,
        base,
    )

    # Asegurar que la demanda corresponda únicamente al ámbito.
    demand = {
        name: demand[name]
        for name in department_names
        if name in demand
    }

    if not demand:
        raise ValueError("No fue posible construir la demanda del escenario.")

    # --------------------------------------------------------
    # 3. Capacidades departamentales
    # --------------------------------------------------------

    capacity_values = {}

    for key, value in (capacity_by_department or {}).items():
        try:
            name = _normalize_department(key)
            number = _valid_number(value)

            if name in department_names and number is not None:
                capacity_values[name] = number
        except ValueError:
            continue

    has_real_capacity = (
        use_capacity
        and all(
            name in capacity_values
            for name in department_names
        )
    )

    if has_real_capacity:
        capacities = {
            name: min(demand[name], capacity_values[name])
            for name in demand
        }
        capacity_source = "IMPORTADA_CAPACIDAD"
    elif use_capacity:
        capacities = {
            name: demand[name] * 0.82
            for name in demand
        }
        capacity_source = "SUPUESTO_82_POR_CIENTO_DEMANDA"
    else:
        capacities = demand.copy()
        capacity_source = "SIN_LIMITE_ADICIONAL"

    # --------------------------------------------------------
    # 4. Pesos de prioridad
    # --------------------------------------------------------

    priorities = {
        name: priority
        for name, priority in selected_departments
    }

    weights = {
        name: (
            priorities[name] if use_priorities else 1.0
        ) * demand[name]
        for name in demand
    }

    # --------------------------------------------------------
    # 5. Optimización Max-Min mediante PuLP / CBC
    # --------------------------------------------------------

    allocations = {}
    solver_name = "Water-filling ponderado (respaldo)"
    status = "FEASIBLE"
    fairness_level = 0.0

    if pulp is not None:
        try:
            solver = pulp.COIN_CMD(msg=False)

            if solver.available():
                model = pulp.LpProblem(
                    "FuelAI_MaxMin_Fairness",
                    pulp.LpMaximize,
                )

                x = {
                    name: pulp.LpVariable(
                        f"allocation_{index}",
                        lowBound=0,
                        upBound=capacities[name],
                    )
                    for index, (name, _) in enumerate(
                        selected_departments
                    )
                }

                z = pulp.LpVariable(
                    "minimum_weighted_coverage",
                    lowBound=0,
                )

                model += z
                model += pulp.lpSum(x.values()) <= availability

                for name in demand:
                    if weights[name] > 0:
                        model += x[name] >= z * weights[name]

                first_status = model.solve(solver)

                if pulp.LpStatus[first_status] == "Optimal":
                    fairness_level = max(
                        0.0,
                        float(z.value() or 0.0),
                    )

                    # Segunda fase: mantener la cobertura mínima
                    # y maximizar la cantidad total distribuida.
                    model += z >= max(
                        0.0,
                        fairness_level - 1e-8,
                    )

                    model.sense = pulp.LpMaximize
                    model.setObjective(pulp.lpSum(x.values()))

                    second_status = model.solve(solver)

                    if pulp.LpStatus[second_status] == "Optimal":
                        allocations = {
                            name: max(
                                0.0,
                                float(x[name].value() or 0.0),
                            )
                            for name in demand
                        }

                        solver_name = "PuLP / CBC · Max-Min"
                        status = "OPTIMAL"

        except Exception as error:
            print(f"FuelAI optimizer warning: {error}")

    # --------------------------------------------------------
    # 6. Respaldo si CBC no está disponible
    # --------------------------------------------------------

    if not allocations:
        allocations = _weighted_waterfill(
            demand,
            capacities,
            weights,
            availability,
        )

        fairness_level = min(
            (
                allocations[name] / weights[name]
                for name in demand
                if weights[name] > 0
            ),
            default=0.0,
        )

        solver_name = "Water-filling ponderado (respaldo)"
        status = "FEASIBLE"

    # --------------------------------------------------------
    # 7. Resultados por departamento
    # --------------------------------------------------------

    rows = []

    for name, _ in selected_departments:
        allocated = min(
            capacities[name],
            max(0.0, allocations.get(name, 0.0)),
        )

        rows.append({
            "department": name,
            "demand": round(demand[name], 2),
            "capacity": round(capacities[name], 2),
            "allocated": round(allocated, 2),
            "unmet": round(
                max(0.0, demand[name] - allocated),
                2,
            ),
            "coverage_percentage": round(
                allocated / demand[name] * 100,
                2,
            ) if demand[name] else 0.0,
        })

    allocated_total = sum(
        row["allocated"] for row in rows
    )

    unmet_total = sum(
        row["unmet"] for row in rows
    )

    total_demand = sum(demand.values())
    total_capacity = sum(capacities.values())

    # --------------------------------------------------------
    # 8. Distribución por estación
    # --------------------------------------------------------

    normalized_stations = []

    for item in (station_demand or []):
        try:
            station_department = _normalize_department(
                item.get("department")
            )

            station_value = _valid_number(
                item.get("demand")
            )

            if (
                station_department not in department_names
                or station_value is None
            ):
                continue

            normalized_stations.append({
                "department": station_department,
                "station": str(
                    item.get("station") or "ESTACION_SIN_CODIGO"
                ),
                "demand": station_value,
                "capacity": _valid_number(item.get("capacity")),
            })

        except ValueError:
            continue

    station_rows = []
    imported_count = 0
    demo_count = 0

    for row in rows:
        dept = row["department"]

        dept_stations = [
            item for item in normalized_stations
            if item["department"] == dept
        ]

        if dept_stations:
            station_weights = {
                str(index): item["demand"]
                for index, item in enumerate(dept_stations)
            }

            station_capacities = None

            if all(
                item["capacity"] is not None
                for item in dept_stations
            ):
                station_capacities = {
                    str(index): item["capacity"]
                    for index, item in enumerate(dept_stations)
                }

            station_allocations = _distribute(
                row["allocated"],
                station_weights,
                station_capacities,
            )

            for index, item in enumerate(dept_stations):
                key = str(index)
                station_allocated = station_allocations[key]
                station_capacity = item["capacity"]

                station_rows.append({
                    "station": item["station"],
                    "department": dept,
                    "demand": round(item["demand"], 2),
                    "capacity": (
                        round(station_capacity, 2)
                        if station_capacity is not None
                        else None
                    ),
                    "allocated": round(station_allocated, 2),
                    "unmet": round(
                        max(0.0, item["demand"] - station_allocated),
                        2,
                    ),
                    "source": "IMPORTADA",
                })

                imported_count += 1

        else:
            # Destinos ficticios únicamente para demostración.
            code = "".join(
                char for char in dept.upper()
                if char.isalnum()
            )[:3]

            station_demand_parts = [
                row["demand"] / 4
                for _ in range(3)
            ]

            station_demand_parts.append(
                row["demand"] - sum(station_demand_parts)
            )

            station_allocated_parts = [
                row["allocated"] / 4
                for _ in range(3)
            ]

            station_allocated_parts.append(
                row["allocated"] - sum(station_allocated_parts)
            )

            for index in range(4):
                station_demand_value = station_demand_parts[index]
                station_allocated = station_allocated_parts[index]

                station_rows.append({
                    "station": f"DEMO-{code}-{index + 1:02d}",
                    "department": dept,
                    "demand": round(station_demand_value, 2),
                    "capacity": None,
                    "allocated": round(station_allocated, 2),
                    "unmet": round(
                        max(
                            0.0,
                            station_demand_value - station_allocated,
                        ),
                        2,
                    ),
                    "source": "SINTÉTICA_DEMO",
                })

                demo_count += 1

    if imported_count and demo_count:
        station_source = "MIXTA_IMPORTADA_Y_DEMO"
    elif imported_count:
        station_source = "IMPORTADA"
    else:
        station_source = "SINTÉTICA_DEMO"

    # --------------------------------------------------------
    # 9. Respuesta
    # --------------------------------------------------------

    notes = []

    if use_observed:
        notes.append(
            "La demanda procede de registros DEMANDA importados "
            "de los últimos siete días."
        )
    else:
        if department:
            notes.append(
                f"No hay demanda observada disponible para {department}. "
                "Se utilizó una estimación sintética exclusivamente "
                "para ese departamento."
            )
        else:
            notes.append(
                "No existen registros observados completos para los "
                "nueve departamentos. Se utilizó una estimación "
                "sintética nacional."
            )

    if capacity_source == "IMPORTADA_CAPACIDAD":
        notes.append(
            "Se aplicaron capacidades departamentales importadas."
        )
    elif capacity_source == "SUPUESTO_82_POR_CIENTO_DEMANDA":
        notes.append(
            "Se aplicó un supuesto de capacidad equivalente al "
            "82% de la demanda; no representa capacidad observada."
        )
    else:
        notes.append(
            "No se aplicó un límite adicional de capacidad."
        )

    if station_source == "IMPORTADA":
        notes.append(
            "La distribución por estación utiliza registros importados."
        )
    elif station_source == "MIXTA_IMPORTADA_Y_DEMO":
        notes.append(
            "Hay estaciones importadas y destinos DEMO ficticios "
            "para departamentos sin información por estación."
        )
    else:
        notes.append(
            "Los destinos DEMO son ficticios y no representan "
            "estaciones reales. Importa códigos y demanda por estación "
            "para activar la distribución real."
        )

    notes.append(
        "Max-Min busca garantizar un nivel mínimo de cobertura "
        "ponderada antes de asignar excedentes."
    )

    return {
        "status": status,
        "fuel": fuel,
        "unit": unit,
        "scope": scope,
        "department": department or "NACIONAL",
        "solver": solver_name,
        "policy": (
            "Max-Min ponderado"
            if use_priorities
            else "Max-Min equitativo"
        ),
        "demand_source": demand_source,
        "station_source": station_source,
        "capacity_source": capacity_source,
        "fairness_level": round(fairness_level, 8),
        "availability": round(availability, 2),
        "total_demand": round(total_demand, 2),
        "total_capacity": round(total_capacity, 2),
        "total_allocated": round(allocated_total, 2),
        "unmet_demand": round(unmet_total, 2),
        "unused_availability": round(
            max(0.0, availability - allocated_total),
            2,
        ),
        "coverage_percentage": round(
            allocated_total / total_demand * 100,
            2,
        ) if total_demand else 0.0,
        "department_allocations": rows,
        "station_allocations": station_rows,
        "note": " ".join(notes),
    }
