# Metodología y trazabilidad

## 1. Insumos

- Precio inicial P0 = 11.320 COP/gal (CREG, referencia de 13 ciudades, vigente desde 01/12/2026, S01). `data/creg_prices.csv` incluye el anexo de precios. Su media simple se informa como control; no es ponderada por consumo.
- P1 = 16.000 COP/gal (escenario hipotético reportado en S02). Diferencia exacta: 4.680 COP. No se añade por separado otro impuesto o componente del precio final.
- La nota S02 menciona también incrementos mensuales aproximados que suman 4.650 COP. La diferencia de 30 COP se debe a ese redondeo: el simulador utiliza de manera consistente los precios extremos 11.320 y 16.000 COP, no la suma de cuotas aproximadas.
- w = 0,40 (Colfecar citado en S02): fracción del costo operativo base, no participación universal.
- β = 0,0123 puntos porcentuales por 1% de aumento, y efecto reportado de 0,53 pp a 18 meses, ambos citados en S04. No se cuenta con el modelo original de Corficolombiana.
- β alternativos = 0,22 y 0,30 pp por 1.000 COP (S02 los atribuye a BanRep/MHCP; no se obtuvo el informe primario, horizonte no confirmado). No son parámetros estimados por el proyecto.
- Un comunicado oficial MHCP de agosto de 2024 (S08) estimó 0,3 pp de inflación para un ajuste de 1.904 COP/galón. Su razón simple equivale a aproximadamente 0,158 pp por 1.000 COP; se incluye solo como contexto histórico separado en la tabla de sensibilidades. Otra medida, fecha y horizonte impiden usarla como validación o cota estadística del escenario 2026.
- Ponderadores de alimentos y transporte del DANE (S03); el resto = 1 menos las dos participaciones. Base metodológica IPC 2019. No representan gastos de cada hogar en diciembre de 2026.

## 2. Costos, fletes y eficiencia

Variación del precio: `r = P1/P0 - 1`.

Con igual carga, recorrido y producción efectiva, manteniendo los demás costos constantes:

`C1/C0 - 1 = w * ((P1/P0)*(1-e) - 1)`

`e` es la reducción fraccional de galones requeridos para el mismo servicio. Para 10% menos galones resulta +10,88% de costo total (no incluye inversión, financiamiento ni cambio de mantenimiento). La reducción para neutralizar un alza es `max(0, 1-P0/P1)` = 29,25%. No confundir eficiencia 29,25% menos galones con aumento de km/galón, que sería 41,34% para el mismo servicio.

El modelo de flete de primer orden usa `variación costo operativo * participación logística del precio final * proporción trasladada`. Supone que el flete cambia en la proporción del costo operativo multiplicada por traslado y que la participación logística base es conocida. Los valores de 5–30% y traslado 25–100% son supuestos, no participaciones observadas de alimentos. No modela múltiples rondas de proveedores; evita contabilizar el mismo efecto dos veces.

Ejemplo de modernización (supuestos editables): 500 galones/mes, 100.000 tonelada-km/mes, 10% menos galones, inversión $20 millones, costo extra de mantenimiento cero. A P1, ahorro bruto vs no modernizar de $800.000/mes, recuperación simple 25 meses. No es estimación de CAPEX real, TIR ni recomendación de compra; no incluye costo del capital, depreciación, demanda, impuestos ni restricciones técnicas. Indicador de servicio: galones por 1.000 tonelada-km, de 5 a 4,5. La modernización puede ser viable para unos operadores y no para otros.

## 3. Inflación: dos sensibilidades externas independientes

- `impacto_corfi_pp = 100*r*0.0123`.
- `impacto_prensa_pp = (P1-P0)/1000 * [0.22,0.30]`.

No son elasticidades propias ni resultados de regresión. Extrapolar una relación lineal a shocks grandes puede ser inadecuado. No se conocen intervalos estadísticos, rezagos comparables ni todos los controles del modelo original. No sumarlos. El dato reportado 0,53 pp en 18 meses corresponde al cierre de brecha considerado por el analista; se registra separado de la aplicación del coeficiente al escenario. Un punto porcentual de IPC adicional no es una tasa recurrente de inflación mensual.

## 4. Hogares

Traducción macro aproximada: `B * pp/100`, donde B es gasto mensual, no salario. Así se obtienen $10.000–$28.000 con 0,5–1,4 pp redondeados y B=$2 millones; es un nivel adicional de gasto a efecto pleno, no un IPC individual ni una garantía. La relación de primer orden aproxima el efecto incremental frente al contrafactual sin shock.

Canasta fija: `ΔB = B * sum(w_i * s_i)`; `s_i` es cambio de precio atribuible al escenario en la categoría i. El hogar expuesto usa 30% alimentos, 15% transporte y 55% otros. Moderado: +3%, +5%, +0,5%; adverso: +5%, +10%, +1% respectivamente. Son supuestos de estrés, no derivados ni validados por la MIP. Ejemplo de descomposición: 600.000*0,03 + 300.000*0,05 + 1.100.000*0,005 = 38.500. Los escenarios no son probabilidades ni un límite superior; no se suman al cálculo macro. La multiplicación por 12 supone efecto pleno durante todo un año.

Se repite el ejercicio con los ponderadores publicados del IPC por grupo económico. La comparación con igual presupuesto facilita aislar la composición del gasto, pero no indica cuánto gasta realmente cada grupo ni el impacto distributivo como proporción de su ingreso disponible. Tampoco añade consumo directo de diésel, ya que podría estar contabilizado en transporte. No se modela sustitución de consumo ni ingresos compensatorios.

