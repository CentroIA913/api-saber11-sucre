import os
import re
import unicodedata
from typing import Optional, List, Dict, Any

import pandas as pd
from fastapi import FastAPI, Query, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware


APP_TITLE = "API Clasificación Saber 11 Sucre"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.getenv("SABER11_EXCEL_PATH", os.path.join(BASE_DIR, "data", "base_saber11_sucre_2014_2025.xlsx"))
API_KEY = os.getenv("SABER11_API_KEY", "")


def verificar_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    """
    Seguridad simple por API Key.
    - Para pruebas locales, si SABER11_API_KEY está vacío, no exige clave.
    - En producción, defina SABER11_API_KEY y envíe el encabezado x-api-key.
    """
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="API Key inválida o ausente.")


def normalizar_texto(valor: Any) -> str:
    if valor is None:
        return ""
    texto = str(valor).strip().lower()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"\s+", " ", texto)
    return texto


def limpiar_codigo(valor: Any) -> str:
    if pd.isna(valor):
        return ""
    texto = str(valor).strip()
    if texto.endswith(".0"):
        texto = texto[:-2]
    return texto


COLUMNAS_REQUERIDAS = [
    "Código Dane",
    "Nombre del Establecimiento",
    "Municipio",
    "Sector",
    "Clasificación",
    "Matriculados (últimos 3 años)",
    "Evaluados (últimos 3 años)",
    "Índice de Matemática",
    "Índice de Ciencias Naturales",
    "Índice de Sociales y Ciudadanas",
    "Índice de Lectura Crítica",
    "Índice de Inglés",
    "Índice Total",
    "AÑO",
]


def cargar_base() -> pd.DataFrame:
    if not os.path.exists(DATA_PATH):
        raise RuntimeError(f"No se encontró el archivo de datos: {DATA_PATH}")

    # Lee la primera hoja del Excel institucional.
    df = pd.read_excel(DATA_PATH, sheet_name=0)

    faltantes = [c for c in COLUMNAS_REQUERIDAS if c not in df.columns]
    if faltantes:
        raise RuntimeError(f"Faltan columnas requeridas en la base: {faltantes}")

    df = df[COLUMNAS_REQUERIDAS].copy()

    # Normalización de tipos.
    df["Código Dane"] = df["Código Dane"].apply(limpiar_codigo)
    df["AÑO"] = pd.to_numeric(df["AÑO"], errors="coerce").astype("Int64")

    for col in [
        "Matriculados (últimos 3 años)",
        "Evaluados (últimos 3 años)",
        "Índice de Matemática",
        "Índice de Ciencias Naturales",
        "Índice de Sociales y Ciudadanas",
        "Índice de Lectura Crítica",
        "Índice de Inglés",
        "Índice Total",
    ]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Campos auxiliares para búsqueda flexible.
    df["_nombre_norm"] = df["Nombre del Establecimiento"].apply(normalizar_texto)
    df["_municipio_norm"] = df["Municipio"].apply(normalizar_texto)
    df["_sector_norm"] = df["Sector"].apply(normalizar_texto)
    df["_clasificacion_norm"] = df["Clasificación"].apply(normalizar_texto)

    return df


DF = cargar_base()

