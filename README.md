# ACPM Colombia | simulador de impacto económico

**Versión 1.0.0 · Corte documental: 10 de diciembre de 2026**

Reconstrucción reproducible de los cálculos discutidos sobre un aumento hipotético del diésel de $11.320 a $16.000 COP/galón. Se incluye análisis del costo de transporte de carga, eficiencia energética, inflación, hogares, incidencia logística y sensibilidad regional. Es una herramienta de análisis de escenarios, **no una predicción oficial ni un modelo econométrico estimado**.

El precio base es el promedio de referencia publicado por la CREG para 13 ciudades. El precio final es un escenario difundido en prensa, no una tarifa aprobada; el Gobierno anunció retirar el desmonte del subsidio del proyecto el 9 de diciembre. El 40% de participación del combustible es una estimación gremial de Colfecar, no un resultado propio del ICTC.

## Ejecutar

Requiere Python 3.10+ (validado localmente con 3.14.2; CI configurada para 3.10 y 3.13). El núcleo usa solo la biblioteca estándar, funciona sin internet y no necesita credenciales ni servicios de IA.

```bash
python -m unittest discover -s tests -v
python -m acpm
# escenarios alternativos: copiar config/base.json y modificar los supuestos
python -m acpm --config config/base.json --out outputs
```

Para regenerar las visualizaciones (opcional):

```bash
python -m pip install -r requirements-viz.txt
python charts.py
# para resultados de un escenario propio:
python charts.py --out ruta/a/resultados --budget 2000000
```

En Windows puede utilizar `py -3` en lugar de `python`. Ejecutar desde la raíz del proyecto. En VS Code basta abrir la carpeta y seleccionar el intérprete.

La simulación puede ejecutarse sin conexión, API ni servicios externos. Copie `config/base.json`, cambie los supuestos y use `--config` y `--out` para conservar intacto el escenario base. Las gráficas son opcionales y requieren `matplotlib`.

### Actualizar datos oficiales

Para ejecutar **toda la captura y auditoría** en un solo paso, con fuentes oficiales y archivos locales verificables:

```bash
python -m pip install -r requirements-data.txt
python -m acpm.full --root mi_analisis
python -m acpm.full --root mi_analisis --offline
```

La primera orden descarga CREG, ponderadores IPC e ICTC, metadatos y MIP, hogares ENPH, anexos de gasto, dos correlativas y los otros 15 ZIP del catálogo ENPH; después genera `mi_analisis/results` y `full_report.json`. Esta modalidad descarga varios cientos de MB de microdatos públicos. La segunda repite la extracción, el cálculo y la auditoría desde la captura local. El precio objetivo y demás supuestos vienen de `config/base.json`; `--config` permite usar otra configuración. Esta ejecución integral **no convierte** el escenario en una estimación causal: el reporte conserva `acpm_specific_empirical_impact_identified: false`.

```bash
python -m pip install -r requirements-data.txt
python -m acpm --refresh --source-average --out mi_escenario
python charts.py --out mi_escenario
```

`--refresh` consulta el índice oficial CREG y las páginas DANE configuradas en `acpm/sources.py` y requiere conexión a internet. Elige la tabla CREG con la fecha de vigencia más reciente que contenga las 13 ciudades esperadas; una tabla nueva con formato incompatible detiene la actualización. Guarda los HTML, el XLSX de ponderaciones ICTC, los CSV derivados y `source_manifest.json` en `mi_escenario/inputs`; comprueba las tablas antes de reemplazar archivos y verifica sus hashes al ejecutar el modelo. `--source-average` toma como precio base el promedio simple CREG redondeado al peso. El precio objetivo y los demás supuestos siguen en `config/base.json`; use `--config` para cambiarlos. `--creg-url` permite fijar una circular concreta para reproducir un período histórico. La página DANE de IPC utilizada contiene ponderaciones metodológicas de 2019, no una encuesta de gasto actualizada automáticamente. El peso ICTC de **combustibles** incluye ACPM, gasolina y gas natural; sirve de contraste, pero no reemplaza directamente la participación exclusiva de diésel.

Cada ejecución crea `evidence.json`, que clasifica los insumos como referencia oficial, estimación secundaria o supuesto; y `assumption_sensitivity.csv`, que muestra cómo cambian los resultados al variar la participación de combustible y usar los distintos coeficientes y escenarios declarados. Las participaciones adicionales están en `config/base.json`. Estos rangos no son probabilidades ni intervalos de confianza.

