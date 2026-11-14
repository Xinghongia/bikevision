# 启动前端：在项目根目录运行 .\scripts\dev-frontend.ps1
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $ProjectRoot "frontend")
npm run dev
