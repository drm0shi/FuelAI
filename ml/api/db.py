
"""Acceso compartido a PostgreSQL: la base de datos es la fuente de verdad.

DEMANDA:
    Exclusivamente registros clasificados como DEMANDA.

FUENTES AUXILIARES:
    Despachos, programación e históricos de inventario que tengan
    información suficiente para asociarse temporal y geográficamente.

INVENTARIO ANH:
    Se consulta de forma independiente mediante inventory_frame().
    Conserva los códigos externos de producto y estación.
    No inventa equivalencias con los combustibles internos.
"""
from __future__ import annotations

import os
import pandas as pd
import psycopg
from psycopg.rows import dict_row


def connect():
    return psycopg.connect(
        host=os.getenv("FUELAI_DB_HOST", "127.0.0.1"),
        port=int(os.getenv("FUELAI_DB_PORT", "5432")),
        dbname=os.getenv("FUELAI_DB_NAME", "fuelai_db"),
        user=os.getenv("FUELAI_DB_USER", "postgres"),
        password=os.getenv("FUELAI_DB_PASSWORD", ""),
        row_factory=dict_row,
        connect_timeout=5,
    )


# Códigos externos de departamento ANH; mapeo validado con coordenadas.
# Se conservan también en el resultado para mantener trazabilidad.
ANH_DEPARTMENT_MAP = {
    "1": "Chuquisaca",
    "2": "La Paz",
    "3": "Cochabamba",
    "4": "Oruro",
    "5": "Potosí",
    "6": "Tarija",
    "7": "Santa Cruz",
    "8": "Beni",
    "9": "Pando",
}
# Los códigos id_producto_abs se conservan como identificadores externos.
# No se asignan a GASOLINA/DIESEL/GLP/GNV sin un catálogo oficial validado.


_DEPARTMENT_SQL = """CASE
    WHEN UPPER(TRANSLATE(TRIM(COALESCE(departamento,'')), 'ÁÉÍÓÚÜÑ', 'AEIOUUN')) LIKE '%LA PAZ%' THEN 'La Paz'
    WHEN UPPER(TRANSLATE(TRIM(COALESCE(departamento,'')), 'ÁÉÍÓÚÜÑ', 'AEIOUUN')) LIKE '%COCHABAMBA%' THEN 'Cochabamba'
    WHEN UPPER(TRANSLATE(TRIM(COALESCE(departamento,'')), 'ÁÉÍÓÚÜÑ', 'AEIOUUN')) LIKE '%SANTA CRUZ%' THEN 'Santa Cruz'
    WHEN UPPER(TRANSLATE(TRIM(COALESCE(departamento,'')), 'ÁÉÍÓÚÜÑ', 'AEIOUUN')) LIKE '%ORURO%' THEN 'Oruro'
    WHEN UPPER(TRANSLATE(TRIM(COALESCE(departamento,'')), 'ÁÉÍÓÚÜÑ', 'AEIOUUN')) LIKE '%POTOS%' THEN 'Potosí'
    WHEN UPPER(TRANSLATE(TRIM(COALESCE(departamento,'')), 'ÁÉÍÓÚÜÑ', 'AEIOUUN')) LIKE '%CHUQUISACA%' THEN 'Chuquisaca'
    WHEN UPPER(TRANSLATE(TRIM(COALESCE(departamento,'')), 'ÁÉÍÓÚÜÑ', 'AEIOUUN')) LIKE '%TARIJA%' THEN 'Tarija'
    WHEN UPPER(TRANSLATE(TRIM(COALESCE(departamento,'')), 'ÁÉÍÓÚÜÑ', 'AEIOUUN')) LIKE '%BENI%' THEN 'Beni'
    WHEN UPPER(TRANSLATE(TRIM(COALESCE(departamento,'')), 'ÁÉÍÓÚÜÑ', 'AEIOUUN')) LIKE '%PANDO%' THEN 'Pando'
    ELSE 'NACIONAL' END"""