La tabla de sensibilidad también incluye como **contexto histórico separado** el comunicado de Hacienda de 2024 sobre un ajuste de $1.904 y un impacto estimado de 0,3 pp. No se agrega al resultado base ni valida los coeficientes citados para 2026.

Para auditar la disponibilidad de las fuentes necesarias para una ampliación empírica: `python -m acpm.empirical --out mi_escenario/empirical`. Descarga metadatos y catálogo de archivos ENPH y el anexo MIP 2021; registra hashes y comprueba identificador, año y hojas. Puede repetir los controles sin conexión con `python -m acpm.empirical --verify --out mi_escenario/empirical`. `enph_files.json` enumera los ZIP públicos. `mip_exposure.csv` calcula, para las actividades del anexo, la participación contable de productos de refinación y transporte terrestre respecto de su producción; **no es un impacto del ACPM ni de inflación**. El informe `empirical_readiness.json` mantiene `model_use: not_enabled`: todavía no se procesan los microdatos de gasto ni se construye la concordancia CPC–COICOP.

Como ejercicio separado de la MIP, `python -m acpm.mip --input mi_escenario/empirical/mip_2021.xlsx --out mi_escenario/mip --refinery-shock-pct 10` propaga un aumento **hipotético del precio de todos los productos del sector 33**, con traslado completo de costos. Verifica los 68 códigos, las columnas de insumos y la convergencia. El resultado no equivale a subir 10% el ACPM: el sector incluye otros productos refinados y el supuesto del shock debe ser elegido y defendido por el usuario. No se suma a las sensibilidades de IPC de prensa.

También puede explorar una participación explícita del diésel con `--diesel-price-shock-pct 41.34 --diesel-share-of-sector 0.25` en lugar de `--refinery-shock-pct`. El segundo valor **no se obtiene automáticamente** del anexo MIP: 0,25 es solo un ejemplo de entrada. El modelo aplica un shock sectorial de `41,34 × 0,25 = 10,335%` y propaga ese escenario. Esta parametrización permite mostrar cuánto depende la conclusión de un dato aún no identificado.

El canal fiscal se calcula por separado con `python -m acpm.fiscal --base-reference-cop REFERENCIA_BASE --target-reference-cop REFERENCIA_ESCENARIO --parity-cop PARIDAD --baseline-gallons GALONES_BASE --target-gallons GALONES_ESCENARIO --out mi_escenario/fiscal`. Los tres precios deben referirse al **mismo componente de precio de referencia FEPC**, período y población elegible. Los $11.320 y $16.000 del escenario principal son precios de venta al público y no sirven directamente para esta identidad. El archivo resultante compara obligaciones brutas FEPC; `net_fiscal_saving_cop` queda vacío porque requiere impuestos, pagos y transferencias consolidados. No mezcle saldos acumulados de Ecopetrol con flujos FEPC.

