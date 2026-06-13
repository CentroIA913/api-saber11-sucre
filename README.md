# API Clasificación Saber 11 Sucre

API real en Python/FastAPI para consultar la base histórica de clasificación de planteles Saber 11 del departamento de Sucre 2014-2025.

## 1. Requisitos

- Python 3.10 o superior.
- Archivo Excel de la base histórica en `data/base_saber11_sucre_2014_2025.xlsx`.

## 2. Instalación local

```bash
cd api_saber11_sucre
python -m venv .venv
```

En Windows:

```bash
.venv\Scripts\activate
```

En macOS/Linux:

```bash
source .venv/bin/activate
```

Instalar dependencias:

```bash
pip install -r requirements.txt
```

## 3. Ejecutar la API

Para prueba local sin API Key:

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Abrir en el navegador:

```text
http://127.0.0.1:8000/docs
```

## 4. Activar API Key

En producción, defina una clave:

Windows PowerShell:

```powershell
$env:SABER11_API_KEY="mi_clave_segura"
uvicorn main:app --host 0.0.0.0 --port 8000
```

macOS/Linux:

```bash
export SABER11_API_KEY="mi_clave_segura"
uvicorn main:app --host 0.0.0.0 --port 8000
```

Cuando consulte la API, envíe el encabezado:

```text
x-api-key: mi_clave_segura
```

## 5. Endpoints principales

### Consulta por institución

```text
GET /institucion?codigo_dane=CODIGO
GET /institucion?nombre=NOMBRE&municipio=MUNICIPIO&anio=2025
```

### Histórico institucional

```text
GET /historico/{codigo_dane}
```

### Consulta municipal

```text
GET /municipio/SINCELEJO?anio=2025
```

### Ranking

```text
GET /ranking?anio=2025&limite=20
GET /ranking?anio=2025&municipio=SINCELEJO&limite=10
```

### Distribución por categorías

```text
GET /categorias?anio=2025
GET /categorias?anio=2025&municipio=COROZAL
```

### Áreas fuertes y débiles

```text
GET /areas?anio=2025&codigo_dane=CODIGO
GET /areas?anio=2025&municipio=SINCELEJO
```

### Instituciones en riesgo

```text
GET /riesgo?anio=2025
GET /riesgo?anio=2025&municipio=SINCELEJO&incluir_c=true
```

## 6. OpenAPI para Actions

FastAPI genera automáticamente el esquema OpenAPI en:

```text
http://127.0.0.1:8000/openapi.json
```

Para conectar esta API como Action del GPT, la API debe estar publicada en una URL HTTPS pública, por ejemplo:

```text
https://api.tu-dominio.edu.co/openapi.json
```

Luego, en el editor del GPT:

1. Ir a **Configure / Configurar**.
2. Ir a **Actions / Acciones**.
3. Crear una nueva acción.
4. Seleccionar autenticación por API Key si se usa `SABER11_API_KEY`.
5. Importar el esquema desde la URL pública `/openapi.json` o pegar el schema.
6. Probar endpoints como `/ranking`, `/institucion` y `/historico/{codigo_dane}`.

## 7. Nota metodológica

La API entrega datos de clasificación de planteles. No debe interpretarse el `Índice Total` como puntaje global individual de estudiantes.