app = FastAPI(
    title=APP_TITLE,
    version="1.0.0",
    description=(
        "API para consultar la base histórica de clasificación de planteles Saber 11 "
        "del departamento de Sucre 2014-2025."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
)


def serializar(df: pd.DataFrame) -> List[Dict[str, Any]]:
    registros = df.drop(columns=[c for c in df.columns if c.startswith("_")], errors="ignore")
    registros = registros.where(pd.notnull(registros), None)
    return registros.to_dict(orient="records")


def filtrar_base(
    codigo_dane: Optional[str] = None,
    nombre: Optional[str] = None,
    municipio: Optional[str] = None,
    anio: Optional[int] = None,
    sector: Optional[str] = None,
    categoria: Optional[str] = None,
) -> pd.DataFrame:
    data = DF.copy()

    if codigo_dane:
        data = data[data["Código Dane"] == limpiar_codigo(codigo_dane)]

    if nombre:
        q = normalizar_texto(nombre)
        data = data[data["_nombre_norm"].str.contains(re.escape(q), na=False)]

    if municipio:
        q = normalizar_texto(municipio)
        data = data[data["_municipio_norm"] == q]

    if anio:
        data = data[data["AÑO"] == anio]

    if sector:
        q = normalizar_texto(sector)
        data = data[data["_sector_norm"] == q]

    if categoria:
        q = normalizar_texto(categoria)
        data = data[data["_clasificacion_norm"] == q]

    return data


@app.get("/", dependencies=[Depends(verificar_api_key)])
def inicio():
    return {
        "api": APP_TITLE,
        "version": "1.0.0",
        "registros": int(len(DF)),
        "anio_min": int(DF["AÑO"].min()),
        "anio_max": int(DF["AÑO"].max()),
        "endpoints": [
            "/institucion",
            "/historico/{codigo_dane}",
            "/municipio/{municipio}",
            "/ranking",
            "/categorias",
            "/areas",
            "/riesgo",
            "/openapi.json",
            "/docs",
        ],
    }


@app.get("/institucion", dependencies=[Depends(verificar_api_key)])
def consultar_institucion(
    codigo_dane: Optional[str] = Query(default=None, description="Código DANE del establecimiento o sede."),
    nombre: Optional[str] = Query(default=None, description="Nombre o fragmento del nombre del establecimiento."),
    municipio: Optional[str] = Query(default=None, description="Municipio para desambiguar nombres."),
    anio: Optional[int] = Query(default=None, ge=2014, le=2025, description="Año de clasificación."),
):
    if not any([codigo_dane, nombre, municipio, anio]):
        raise HTTPException(status_code=400, detail="Debe enviar al menos un filtro: codigo_dane, nombre, municipio o anio.")

    data = filtrar_base(codigo_dane=codigo_dane, nombre=nombre, municipio=municipio, anio=anio)
    data = data.sort_values(["AÑO", "Municipio", "Nombre del Establecimiento"], ascending=[True, True, True])

    return {
        "total": int(len(data)),
        "resultados": serializar(data),
        "nota": "Datos tomados de la base histórica cargada. No corresponde a puntaje global individual.",
    }


@app.get("/historico/{codigo_dane}", dependencies=[Depends(verificar_api_key)])
def consultar_historico(
    codigo_dane: str,
    anio_inicio: int = Query(default=2014, ge=2014, le=2025),
    anio_fin: int = Query(default=2025, ge=2014, le=2025),
):
    if anio_inicio > anio_fin:
        raise HTTPException(status_code=400, detail="anio_inicio no puede ser mayor que anio_fin.")

    data = filtrar_base(codigo_dane=codigo_dane)
    data = data[(data["AÑO"] >= anio_inicio) & (data["AÑO"] <= anio_fin)]
    data = data.sort_values("AÑO")

    if data.empty:
        raise HTTPException(status_code=404, detail="No se encontraron registros para el Código DANE indicado.")

    mejor = data.loc[data["Índice Total"].idxmax()]
    critico = data.loc[data["Índice Total"].idxmin()]

    return {
        "codigo_dane": limpiar_codigo(codigo_dane),
        "total_anios": int(len(data)),
        "mejor_anio": {
            "anio": int(mejor["AÑO"]),
            "indice_total": float(mejor["Índice Total"]),
            "clasificacion": mejor["Clasificación"],
        },
        "anio_critico": {
            "anio": int(critico["AÑO"]),
            "indice_total": float(critico["Índice Total"]),
            "clasificacion": critico["Clasificación"],
        },
        "serie": serializar(data),
    }


@app.get("/municipio/{municipio}", dependencies=[Depends(verificar_api_key)])
def consultar_municipio(
    municipio: str,
    anio: Optional[int] = Query(default=None, ge=2014, le=2025),
    categoria: Optional[str] = Query(default=None, description="A+, A, B, C o D."),
):
    data = filtrar_base(municipio=municipio, anio=anio, categoria=categoria)
    data = data.sort_values(["AÑO", "Índice Total"], ascending=[False, False])

    return {
        "municipio": municipio,
        "anio": anio,
        "total": int(len(data)),
        "resultados": serializar(data),
    }


@app.get("/ranking", dependencies=[Depends(verificar_api_key)])
def generar_ranking(
    anio: int = Query(..., ge=2014, le=2025),
    municipio: Optional[str] = Query(default=None),
    sector: Optional[str] = Query(default=None),
    limite: int = Query(default=20, ge=1, le=200),
):
    data = filtrar_base(anio=anio, municipio=municipio, sector=sector)
    data = data.sort_values("Índice Total", ascending=False).head(limite).copy()
    data.insert(0, "Puesto", range(1, len(data) + 1))

    return {
        "anio": anio,
        "municipio": municipio,
        "sector": sector,
        "criterio": "Índice Total de mayor a menor",
        "total_devuelto": int(len(data)),
        "ranking": serializar(data),
    }


@app.get("/categorias", dependencies=[Depends(verificar_api_key)])
def distribucion_categorias(
    anio: int = Query(..., ge=2014, le=2025),
    municipio: Optional[str] = Query(default=None),
    sector: Optional[str] = Query(default=None),
):
    data = filtrar_base(anio=anio, municipio=municipio, sector=sector)
    conteo = (
        data.groupby("Clasificación", dropna=False)
        .size()
        .reset_index(name="total_instituciones")
        .sort_values("Clasificación")
    )
    return {
        "anio": anio,
        "municipio": municipio,
        "sector": sector,
        "total_instituciones": int(len(data)),
        "distribucion": conteo.where(pd.notnull(conteo), None).to_dict(orient="records"),
    }


@app.get("/areas", dependencies=[Depends(verificar_api_key)])
def comparar_areas(
    anio: int = Query(..., ge=2014, le=2025),
    codigo_dane: Optional[str] = Query(default=None),
    municipio: Optional[str] = Query(default=None),
):
    data = filtrar_base(anio=anio, codigo_dane=codigo_dane, municipio=municipio)
    if data.empty:
        raise HTTPException(status_code=404, detail="No se encontraron registros para los filtros indicados.")

    cols = [
        "Índice de Matemática",
        "Índice de Lectura Crítica",
        "Índice de Ciencias Naturales",
        "Índice de Sociales y Ciudadanas",
        "Índice de Inglés",
    ]
    promedios = data[cols].mean(numeric_only=True).sort_values(ascending=False)
    return {
        "anio": anio,
        "codigo_dane": codigo_dane,
        "municipio": municipio,
        "total_registros": int(len(data)),
        "area_mas_fuerte": {"area": promedios.index[0], "indice_promedio": float(promedios.iloc[0])},
        "area_mas_debil": {"area": promedios.index[-1], "indice_promedio": float(promedios.iloc[-1])},
        "promedios_por_area": [
            {"area": k, "indice_promedio": float(v)} for k, v in promedios.items()
        ],
    }


@app.get("/riesgo", dependencies=[Depends(verificar_api_key)])
def instituciones_en_riesgo(
    anio: int = Query(..., ge=2014, le=2025),
    municipio: Optional[str] = Query(default=None),
    incluir_c: bool = Query(default=True, description="Si es true, incluye categoría C además de D."),
    limite: int = Query(default=100, ge=1, le=500),
):
    data = filtrar_base(anio=anio, municipio=municipio)
    categorias = ["d", "c"] if incluir_c else ["d"]
    data = data[data["_clasificacion_norm"].isin(categorias)]
    data = data.sort_values("Índice Total", ascending=True).head(limite)

    return {
        "anio": anio,
        "municipio": municipio,
        "criterio": "Instituciones en categoría D o C, ordenadas por menor Índice Total.",
        "total": int(len(data)),
        "resultados": serializar(data),
    }
