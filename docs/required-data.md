# Datos necesarios para estimar un efecto empírico del ACPM

El simulador actual no identifica un efecto causal. Estos son los conjuntos y controles mínimos para habilitar una evaluación empírica sin reemplazar datos ausentes por supuestos silenciosos.

| Canal | Entrada requerida | Control de aceptación |
|---|---|---|
| Producción | Valor de ACPM separado de gasolina, coque, otros refinados e importaciones en el sector 33, por año y valoración | Participación entre 0 y 1, denominador conciliado con MIP del mismo año |
| Costos de carga | Galones, tonelada-km, tipo de vehículo, rutas, ocupación y costos no combustibles | Muestra y unidades declaradas; comparación con ICTC sin equiparar «combustibles» a ACPM |
| Hogares | Gastos ENPH por artículo clasificados en COICOP, llave de unidad de gasto, período de referencia y factor `FEX_C` | Gasto mensual agregado reproduce tabulados DANE dentro de tolerancia y sin duplicar artículos; el diagnóstico actual verifica llaves de tres archivos y señala códigos sin correspondencia |
| Precios | Serie mensual de ACPM, IPC por división, tipo de cambio, petróleo, salarios y otros controles | Períodos alineados, rezagos documentados, pruebas fuera de muestra y sensibilidad |
| Coeficientes externos | Documento original, especificación, muestra, horizonte e incertidumbre | Reproducir coeficiente y distinguirlo de extrapolación de prensa |
| FEPC | Precio de paridad y precio interno **de referencia** comparables, galones elegibles, compensación causada, pagos y transferencias por mes; impuestos y dividendos | Conciliación de Nación y Ecopetrol, sin usar precio al público CREG en lugar de referencia ni sumar saldos a flujos |

`python -m acpm.audit --out outputs --require-empirical` falla mientras falte esta conciliación. El fallo es deliberado: un escenario reproducible y una estimación empírica identificada tienen estándares distintos.
