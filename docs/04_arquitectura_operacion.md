# Arquitectura y operación

## Componentes

- Django Templates y CSS local, sin CDN.
- Servicios de dominio en `portal/services`: archivos, sincronización, validación y auditoría.
- SQLite en desarrollo/demo. Configuración preparada para Oracle mediante variables, pero sin esquemas inventados.
- Waitress para Windows; WSGI separado de `runserver`.
- SHA-256, Decimal y transacciones para idempotencia y precisión.

## Flujo de datos

Fuente de solo lectura → SyncRun → SourceFile → Batch/BatchFile → ValidationResult/Observation → SAPLoad → SAPConfirmation → consolidado/auditoría.

Los controles de auditoría no alimentan cálculos de negocio. Los archivos originales nunca se sobrescriben ni se extraen en su ubicación.

## Seguridad

- CSRF y autenticación Django.
- Permisos por modelo para sincronizar, validar, resolver, preparar y confirmar.
- Secretos en `.env`, fuera del repositorio.
- Cookies seguras y cabeceras endurecidas en producción.
- Límites de tamaño/cantidad y rechazo de path traversal en ZIP/7z.
- Salidas demo imposibles de confirmar como SAP.
- Sin credenciales, SQL, API SAP ni rutas corporativas codificadas.

## Roles sugeridos

| Rol | Capacidades |
| --- | --- |
| Consulta | Ver bandejas, lotes y resultados |
| Consolidador | Sincronizar, validar, atender observaciones y preparar |
| Confirmador SAP | Registrar resultado/evidencia de una carga real |
| Administrador | Periodos, reglas, usuarios y configuración |

Los grupos deben crearse en administración según segregación aprobada por Claro.

## Concurrencia e idempotencia

- Un archivo se identifica por periodo+ruta y conserva SHA/versiones observadas.
- Duplicado físico se enlaza por SHA, separado del lote de negocio.
- Preparación usa bloqueo transaccional y un lote solo puede pertenecer a una carga.
- Documento SAP+fecha tiene restricción de unicidad.
- Revalidar elimina resultados de la corrida anterior y conserva eventos/observaciones resueltas en auditoría; una evolución futura debe versionar corridas completas si se requiere retención regulatoria de cada resultado.

## Pendientes críticos

1. Decidir Oracle como base principal del portal o como integración de lectura; hoy la configuración Django permite Oracle, pero faltan servicio/SQL real.
2. Definir retención de datos, cifrado, backup, SSO y gestión de secretos del servidor.
3. Confirmar tolerancias contables y matriz completa de cuentas/clases/glosas.
4. Probar volumen sobre recurso UNC y comportamiento ante locks SMB.
5. Validar salida SAP en ambiente controlado; hasta entonces el portal solo produce manifiesto demo.
