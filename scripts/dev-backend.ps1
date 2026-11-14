# 启动后端：在项目根目录运行 .\scripts\dev-backend.ps1
$ProjectRoot = Split-Path -Parent $PSScriptRoot
. (Join-Path $PSScriptRoot "env.ps1")
Set-Location (Join-Path $ProjectRoot "backend")
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
