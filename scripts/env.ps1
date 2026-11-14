# 用法（在项目根目录）：. .\scripts\env.ps1
# 作用：把所有缓存指到项目内，并激活 .venv，避免占用 C 盘。

$ProjectRoot = Split-Path -Parent $PSScriptRoot

$env:PIP_CACHE_DIR   = Join-Path $ProjectRoot ".cache\pip"
$env:TORCH_HOME      = Join-Path $ProjectRoot ".cache\torch"
$env:YOLO_CONFIG_DIR = Join-Path $ProjectRoot ".cache\ultralytics"
$env:HF_HOME         = Join-Path $ProjectRoot ".cache\huggingface"
$env:MPLCONFIGDIR    = Join-Path $ProjectRoot ".cache\matplotlib"
$env:PYTHONUTF8      = "1"
$env:PYTHONIOENCODING = "utf-8"

$venvActivate = Join-Path $ProjectRoot ".venv\Scripts\Activate.ps1"
if (Test-Path $venvActivate) {
    . $venvActivate
    Write-Host "venv 已激活：$(Get-Command python | Select-Object -ExpandProperty Source)"
} else {
    Write-Warning "未找到 .venv，请先运行：F:\python\python.exe -m venv .venv"
}
