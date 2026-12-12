# Metodología y trazabilidad

## 1. Insumos

- Precio inicial P0 = 11.320 COP/gal (CREG, referencia de 13 ciudades, vigente desde 01/12/2026, S01). `data/creg_prices.csv` incluye el anexo de precios. Su media simple se informa como control; no es ponderada por consumo.
- P1 = 16.000 COP/gal (escenario hipotético reportado en S02). Diferencia exacta: 4.680 COP. No se añade por separado otro impuesto o componente del precio final.
- La nota S02 menciona también incrementos mensuales aproximados que suman 4.650 COP. La diferencia de 30 COP se debe a ese redondeo: el simulador utiliza de manera consistente los precios extremos 11.320 y 16.000 COP, no la suma de cuotas aproximadas.
- w = 0,40 (Colfecar citado en S02): fracción del costo operativo base, no participación universal.
- β = 0,0123 puntos porcentuales por 1% de aumento, y efecto reportado de 0,53 pp a 18 meses, ambos citados en S04. No se cuenta con el modelo original de Corficolombiana.
- β alternativos = 0,22 y 0,30 pp por 1.000 COP (S02 los atribuye a BanRep/MHCP; no se obtuvo el informe primario, horizonte no confirmado). No son parámetros estimados por el proyecto.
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

El código se reconstruyó después de las publicaciones iniciales, a partir de sus cálculos y supuestos explícitos. No se dispone de un repositorio o cuaderno original que permita atribuir retrospectivamente las estimaciones a una ejecución previa. Se han ejecutado ahora las fórmulas y pruebas incluidas. No se han procesado microdatos GEIH ni una matriz insumo-producto en esta versión; no se ha estimado causalmente el impacto del ACPM. No se incluyen otras simulaciones tributarias/pensionales discutidas en conversaciones anteriores.
