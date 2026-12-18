# Auditoría de macros VBA

El XLSM contiene 14 hojas visibles y ningún evento VBA en ThisWorkbook o módulos de hoja. Existe un módulo estándar con dos procedimientos: `Cabeceradoc` y `Carga_SAP`. El código se extrajo estáticamente; no se ejecutó.

## Cabeceradoc

**Objetivo.** Completar la cabecera/glosa y claves de contabilización de la hoja activa.

**Entrada.** Valor H2, del cual obtiene los cuatro primeros caracteres usando una celda temporal al final de la hoja.

**Transformación.** Escribe `AJUSTE <SP>` en I2. Para SP01 coloca 14 en J2 y 40 desde J3; para cualquier otro valor coloca 04 y 50. Extiende la clave de posición hasta la última fila.

**Salida.** Columnas I/J de la hoja activa.

**Riesgos.** El `Else` trata todos los valores distintos de SP01 igual; no valida que sean SP02/SB99. Usa selección/celdas temporales y depende de la hoja activa. La glosa derivada no cubre todas las cabeceras descritas por MAN-390.

**Equivalente Python propuesto.** Función pura que reciba serie/motivo y filas, use una matriz de reglas versionada y rechace combinaciones no confirmadas. La V1 valida claves existentes; no genera productivamente la cabecera.

## Carga_SAP

**Objetivo.** Importar un Registro de Ventas ya generado y registrar/cruzar un número de documento SAP. No contabiliza en SAP.

**Entradas.** Hoja activa SP01/SP02/SB99, número SAP digitado y un archivo seleccionado por el usuario.

**Transformaciones principales.**

- Prefijo numérico 87 para SP01, 88 para SP02 y 14 para SB99.
- Ordena el archivo de RV y deriva los últimos 10 caracteres de DOCUMENTO_AUT.
- Mapea columnas E:F→C:D, A→G, D→I, C→J, G:H→K:L, I→N, J→P, K→R y L→T.
- Completa documento SAP, serie, correlativo y banderas `NO`.
- Determina tipo de identificación 6 si el documento tiene 11 caracteres; en otro caso 1.
- Crea filas CRUCE según `Doc. Emitido` y marca `ANULADO` cuando el correlativo no aparece en el RV importado.

**Salidas.** Hojas `RV <serie>` y `CRUCE <serie>`.

**Riesgos.**

- Validación del documento SAP basada en comparación numérica y longitud implícita.
- Dependencia de libro/hoja activa y posiciones fijas.
- El archivo elegido no valida cabeceras antes de copiar.
- `ANULADO` se infiere por ausencia en el RV, aunque la anulación real requiere aprobación y FB08.
- Para menos de tres SP el manual ordena copiado manual, comportamiento que la macro no modela explícitamente.
- No hay transacción, rollback ni historial ante una falla parcial.

**Equivalente Python.** Parser de 12 columnas, mapeo explícito, claves por serie, confirmación SAP como entidad única, cruce idempotente, estado `no conciliado` en lugar de anulación automática y auditoría completa.

## Hojas del XLSM

- SP01: 118 filas de datos, 27 columnas, 123 fórmulas.
- CRUCE SP01: 2,069 filas; RV SP01: 2,077; RV ctas SP01: 6.
- SP02: 10; CRUCE SP02: 4; RV SP02: 7; RV ctas SP02: 1.
- SB99: 27; CRUCE SB99: 3,838; RV SB99: 3,842; RV ctas SB99: 10.
- STATUS: 20 filas; ANULADOS: 18.

El libro declara dimensiones cercanas al límite de Excel en algunas hojas por formato residual, aunque las celdas pobladas son las indicadas. Un parser debe usar celdas reales, no `max_row` sin control.