El resumen histórico de hogares se obtiene con `python -m acpm.enph --out mi_escenario/enph`; puede comprobarse sin conexión con `python -m acpm.enph --verify --out mi_escenario/enph`. Procesa el ZIP público de viviendas y hogares ENPH, pondera `GTUG` con `FEX_C` y entrega media y cuantiles de gasto mensual, además de medias y medianas por región, para 2016–2017. El cálculo base cubrió 87.201 unidades de gasto y produjo una media de $1.909.139, consistente con el [promedio oficial aproximado de $1,909 millones](https://www.dane.gov.co/files/investigaciones/boletines/enph/boletin-enph-2017.pdf). Son pesos del período de encuesta; no se usan automáticamente como gastos de 2026 ni como efectos del diésel. Los resultados regionales son descriptivos y no incluyen errores muestrales.

Para usar participaciones de gasto observadas en lugar de los ponderadores IPC de 2019 como canastas históricas adicionales, descargue los [anexos nacional y regional ENPH de DANE](https://www.dane.gov.co/index.php/estadisticas-por-tema/pobreza-y-condiciones-de-vida/encuesta-nacional-de-presupuestos-de-los-hogares-enph):

```bash
python -m acpm.enph_annex --out mi_escenario/enph_annex
python -m acpm.enph_annex --verify --out mi_escenario/enph_annex
python -m acpm --enph-annex mi_escenario/enph_annex --out mi_escenario/con_enph
python -m acpm.audit --out mi_escenario/con_enph --enph-annex mi_escenario/enph_annex
```

El Cuadro 14 aporta diez áreas, incluido el total nacional. Registra, por ejemplo, 16,94% de alimentos y 8,61% de transporte a escala nacional, y 31,93% y 7,51% en centros poblados y rural disperso. La ejecución comprueba que los porcentajes coincidan con los montos publicados y guarda hashes de los XLS. Los shocks de precios siguen siendo supuestos; las categorías agregadas no permiten estimar por sí mismas el efecto causal del ACPM ni sustituir el presupuesto histórico por uno actual.

Las [correlativas CCIF–IPC–ENPH y ENPH–CPC de DANE](https://www.dane.gov.co/index.php/sistema-estadistico-nacional-sen/normas-y-estandares/nomenclaturas-y-clasificaciones/tablas-correlativas) se capturan con `python -m acpm.enph_crosswalk --out mi_escenario/enph_crosswalk` y se verifican sin conexión con `--verify`. El CSV distingue 975 artículos ENPH con código IPC unívoco, ocho que requieren revisión y 84 adicionales cuya división ENPH consta en la segunda tabla sin correspondencia IPC directa. Un artículo tiene dos códigos IPC candidatos; no se asigna arbitrariamente. Las correlativas clasifican artículos, pero no contienen montos de gasto ni coeficientes de transmisión del diésel.

`acpm.enph_microdata` audita las llaves `DIRECTORIO` y la cobertura de códigos de nueve archivos con artículos: 7.289.447 registros, todos enlazados con hogares. La segunda correlativa recupera la división de 393.228 registros sin código IPC en la primera; 525 códigos `inv##` son inversiones excluidas del gasto por el DDI. Quedan 69 registros con código sin resolver y 182.738 filas sin código en el campo examinado. Además, el módulo captura los seis archivos de apoyo restantes y verifica sus llaves, sin contarlos como compras adicionales. Junto con el ZIP de hogares, cubre los 16 archivos públicos del catálogo. Conserva XML, ZIP y hashes. **No suma montos**: faltan tratamiento de formas de adquisición, períodos de referencia y conciliación por artículo contra los tabulados DANE para construir gasto mensual por hogar.

`acpm.enph_incidence` ofrece un escenario distributivo adicional: toma el gasto corriente mensual `GCUG` observado de cada hogar y aplica las participaciones **agregadas de su región** del Cuadro 14, junto con los shocks hipotéticos de `config/base.json`. Antes de calcular, exige que la suma ponderada de hogares y gasto reproduzca los totales publicados para las siete regiones y el país. En la captura comprobada, el promedio ponderado del costo extra fue $23.492/mes en el escenario moderado y $43.947/mes en el adverso, expresados en pesos del presupuesto ENPH 2016–2017. Son escenarios con asignación ecológica regional; **no son canastas individuales observadas ni predicciones para 2026**. La ejecución completa guarda `enph_incidence/enph_incidence.json` y audita su reproducción.

Una ejecución ya descargada se puede repetir sin conexión: `python -m acpm --data mi_escenario/inputs --source-average --out otra_salida`. El manifiesto permite verificar que los archivos de entrada sean idénticos. Una nueva consulta puede cambiar la fecha de descarga o el contenido de las páginas.

Antes de difundir resultados, `python -m acpm.audit --out mi_escenario --data mi_escenario/inputs` comprueba hashes, clasificación de evidencia y sensibilidad. Si se descargaron las fuentes ampliadas, agregue `--empirical mi_escenario/empirical --enph mi_escenario/enph`, `--enph-crosswalk mi_escenario/enph_crosswalk` y, si se usó en el modelo, `--enph-annex mi_escenario/enph_annex`. El reporte distingue una ejecución reproducible de una estimación empírica específica del ACPM: esta última permanece sin identificar con las fuentes actuales.

La opción `--require-empirical` hace fallar la auditoría si se pretende tratar el resultado como impacto empírico específico del ACPM. Esto impide que una automatización de publicación confunda una simulación válida con evidencia causal completa.

## Resultados base reproducibles

| Indicador | Resultado | Naturaleza |
|---|---:|---|
| Aumento del ACPM | 41,34% | Cálculo sobre escenario |
| Costo operativo de carga | +16,54% | Supuesto: combustible 40%, demás costos constantes |
| Costo operativo con 10% menos galones | +10,88% | Simulación, mismo trabajo de transporte |
| Reducción de galones para neutralizar alza | 29,25% | Simulación; excluye costos de modernización |
| IPC, coeficiente Corficolombiana aplicado | +0,509 pp | Extrapolación lineal externa |
| IPC, coeficientes citados en prensa | +1,030 a +1,404 pp | Extrapolación lineal alternativa |
| Hogar con $2 millones, rango macro redondeado | $10.000–$28.000/mes | Traducción del efecto agregado, no estimación individual |
| Hogar expuesto, moderado | $38.500/mes | Canasta hipotética: +1,925% |
| Hogar expuesto, adverso | $71.000/mes | Canasta hipotética: +3,55% |

Los $462.000 y $852.000 anuales son anualizaciones a efecto pleno, no costos efectivamente incurridos en los primeros 12 meses. El resultado reportado de Corficolombiana de 0,53 pp en 18 meses para cierre de brecha se conserva por separado: no es el cálculo de 0,509 pp para este precio ni debe combinarse como intervalo de confianza con otros coeficientes.

## Contenido

- `acpm/`: funciones económicas y CLI.
- `config/base.json`: parámetros editables (tasas en fracción salvo coeficientes explícitos).
- `data/`: precios CREG y ponderadores DANE transcritos, registro de fuentes y limitaciones.
- `outputs/`: resultados base CSV, JSON, gráficas PNG y registro de pruebas locales.
- `docs/methodology.md`: fórmulas, unidades y alcance. `docs/roadmap.md`: ruta para validación empírica.
- `tests/`: pruebas unitarias e integración reproducible.
- `.github/workflows/ci.yml`: integración continua propuesta; no ejecutada en GitHub.

## Interpretación responsable

No sumar el resultado de IPC agregado a los escenarios de canasta: son enfoques alternativos. No interpretar el rango de 38.500–71.000 como límite estadístico ni como costo de un hogar representativo. Los shocks por grupo de gasto no fueron calibrados con la MIP. La simulación de productividad mide galones por igual servicio de carga, no la viabilidad de renovar una flota. No se cuantifican aquí efectos de segunda ronda, emisiones, empleo, equilibrio fiscal neto ni beneficios de eliminar el FEPC. No se atribuyen motivaciones políticas.

**Alcance de la evidencia:** los precios CREG y ponderadores DANE se contrastaron con fuentes oficiales. La participación del combustible y los coeficientes de inflación proceden de declaraciones recogidas por prensa; no se dispone de las bases o modelos originales para validarlos. Se procesaron la MIP 2021 y el archivo general de hogares ENPH como diagnósticos separados, sin concordancia validada para estimar un efecto específico del diésel sobre hogares. Los escenarios de hogares y fletes son supuestos editables. Por tanto, la herramienta ofrece análisis comparables y trazables, pero no una medición causal, distributiva o fiscal integral de la política. Faltan desagregación de ACPM, unión validada de gastos por categoría, datos de flotas y fletes, trayectorias temporales y contabilidad fiscal y ambiental completa.

Fuentes primarias: [CREG, Circular 381/2026](https://gestornormativo.creg.gov.co/gestor/entorno/docs/originales/Circular_CREG_381_2026/), [DANE, ponderadores IPC](https://www.dane.gov.co/index.php/estadisticas-por-tema/precios-y-costos/indice-de-precios-al-consumidor-ipc/ipc-actualizacion-metodologica-2019/ipc-ponderadores). Fuentes secundarias: [El Colombiano, 7 dic. 2026](https://oom.elcolombiano.com/negocios/diesel-subida-precio-alimentos-canasta-familiar-colombia-transporte-GN44583162), [El Espectador, 9 dic. 2026](https://www.elespectador.com/economia/diesel-y-soat-lo-que-queda-del-rescate-fiscal-tras-el-reversazo-del-presidente/). Trazabilidad completa en `data/sources.csv` y `docs/methodology.md`.

## Publicación

Este paquete no se ha publicado en GitHub. Se deja sin licencia explícita para que el titular decida la licencia antes de publicar (MIT, Apache-2.0 u otra). Los datos de terceros conservan sus condiciones originales. Revisar fuentes y supuestos antes de difundir. La asistencia de IA se utilizó para reconstruir código, documentación y pruebas; no sustituye validación de datos ni revisión económica independiente.
