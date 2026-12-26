$ErrorActionPreference = "Stop"
$WrapperDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ToolsDir = Split-Path -Parent $WrapperDir

foreach ($cand in @("python3", "python")) {
    $cmd = Get-Command $cand -ErrorAction SilentlyContinue
    if ($cmd) {
        $env:PYTHONPATH = $ToolsDir
        & $cmd.Source -m holocube_cli @args
        exit $LASTEXITCODE
    }
}
$pyLauncher = Get-Command py -ErrorAction SilentlyContinue
if ($pyLauncher) {
    $env:PYTHONPATH = $ToolsDir
    & $pyLauncher.Source -3 -m holocube_cli @args
    exit $LASTEXITCODE
}

[Console]::Error.WriteLine("[holocube] ERROR: Python 3.11+ was not found on PATH.")
exit 30