_FUEL_SQL = """CASE
    WHEN UPPER(COALESCE(combustible,'')) LIKE '%GASOLINA%' THEN 'GASOLINA'
    WHEN UPPER(COALESCE(combustible,'')) LIKE '%DIESEL%' OR UPPER(COALESCE(combustible,'')) LIKE '%DIÉSEL%' THEN 'DIESEL'
    WHEN UPPER(COALESCE(combustible,'')) LIKE '%GLP%' OR UPPER(COALESCE(combustible,'')) LIKE '%LICUADO%' THEN 'GLP'
    WHEN UPPER(COALESCE(combustible,'')) LIKE '%GNV%' THEN 'GNV'
    ELSE UPPER(TRIM(COALESCE(combustible,''))) END"""


def demand_frame() -> pd.DataFrame:
    """Devuelve DEMANDA; excluye claves mensuales INE nacionales ambiguas sin dimensión de serie."""
    sql = f"""
        WITH grouped AS (
            SELECT
                f.fecha::date AS fecha,
                {_DEPARTMENT_SQL.replace('departamento', 'f.departamento')} AS departamento,
                {_FUEL_SQL.replace('combustible', 'f.combustible')} AS combustible,
                SUM(f.cantidad)::double precision AS demanda,
                COUNT(*)::integer AS source_rows,
                COUNT(*) FILTER (
                    WHERE LOWER(i.nombre_archivo) LIKE '%ine%'
                )::integer AS ine_source_rows
            FROM fuentes_csv_registros f
            JOIN importaciones_csv i ON i.id = f.importacion_id
            WHERE UPPER(TRIM(f.tipo_dato)) = 'DEMANDA'
              AND f.fecha IS NOT NULL
              AND f.cantidad IS NOT NULL
              AND f.cantidad >= 0
              AND f.combustible IS NOT NULL
              AND TRIM(f.combustible) <> ''
            GROUP BY f.fecha::date, 2, 3
        )
        SELECT fecha, departamento, combustible, demanda
        FROM grouped
        WHERE NOT (
            departamento = 'NACIONAL'
            AND EXTRACT(DAY FROM fecha) = 1
            AND ine_source_rows > 1
        )
        ORDER BY fecha
    """
    with connect() as conn:
        rows = conn.execute(sql).fetchall()

    return pd.DataFrame(rows)



def demand_quality_summary() -> dict[str, int]:
    """Cuenta claves nacionales mensuales ambiguas que se excluyen del ML.

    La importación INE existente perdió una dimensión de serie en los meses
    repetidos. No es correcto sumar ni elegir arbitrariamente esas filas.
    """
    sql = f"""
        WITH duplicated AS (
            SELECT
                f.fecha::date AS fecha,
                {_FUEL_SQL.replace('combustible', 'f.combustible')} AS combustible,
                COUNT(*)::integer AS source_rows
            FROM fuentes_csv_registros f
            JOIN importaciones_csv i ON i.id = f.importacion_id
            WHERE UPPER(TRIM(f.tipo_dato)) = 'DEMANDA'
              AND f.fecha IS NOT NULL
              AND f.cantidad IS NOT NULL
              AND f.cantidad >= 0
              AND f.combustible IS NOT NULL
              AND TRIM(f.combustible) <> ''
              AND {_DEPARTMENT_SQL.replace('departamento', 'f.departamento')} = 'NACIONAL'
              AND LOWER(i.nombre_archivo) LIKE '%ine%'
              AND EXTRACT(DAY FROM f.fecha::date) = 1
            GROUP BY f.fecha::date, 2
            HAVING COUNT(*) > 1
        )
        SELECT
            COUNT(*)::integer AS grupos_ambiguos,
            COALESCE(SUM(source_rows), 0)::integer AS filas_ambiguas
        FROM duplicated
    """
    with connect() as conn:
        row = conn.execute(sql).fetchone()
    return {
        "ambiguous_national_month_groups_excluded": int(row["grupos_ambiguos"]),
        "ambiguous_national_rows_excluded": int(row["filas_ambiguas"]),
    }


