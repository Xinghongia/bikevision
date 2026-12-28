param(
  [string]$Pptx = "F:\2026project\YOLO\defense-deck\BikeVision-课程设计答辩.pptx",
  [string]$OutDir = "F:\2026project\YOLO\defense-deck\polish\pptx"
)
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$app = New-Object -ComObject PowerPoint.Application
try {
  $pres = $app.Presentations.Open($Pptx, -1, 0, 0)   # ReadOnly, Untitled, WithWindow=false
  $i = 0
  foreach ($slide in $pres.Slides) {
    $i++
    $name = ("slide-{0:d2}.png" -f $i)
    $slide.Export((Join-Path $OutDir $name), "PNG", 1920, 1080)
    Write-Output "exported $name"
  }
  $pres.Close()
} finally {
  $app.Quit()
  [System.Runtime.InteropServices.Marshal]::ReleaseComObject($app) | Out-Null
}
