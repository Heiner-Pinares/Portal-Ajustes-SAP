# Matriz de reglas y validaciones

| Código | Regla | Resultado bloqueante | Fuente | Implementación V1 |
| --- | --- | --- | --- | --- |
| FILES_REQUIRED | Existen RV y trama | Sí | MAN-390 3.1.5.2 | Automática |
| RV_SCHEMA_12 | 12 columnas y ancho consistente | Sí | Histórico agosto + Carga_SAP | Automática |
| TRAMA_SCHEMA_32 | 32 columnas y ancho consistente | Sí | Histórico agosto + MAN-390 | Automática |
| TRAMA_NO_BLANKS | Valor o `/` en posiciones | Sí | MAN-390 3.1.6.49, 3.1.7.11 | Automática |
| RV_ROW_TOTAL | MONTO_IGV + MONTO_NO_IGV + IGV = TOTAL | Sí | MAN-390 3.1.6.9 | Automática; tolerancia 0.02 por redondeo histórico |
| TRAMA_KEY_BALANCE | 14=40; 04=50; 14=40-50 | Sí | MAN-390 3.1.6.12-13 | Automática |
| TRAMA_DOCUMENT_CLASS | Clase I6/I7/I8 | Sí | MAN-390 3.1.6.38 | Automática |
| RV_RECEIPT_PREFIX | Sin TP02/SP02 | Sí | MAN-390 3.1.10.18 | Automática |
| RV_DATES | Emisión en periodo; vencimiento >= emisión | Sí | MAN-390 3.1.10.18 | Automática |
| AUTHORIZED_DOCUMENTS | Correlativos y monto autorizados/OAC | Sí | MAN-390 3.1.4, 3.1.10.19-23 | Pendiente externo |
| ORACLE_VALIDATIONS | Consultas corporativas | Sí | Prompt/PENDIENTES.md | Pendiente externo |
| SAP_JOB_VERIFICATION | Z02RTPTR_0520 y SM35 finalizados | Sí | MAN-390 3.1.7 | Confirmación humana |

## Estados

- `Conforme`: control ejecutado y aceptado.
- `Advertencia`: requiere criterio, pero no prueba incumplimiento.
- `Error bloqueante`: impide salida real.
- `Pendiente`: no existe fuente o no se ejecutó; nunca equivale a conforme.
- `No aplica`: la regla se evaluó y no corresponde al caso.

## Reglas no convertidas todavía en automatismo productivo

- Clasificación completa de NO AFECTO y cobranzas diferidas: el manual lista cuentas pero advierte que existen más.
- Homologación de cuentas mexicanas: falta archivo vigente de equivalencias.
- Desagregación de cuentas 2105010033, 2105010057 y 2105010059: requiere confirmar columnas y fórmula exacta.
- Textos/cabeceras y clase de documento por motivo: existe evidencia parcial, no una tabla normativa cerrada.
- Agrupación: el manual describe ejemplos y criterio del analista; la única prohibición explícita es mezclar ciclos.

## Actividades automatizadas o simplificadas

- Navegación repetitiva de carpetas, inventario, hash y detección de versiones.
- Apertura individual de RV/trama para validar esquema, fechas, totales, claves, clases y vacíos.
- Identificación de duplicados físicos.
- Generación de observaciones con evidencia.
- Registro de totales y consolidado básico.
- Trazabilidad de preparación/confirmación.

La decisión de corregir, autorizar, agrupar casos no normados o confirmar SAP permanece humana.