def source_features() -> pd.DataFrame:
    """Agrega fuentes auxiliares que tienen combustible y ámbito identificables.

    INVENTARIO ANH se excluye intencionalmente:
    su código de producto externo todavía no está relacionado con
    GASOLINA, DIESEL, GLP o GNV.

    Se conserva HISTORICO_INVENTARIO para fuentes que ya tengan
    combustible y ámbito correctamente identificados.
    """
    sql = f"""
        WITH normalized AS (
            SELECT
                fecha::date AS fecha,
                {_DEPARTMENT_SQL} AS departamento,
                {_FUEL_SQL} AS combustible,
                CASE
                    WHEN UPPER(TRIM(tipo_dato)) IN (
                        'DESPACHO', 'DESPACHOS',
                        'DESPACHO_YPFB', 'DESPACHOS_YPFB'
                    ) THEN 'DESPACHO'

                    WHEN UPPER(TRIM(tipo_dato)) IN (
                        'PROGRAMACION', 'PROGRAMACIÓN',
                        'PROGRAMACION_YPFB', 'PROGRAMACIÓN_YPFB'
                    ) THEN 'PROGRAMACION'

                    WHEN UPPER(TRIM(tipo_dato)) IN (
                        'HISTORICO_INVENTARIO',
                        'HISTÓRICO_INVENTARIO',
                        'SALDOS_HISTORICOS',
                        'SALDOS_HISTÓRICOS'
                    ) THEN 'HISTORICO_INVENTARIO'

                    ELSE NULL
                END AS tipo_normalizado,
                cantidad
            FROM fuentes_csv_registros
            WHERE fecha IS NOT NULL
              AND cantidad IS NOT NULL
              AND combustible IS NOT NULL
              AND TRIM(combustible) <> ''
              AND UPPER(TRIM(tipo_dato)) IN (
                'DESPACHO', 'DESPACHOS',
                'DESPACHO_YPFB', 'DESPACHOS_YPFB',
                'PROGRAMACION', 'PROGRAMACIÓN',
                'PROGRAMACION_YPFB', 'PROGRAMACIÓN_YPFB',
                'HISTORICO_INVENTARIO',
                'HISTÓRICO_INVENTARIO',
                'SALDOS_HISTORICOS',
                'SALDOS_HISTÓRICOS'
              )
        )
        SELECT
            fecha,
            departamento,
            combustible,
            tipo_normalizado AS tipo_dato,
            SUM(cantidad)::double precision AS valor,
            COUNT(*)::integer AS registros
        FROM normalized
        WHERE tipo_normalizado IS NOT NULL
        GROUP BY fecha, departamento, combustible, tipo_normalizado
        ORDER BY fecha
    """

    with connect() as conn:
        rows = conn.execute(sql).fetchall()

    columns = ["fecha", "departamento", "combustible"]

    for name in (
        "despacho",
        "programacion",
        "historico_inventario",
    ):
        columns.extend([
            f"feature_{name}",
            f"feature_{name}_rows",
        ])

    if not rows:
        return pd.DataFrame(columns=columns)

    raw = pd.DataFrame(rows)

    values = raw.pivot_table(
        index=["fecha", "departamento", "combustible"],
        columns="tipo_dato",
        values="valor",
        aggfunc="sum",
    )

    counts = raw.pivot_table(
        index=["fecha", "departamento", "combustible"],
        columns="tipo_dato",
        values="registros",
        aggfunc="sum",
    )

    values = values.join(counts, rsuffix="_rows").reset_index()

    for name in (
        "DESPACHO",
        "PROGRAMACION",
        "HISTORICO_INVENTARIO",
    ):
        count_col = f"{name}_rows"

        values[f"feature_{name.lower()}"] = (
            values[name] if name in values else 0.0
        )

        values[f"feature_{name.lower()}_rows"] = (
            values[count_col] if count_col in values else 0.0
        )

    result = values[["fecha", "departamento", "combustible"] + columns[3:]].copy()

    for col in columns[3:]:
        result[col] = pd.to_numeric(
            result[col],
            errors="coerce",
        ).fillna(0.0)

    return result


