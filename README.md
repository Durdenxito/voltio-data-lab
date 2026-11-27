# Voltio · La energía en perspectiva

Solución de ingeniería de datos por lotes con Python, DuckDB y SQL. Extrae el catálogo energético actualizado de Our World in Data, valida los registros y publica un dashboard en GitHub Pages. No utiliza AWS, Airflow, Kafka, Luigi, Fabric ni dbt.

- Aplicación: https://durdenxito.github.io/voltio-data-lab/
- Repositorio: https://github.com/Durdenxito/voltio-data-lab
- [Artículo preparado para Dev.to](docs/article.md).

## Arquitectura

```mermaid
flowchart LR
  A[OWID: CSV actualizado] --> B[Bronze: origen y diccionarios]
  B --> C[DuckDB + SQL]
  C --> D[Silver: Parquet normalizado]
  D --> E[Validaciones]
  E --> F[Gold: JSON de indicadores]
  F --> G[Rama data: versión aprobada]
  G --> H[GitHub Pages: dashboard]
```

El proceso corre en los runners de Actions; DuckDB es un motor embebido y no necesita un servidor permanente. El navegador consulta los JSON publicados y dibuja las series. La rama `data` conserva los resultados fuera del runner. Los artefactos Bronze y reportes tienen una retención configurada de 30 días.

## Datos y reglas

Fuente: [catálogo actualizado de energía de OWID](https://github.com/owid/energy-data). Se descarga el CSV nuevo indicado por OWID, no su archivo histórico descontinuado. Se incluyen `codebook.csv` y `sources.csv`, con unidades, metodología y atribuciones de los proveedores originales. Las licencias y condiciones de cada proveedor deben consultarse en esas referencias.

Silver selecciona países o territorios con código de tres letras y observaciones desde 1990. Incluye generación eléctrica (TWh), participación renovable (%), energía por habitante (kWh/persona) e intensidad de carbono (g CO₂eq/kWh). La energía total y la electricidad son magnitudes diferentes; sus indicadores no se mezclan.

Se rechazan columnas ausentes, tipos numéricos inválidos, años fraccionarios, duplicados país-año, nombres vacíos, infinitos, métricas negativas y participaciones superiores al límite tolerado de 100,01 %. Los valores ausentes siguen siendo `null`: no se convierten en ceros ni se interpolan en los gráficos. El pipeline se reconstruye de forma determinista a partir de cada entrada; repetirlo no agrega filas duplicadas.

`manifest.json` registra URL, SHA-256, fecha de extracción UTC, versión del pipeline y DuckDB, conteos y huellas de los archivos publicados. `quality.json` conserva los controles y la ausencia de valores por indicador. El build verifica esas huellas antes de copiar los resultados al sitio.

## Ejecutar

Python 3.12 o superior:

```sh
python -m venv .venv
# Activar el entorno virtual según el sistema operativo.
pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m pipeline.run
python -m pipeline.build_site
python -m http.server 4200 --directory dist
```

Abrir http://localhost:4200. `pipeline.run --input archivo.csv` permite usar una copia local del origen; los diccionarios de procedencia se descargan del catálogo oficial. Los tests usan archivos temporales y no necesitan red.

## Automatizaciones y ubicación

| Archivo | Cuándo | Función |
| --- | --- | --- |
| [`.github/workflows/quality.yml`](.github/workflows/quality.yml) | Push a `main`, pull request o manual | Instala DuckDB y ejecuta las 12 pruebas del pipeline con entradas controladas. |
| [`.github/workflows/refresh-data.yml`](.github/workflows/refresh-data.yml) | Cambios del pipeline o web en `main`, manual y lunes 11:15 UTC | Prueba, descarga, transforma, valida, conserva Bronze y publica resultados en la rama `data`. Después llama al workflow de despliegue. |
| [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml) | Llamada desde actualización o manual | Lee la última rama `data`, verifica huellas, construye el dashboard y despliega el artefacto en el entorno `github-pages`. |
| [`pipeline/run.py`](pipeline/run.py) y [`pipeline/transform.sql`](pipeline/transform.sql) | `python -m pipeline.run` | Ingesta, tipado, transformación, controles y exportación. |
| [`scripts/publish_data.py`](scripts/publish_data.py) | Job `process` | Guarda archivos en la rama `data` mediante la API Git de GitHub, con `GITHUB_TOKEN`. No guarda secretos en archivos. |
| [`pipeline/build_site.py`](pipeline/build_site.py) | `python -m pipeline.build_site` | Verifica integridad y combina la web con los datos aprobados en `dist/`. |

Si un control falla, el workflow se detiene antes de actualizar la rama `data` o desplegar. La web conserva su versión anterior. Los cambios en `data` efectuados por el token del workflow no necesitan disparar otro workflow: la actualización invoca el despliegue explícitamente. Las ejecuciones de actualización y despliegue tienen grupos de concurrencia independientes.

## Estructura

```text
pipeline/       Python y SQL del procesamiento
scripts/        Persistencia de la rama data
tests/          Casos de calidad y reproducibilidad
web/            Dashboard sin dependencias de ejecución
docs/           Artículo y documentación
artifacts/      Bronze, Silver, Gold y reportes locales (ignorados)
dist/           Sitio construido (ignorado)
```

La rama `data` contiene `silver.parquet`, `gold.json`, `quality.json`, `manifest.json` y los diccionarios de origen. La rama `main` conserva el código. Los datos permanecen disponibles después de que termina el runner y se incorporan al artefacto de Pages.

## Verificación inicial

La extracción inicial procesó 19.494 filas y produjo 7.731 registros de 220 códigos de país o territorio entre 1990 y 2025, sin duplicados. Las ausencias registradas fueron 1.534 en generación, 1.575 en renovables, 161 en energía por habitante y 2.040 en intensidad de carbono. Estas cifras corresponden a esa extracción y pueden cambiar cuando OWID actualice el origen.

Las validaciones comprueban reglas técnicas y de rango; no certifican la exactitud de cada observación de origen. El dashboard muestra el año de observación y la fecha de extracción por separado.
