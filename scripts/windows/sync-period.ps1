param([Parameter(Mandatory=$true)][int]$PeriodId)
$ErrorActionPreference = "Stop"
Set-Location (Resolve-Path "$PSScriptRoot\..\..")
$env:DJANGO_SETTINGS_MODULE = "config.settings.prod"
& ".\.venv\Scripts\python.exe" manage.py sync_period $PeriodId --validate
