# Portal de Automatización de Ajustes Masivos SAP

Aplicación Django para concentrar el trabajo del analista consolidador de ajustes SP01, SP02 y SB99. La V1 lee carpetas sin modificar los originales, calcula SHA-256, agrupa lotes, valida Registro de Ventas y trama contable, mantiene observaciones y prepara un flujo controlado de confirmación SAP.

## Estado funcional

- Sincronización manual e invocable por tarea programada.
- Detección de archivos nuevos, modificados, eliminados, inestables y duplicados exactos.
- Lectura segura de ZIP y 7z con límites y control de rutas.
- Agrupación conservadora por carpeta; la serie se obtiene del nombre/ruta y queda como desconocida si no hay evidencia.
- Validaciones verificadas contra MAN-390 v2, el XLSM y el histórico de agosto.
- Controles externos (Documentos Autorizados/OAC, Oracle y resultado SAP) permanecen `Pendiente`; nunca se marcan conformes sin ejecutarse.
- Bandeja, lotes, observaciones, cargas, consolidado CSV y auditoría.
- Demo separada de operación real. Una salida demo se identifica como `NO CARGAR SAP` y no puede confirmarse en SAP.

La V1 no contabiliza en SAP, no modifica Oracle y no integra SIAC ni Nintex.

Los recursos CSS y JavaScript locales se publican con WhiteNoise cuando el portal se ejecuta mediante Waitress.

## Desarrollo en macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

La demo crea `admin / Cambiar123!`; cambie la contraseña inmediatamente si el entorno no es desechable.

## Instalación en Windows Server

Abra PowerShell como la cuenta que ejecutará el portal:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\windows\install.ps1
Copy-Item .env.example .env
notepad .env
.\scripts\windows\start.ps1
```

Configure `DJANGO_SETTINGS_MODULE=config.settings.prod`, una clave secreta robusta, hosts, cookies y la ruta UNC. Para un servicio de Windows se recomienda ejecutar Waitress con una cuenta de servicio que tenga lectura sobre el recurso compartido. Una letra mapeada como `Z:` puede no existir en la sesión del servicio; prefiera UNC.

## Sincronización programada

Obtenga el identificador del periodo en administración y programe:

```powershell
.\scripts\windows\sync-period.ps1 -PeriodId 1
```

El comando equivalente es `python manage.py sync_period 1 --validate`.

## Pruebas y controles de despliegue

```bash
python manage.py check
python manage.py test
DJANGO_SETTINGS_MODULE=config.settings.prod python manage.py check --deploy
```

Antes de habilitar operación real:

1. Confirmar la ruta UNC y permisos de la cuenta de servicio.
2. Proporcionar y validar la última versión de Documentos Autorizados y la fuente OAC.
3. Aprobar consultas Oracle de solo lectura y sus esquemas reales.
4. Validar funcional y técnicamente el generador de 32 columnas con una carga no productiva controlada.
5. Definir evidencia y roles para confirmar SAP.

## Documentación

- `docs/01_ingenieria_inversa.md`: proceso AS-IS/TO-BE, inventarios, diccionario y dependencias.
- `docs/02_reglas_validaciones.md`: matriz de reglas, controles y trazabilidad.
- `docs/03_macros_vba.md`: auditoría de `Cabeceradoc` y `Carga_SAP`.
- `docs/04_arquitectura_operacion.md`: arquitectura, seguridad, despliegue y pendientes.
