# Ingeniería inversa del proceso de ajustes SAP

## Conclusión

La actividad del consolidador no comienza en SAP. Comienza al recopilar ajustes y spools de varios analistas, reconciliarlos con el consolidado y convertir pares de Registro de Ventas y trama contable en cargas controladas. El portal debe mantener intactos los originales, automatizar controles repetibles y presentar excepciones. SAP sigue siendo un punto de ejecución y verificación humana hasta contar con permisos e integración aprobada.

## Fuentes analizadas

- GFAC-SOPF-MAN-390 Carga Asientos Contables y Registro de Ventas v2.
- GFAC-MAN-434 y los manuales complementarios 254, 255, 256, 289, 407, 408 y 409.
- Política de Ajustes de Facturación Postpago v1.
- Histórico 2026, con énfasis en agosto.
- Consolidado XLSM de agosto de 2026 y su VBA extraído estáticamente.
- Prototipos y análisis preliminares, usados solo como referencia derivada.

## Evidencia cuantitativa

- Histórico completo: 6,321 archivos y 466,925,064 bytes.
- Agosto: 510 archivos: 222 TXT, 168 CSV, 48 ZIP, 40 XLSX, 30 7z y 2 XLSM.
- Año: 2,853 TXT, 2,196 CSV, 593 ZIP, 355 7z, 306 XLSX y 16 XLSM.
- 208 grupos de duplicados exactos por SHA-256, equivalentes a 457 instancias. Un hash repetido no prueba por sí solo una duplicidad de negocio.
- Se observaron nombres de carpetas de analistas y variantes que no siguen un único prefijo; el descubrimiento no puede depender de `AJ`.

## Proceso AS-IS reconstruido

1. Crear/limpiar una copia mensual del consolidado.
2. Revisar STATUS y la última versión de Documentos Autorizados.
3. Copiar correlativos SP01/SP02 desde Registro_Resumen_NCND y SB99 desde Refacturaciones.
4. Ubicar mes, analista y ajuste en la unidad compartida.
5. Abrir Registro de Ventas y trama de asiento de cada ajuste.
6. Asignar un diferenciador de carga y decidir agrupación. Los ciclos se cargan individualmente.
7. Conciliar correlativos, importes, cuentas, claves, fechas, clases, textos y centros de beneficio.
8. Unir tramas compatibles, concentrar 14/04 y retirar la cabecera para SAP.
9. Ejecutar Z02RTPTR_0520 y verificar el juego de datos en SM35.
10. Obtener el documento SAP y ejecutar `Carga_SAP` para poblar CRUCE/RV.
11. Tratar cobranzas diferidas, anulaciones y controles mensuales.
12. Descargar reportes FB03/FBL5N, conciliar y producir Registro de Ventas.

## Proceso TO-BE V1

1. Periodo y raíz configurables (preferentemente UNC).
2. Escaneo incremental: tamaño, modificación, SHA-256, seguridad de comprimidos y ausencia del origen.
3. Agrupación conservadora por carpeta y evidencia; una asociación incierta se observa.
4. Parseo de Registro de Ventas (12 columnas, normalmente UTF-8 BOM) y trama (32 columnas, histórico Windows-1252).
5. Validaciones automáticas con evidencia por archivo/fila y regla versionada.
6. Bandeja centrada en errores, advertencias y verificaciones externas pendientes.
7. Preparación de cargas solo con lotes elegibles. Los ciclos no se agrupan.
8. Salida demo inequívoca; salida real bloqueada hasta validación técnica.
9. Confirmación SAP con documento, fecha, resultado, evidencia, usuario e idempotencia.
10. Consolidado y auditoría sin volver a abrir cada archivo.

## Inventario de entradas

| Entrada | Estructura observada | Uso |
| --- | --- | --- |
| SAP_Registro_de_Ventas.csv | 12 columnas | Correlativos, fechas, recibos, base, IGV y total |
| SAP_Trama_Carga_Asiento.csv | 32 columnas | Cabecera, claves, cuentas, montos y dimensiones SAP |
| SAP_Reporte_Ingresos.csv | 32 columnas en muestras | Recuperación/contraste de cuentas e importes |
| XLSX/XLSM | Estructuras variables | Planillas, autorizaciones y consolidación |
| TXT | Spools y mensajes | Evidencia y detalle operativo |
| ZIP/7z | Contenedores variables | Entrega de ajustes y spools |
| Documentos Autorizados | No incluido | Correlativos y monto autorizado; bloqueo externo |
| Reportes SAP | No incluidos como fuente verificable | Confirmación y conciliación final |

## Inventario de salidas

| Salida | Estado V1 |
| --- | --- |
| Resultados de validación y observaciones | Implementado |
| Agrupación/manifestación de carga | Implementado; demo marcada NO CARGAR SAP |
| Trama productiva SAP | Bloqueada hasta validación funcional/técnica |
| Confirmación SAP | Registro controlado, sin automatización de SAP |
| Consolidado CSV | Implementado |
| Registro de Ventas final | Pendiente de equivalencia completa y fuentes externas |

## Diccionario mínimo de datos

| Entidad | Campos principales |
| --- | --- |
| Periodo | año, mes, modo, raíz de lectura |
| Archivo | ruta relativa, nombre, extensión, tamaño, mtime, SHA-256, estado, duplicado físico y versiones observadas |
| Lote | periodo, analista, serie, carpeta, versión, estado, documentos, registros, importe |
| Regla | código, versión, categoría, criticidad, referencia fuente |
| Resultado | estado, esperado, obtenido, diferencia, evidencia, archivo, fila |
| Observación | lote, control, severidad, estado, responsable, resolución |
| Carga | código, lotes, estado, modo demo/real, totales, hash de salida |
| Confirmación | documento SAP, fecha, resultado, evidencia, usuario |
| Auditoría | actor, acción, entidad, fecha y detalle |

## Dependencias y bloqueos

- Ruta UNC y permisos de la cuenta Windows.
- Última versión de Documentos Autorizados y acceso OAC.
- Consultas Oracle, esquemas, credenciales y controles de solo lectura.
- Homologación de cuentas vigente.
- Prueba controlada del archivo SAP y definición de roles/autorizaciones.
- Evidencia real de reportes SAP para reconciliación mensual.

## Discrepancias documentales

- El contexto menciona Z:, mientras MAN-390 indica Y:. La ruta debe configurarse y no codificarse.
- MAN-390 3.1.10.21 menciona hoja `SB01`; por contexto parece `SP01`, pero requiere confirmación.
- MAN-390 3.1.6.31 describe claves 04/50 pero vuelve a decir “clave 40”; se conserva como duda.
- La asignación I6/I7/I8 depende del motivo, no solo de la serie; el manual muestra variantes que deben formalizarse antes de generar una trama productiva.
- El XLSM marca como `ANULADO` todo correlativo no hallado en el RV importado. Ausencia en ese archivo no demuestra una anulación aprobada.
