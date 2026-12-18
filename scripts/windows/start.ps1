$ErrorActionPreference = "Stop"
Set-Location (Resolve-Path "$PSScriptRoot\..\..")
$env:DJANGO_SETTINGS_MODULE = "config.settings.prod"
& ".\.venv\Scripts\waitress-serve.exe" --listen=0.0.0.0:8000 config.wsgi:application
