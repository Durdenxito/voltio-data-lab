---
title: "De un CSV a un observatorio de energía: DuckDB, SQL y GitHub Actions"
published: false
description: "Un pipeline por lotes con controles de calidad, datos persistidos y un dashboard público en GitHub Pages."
tags: dataengineering, python, sql, githubactions
---

## Introducción de la aplicación

Voltio es un observatorio de datos energéticos. Permite comparar países, elegir un año y explorar generación eléctrica, participación renovable, consumo de energía por habitante e intensidad de carbono. Perú aparece como país inicial y Chile como comparación. El usuario puede descargar el conjunto curado en Parquet o exportar la selección del gráfico como CSV.

El [repositorio público](https://github.com/Durdenxito/voltio-data-lab) incluye el pipeline, las consultas SQL, las pruebas y los workflows. El [dashboard se publica en GitHub Pages](https://durdenxito.github.io/voltio-data-lab/). El procesamiento ocurre antes del despliegue, dentro de GitHub Actions, y el navegador recibe resultados preparados.

## Propósito y herramientas utilizadas

El trabajo busca hacer trazable el recorrido entre una fuente pública y los indicadores de una pantalla. Para eso hay que conservar la entrada, definir qué registros se incluyen, comprobar los resultados y publicar una versión que se pueda identificar.

La herramienta principal es DuckDB, utilizada desde Python para ejecutar SQL y escribir Parquet. Su [documentación de Parquet](https://duckdb.org/docs/stable/data/parquet/overview) muestra cómo consultar y exportar este formato. Aquí el motor funciona dentro del proceso; no requiere mantener un servidor de base de datos.

Python descarga los archivos y organiza la ejecución. SQL selecciona y tipa los registros. `unittest` comprueba las reglas con pequeños archivos temporales. GitHub Actions ejecuta el procesamiento y el despliegue. La solución no usa AWS ni las herramientas de orquestación mencionadas en la consigna.

La fuente es el catálogo actualizado de [Our World in Data](https://github.com/owid/energy-data), junto con su diccionario y su archivo de proveedores. Esa referencia importa: OWID indica que el archivo histórico del repositorio dejó de actualizarse y que la medición de energía primaria cambió de metodología. El pipeline descarga el catálogo nuevo y conserva su procedencia.

## Desarrollo

La arquitectura separa tres capas. Bronze conserva el CSV original y los diccionarios. Silver contiene los datos normalizados en Parquet. Gold proporciona un JSON con indicadores y series para la aplicación. El procesamiento se ejecuta por lotes, semanalmente o a petición del usuario.

La ingesta registra una huella SHA-256 y la fecha UTC de extracción. Esos campos permiten identificar qué entrada produjo una publicación. También se guardan la versión del pipeline, la versión de DuckDB y las huellas de los archivos de salida en `manifest.json`.

La consulta `pipeline/transform.sql` conserva observaciones desde 1990 con códigos de país o territorio de tres letras. Selecciona cuatro indicadores y convierte sus tipos. Las unidades permanecen separadas: generación en TWh, renovables en porcentaje, energía por habitante en kWh por persona e intensidad de carbono en gramos de CO₂ equivalente por kWh.

Antes de exportar se comprueban columnas requeridas, valores numéricos, años enteros, nombres de país y unicidad por código y año. Se rechazan infinitos, importes negativos en estas métricas y porcentajes renovables fuera del rango admitido. Los agregados regionales quedan fuera de la selección de países; esa reducción es una regla de selección documentada, no una pérdida silenciosa.

Un detalle importante está en los valores ausentes. Si no existe una observación, se conserva como `null`. Un cero significa que la fuente proporciona un valor cero. El gráfico corta la línea en los huecos y no inventa observaciones intermedias. La ficha de procedencia muestra cuántas ausencias tiene cada indicador en el conjunto completo.

La primera ejecución procesó 19.494 filas de origen y obtuvo 7.731 registros, con 220 códigos y años entre 1990 y 2025. No se encontraron duplicados por país y año. La generación tenía 1.534 valores ausentes; renovables, 1.575; energía por habitante, 161; e intensidad de carbono, 2.040. Esos conteos describen la extracción inicial y cambiarán si la fuente cambia.

Las doce pruebas automatizadas cubren salida válida, lectura del Parquet, diferencia entre cero y ausencia, duplicados, columnas faltantes, texto no numérico, negativos e infinitos, porcentajes fuera de rango, años fraccionarios, exclusión de agregados, resultado vacío, reproducibilidad de Gold e integridad del artefacto. La última prueba altera una huella y espera que el build se detenga.

Para ejecutar el flujo:

```sh
pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m pipeline.run
python -m pipeline.build_site
python -m http.server 4200 --directory dist
```

La persistencia se resuelve con una rama `data` del repositorio. El runner es temporal, pero los archivos aprobados quedan versionados fuera de él. El publicador crea una versión con los archivos procesados y actualiza la referencia sin forzarla. Los registros no se añaden indiscriminadamente: cada ejecución reconstruye la selección completa y comprueba su unicidad.

Los workflows separan las responsabilidades. `quality.yml` ejecuta las pruebas con fixtures. `refresh-data.yml` descarga, transforma y valida, conserva los archivos Bronze como artefactos durante treinta días y actualiza la rama `data`. Después llama a `deploy.yml`, que verifica las huellas y publica la interfaz y los datos en Pages. Los secretos de escritura provienen de `GITHUB_TOKEN` y no se incorporan al código.

La página es estática: HTML, CSS, JavaScript y gráficos SVG. GitHub Pages admite ese tipo de alojamiento, según su [documentación](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages). No se ejecuta Python dentro de Pages. Si falla la descarga, una validación o la integridad del artefacto, no se publica una nueva versión; la última web desplegada permanece disponible.

## Conclusiones

El resultado es un proceso que conecta la fuente con la pantalla mediante archivos identificables y controles repetibles. DuckDB permite mantener las transformaciones en SQL y producir Parquet sin añadir un servicio de base de datos. La rama de datos conserva los resultados y Actions coordina la actualización y la publicación.

La calidad técnica tiene un alcance concreto. Los controles detectan tipos inválidos, duplicados y valores imposibles según las reglas declaradas; no pueden certificar cada cifra del proveedor. Por eso Voltio conserva las unidades, la fecha de extracción, los huecos y las referencias de origen. Esos datos permiten interpretar una comparación y revisar cómo llegó a publicarse.
