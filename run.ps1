# PowerShell script to run the music player
$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonExe = Join-Path $scriptPath ".venv\Scripts\python.exe"
$mainScript = Join-Path $scriptPath "main.py"

Set-Location $scriptPath
& $pythonExe $mainScript