def inventory_frame(importacion_id: int | None = None) -> pd.DataFrame:
    """Consulta inventarios ANH conservando sus identificadores externos.

    No asigna combustible_id porque la equivalencia de id_producto_abs
    todavía no está confirmada.

    La información se extrae de datos_originales para no depender
    de un mapeo incompleto del importador.
    """
    sql = """
        SELECT
            id,
            importacion_id,
            numero_fila,
            fecha,
            estacion,
            codigo_estacion,
            latitud,
            longitud,
            estado,
            datos_originales
        FROM fuentes_csv_registros
        WHERE UPPER(TRIM(tipo_dato)) IN (
            'INVENTARIO',
            'INVENTARIOS',
            'INVENTARIO_ANH'
        )
          AND datos_originales IS NOT NULL
    """

    params = ()

    if importacion_id is not None:
        sql += " AND importacion_id = %s"
        params = (importacion_id,)

    sql += " ORDER BY fecha, codigo_estacion, id"

    with connect() as conn:
        rows = conn.execute(sql, params).fetchall()

    normalized = []

    for row in rows:
        original = row.get("datos_originales") or {}

        # psycopg normalmente devuelve JSONB como dict.
        # Esta protección evita fallos si la configuración cambia.
        if not isinstance(original, dict):
            continue

        product_code = original.get("id_producto_abs")
        department_code = original.get("departamento_id")

        product_code = (
            str(product_code).strip()
            if product_code is not None else None
        )

        department_code = (
            str(department_code).strip()
            if department_code is not None else None
        )

        raw_date = (
            original.get("fecha_actualizacion")
            or row.get("fecha")
        )

        raw_saldo = original.get("saldo_litros")

        try:
            saldo = float(raw_saldo) if raw_saldo not in (None, "") else None
        except (TypeError, ValueError):
            saldo = None

        try:
            latitud = (
                float(original["lat"])
                if original.get("lat") not in (None, "")
                else None
            )
        except (TypeError, ValueError):
            latitud = None

        try:
            longitud = (
                float(original["lng"])
                if original.get("lng") not in (None, "")
                else None
            )
        except (TypeError, ValueError):
            longitud = None

        normalized.append({
            "registro_id": row["id"],
            "importacion_id": row["importacion_id"],
            "numero_fila": row["numero_fila"],

            "fecha_observacion": pd.to_datetime(
                raw_date,
                errors="coerce",
            ),

            "departamento_codigo_anh": department_code,
            "departamento": ANH_DEPARTMENT_MAP.get(
                department_code,
                "NO_IDENTIFICADO",
            ),

            "producto_codigo_anh": product_code,

            "estacion_codigo_anh": str(
                original.get("id_eess") or row.get("codigo_estacion") or ""
            ).strip() or None,

            "estacion": (
                original.get("nombre")
                or row.get("estacion")
            ),

            "direccion": original.get("direccion"),

            "zona": original.get("zona"),

            "saldo_litros": saldo,
            "unidad": "L",

            "estado": (
                original.get("saldo_estado")
                or row.get("estado")
            ),

            "con_venta": original.get("con_venta"),
            "despacho_en_curso": original.get("despacho_en_curso"),
            "fecha_ultima_venta": pd.to_datetime(
                original.get("fecha_ultima_venta"),
                errors="coerce",
            ),

            "latitud": latitud,
            "longitud": longitud,

            "fuente": "ANH",
            "es_sintetico": False,
        })

    columns = [
        "registro_id",
        "importacion_id",
        "numero_fila",
        "fecha_observacion",
        "departamento_codigo_anh",
        "departamento",
        "producto_codigo_anh",
        "estacion_codigo_anh",
        "estacion",
        "direccion",
        "zona",
        "saldo_litros",
        "unidad",
        "estado",
        "con_venta",
        "despacho_en_curso",
        "fecha_ultima_venta",
        "latitud",
        "longitud",
        "fuente",
        "es_sintetico",
    ]

    result = pd.DataFrame(normalized, columns=columns)

    if not result.empty:
        result = result[
            result["fecha_observacion"].notna()
            & result["saldo_litros"].notna()
            & (result["saldo_litros"] >= 0)
        ].reset_index(drop=True)

    return result