## 5. Calidad y reproducibilidad

Entradas fijas, sin muestreo ni aleatoriedad. Se guardan hashes SHA-256 de la configuración y dos CSV de entrada; los resultados no dependen de fecha de ejecución. Se incluyen pruebas de casos base, identidad, límites, validación y repetibilidad. Los CSV tienen punto decimal, moneda COP nominal; los porcentajes de salida se expresan en escala 0–100 y el IPC en puntos porcentuales. Las pruebas validan la implementación matemática, no los supuestos empíricos.

## 6. Alcance histórico

El código se reconstruyó después de las publicaciones iniciales, a partir de sus cálculos y supuestos explícitos. No se dispone de un repositorio o cuaderno original que permita atribuir retrospectivamente las estimaciones a una ejecución previa. Se han ejecutado ahora las fórmulas y pruebas incluidas. Se procesaron la MIP 2021 y el archivo de hogares ENPH 2016–2017 como diagnósticos separados; no se ha estimado causalmente el impacto del ACPM ni se han procesado microdatos GEIH. No se incluyen otras simulaciones tributarias/pensionales discutidas en conversaciones anteriores.

## 7. Canal fiscal y límites de identificación

Una subida del precio interno puede reducir la obligación futura del FEPC por galón si el precio internacional de paridad permanece por encima del precio interno. El ahorro bruto dependería de galones elegibles, brecha de compensación por período, trayectoria de precios y respuesta de demanda. El saldo por cobrar reportado por Ecopetrol (S10) es un stock; el déficit o balance proyectado del FEPC en el MFMP 2026 (S09) es un flujo o proyección con otro perímetro. No se suman ni se interpretan como ahorro neto del escenario de $16.000. Una evaluación fiscal completa requeriría además pagos, impuestos, dividendos, importaciones y compensaciones entre Nación y Ecopetrol. El proyecto registra este posible beneficio, pero no publica una cifra neta no identificada.

`acpm.fiscal` implementa la identidad por período `obligación bruta = max(0, paridad − precio interno de referencia) × galones elegibles`, aplicada por separado al contrafactual base y al escenario. La identidad FEPC usa precios de referencia, no el precio de venta al público de las tablas CREG. La diferencia compara obligaciones brutas condicionales, no saldos de deuda ni ahorro fiscal neto. Los precios de paridad y galones deben suministrarse con la misma cobertura temporal y poblacional; no se insertan cifras oficiales de otro período como sustitutos.

## 8. Anexos ENPH de gasto corriente

La opción `--enph-annex` añade canastas históricas de alimentos y transporte del Cuadro 14 de los anexos nacional y regional ENPH 2016–2017. `acpm.enph_annex` conserva ambos XLS, registra sus SHA-256 y comprueba que cada porcentaje publicado coincida con el cociente entre gasto de la división y gasto total, con tolerancia de 0,02 puntos por redondeo. La ejecución también incorpora el hash del CSV derivado y la auditoría exige el anexo si se usó. Son participaciones agregadas de gasto corriente, diferentes de los ponderadores metodológicos IPC y de la composición individual de los hogares. Los cambios de precio de alimentos y transporte continúan siendo supuestos del escenario.
Las correlativas oficiales CCIF–IPC–ENPH y ENPH–CPC se verifican por hash y se exportan con estado por artículo. Una correspondencia múltiple o un código IPC incompleto queda como `review_required`; un artículo presente solo en ENPH–CPC queda como `enph_division_only`, sin inventarle código IPC. Las correspondencias no estiman el gasto ni la transmisión de precios.

`acpm.enph_microdata` lee en flujo nueve ZIP de artículos ENPH y seis archivos de apoyo, además del ZIP de hogares. Cuenta registros, hogares enlazados por `DIRECTORIO` y códigos de artículo con correspondencia unívoca, solo división ENPH, en revisión, ausente o sin diligenciar. Los códigos `inv##` del archivo de gastos menos frecuentes se cuentan por separado como inversiones porque el diccionario DDI indica que no forman parte del gasto COICOP. Antes valida 14 definiciones de artículo, valor y frecuencia y esa exclusión. Los archivos de apoyo se inventarían sin agregar sus montos para evitar doble conteo. La auditoría comprueba que XML, ZIP y correlativas sean idénticos a los guardados mediante SHA-256. La lectura estructural no mensualiza, deduplica gastos, aplica factores de expansión a importes ni calcula efectos distributivos; sus contadores tampoco son participaciones ponderadas de gasto.

## 9. Escenario distributivo histórico ENPH

El módulo `acpm.enph_incidence` usa `GCUG`, gasto corriente mensual de la unidad de gasto, y `FEX_C`. Para cada región, verifica que `ΣFEX_C/1000` y `Σ(GCUG × FEX_C)/10⁶` coincidan con hogares y gasto corriente del Cuadro 14. La conciliación también se exige a escala nacional. Luego asigna a cada hogar las participaciones regionales publicadas de alimentos, transporte y resto, y calcula `GCUG × Σ(participación regional × shock hipotético del grupo)`. Reporta media y cuantiles ponderados del costo extra por escenario y región. El presupuesto sí proviene de cada hogar; la composición del gasto se asigna por región. No se interpreta como heterogeneidad individual real ni como incidencia causal del ACPM.
