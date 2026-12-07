$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$env:FUELAI_DB_HOST = "127.0.0.1"
$env:FUELAI_DB_PORT = "5432"
$env:FUELAI_DB_NAME = "fuelai_db"
$env:FUELAI_DB_USER = "postgres"

if ([string]::IsNullOrWhiteSpace($env:FUELAI_DB_PASSWORD)) {
    $secure = Read-Host "Contraseña PostgreSQL para esta sesión" -AsSecureString
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try {
        $env:FUELAI_DB_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    }
    finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    }
}

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    throw "No se encontró .venv. Extrae el ZIP completo y verifica Python 3.14."
}

& ".\.venv\Scripts\python.exe" -m uvicorn ml.api.main:app --host 127.0.0.1 --port 8000
