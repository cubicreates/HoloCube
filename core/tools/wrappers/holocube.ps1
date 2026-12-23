$ErrorActionPreference = "Stop"
$WrapperDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ToolsDir = Split-Path -Parent $WrapperDir

if ($env:HOLOCUBE_RUNTIME -ne "node") {
    $py3 = Get-Command python3 -ErrorAction SilentlyContinue
    if ($py3) {
        $env:PYTHONPATH = $ToolsDir
        & $py3.Source -m holocube_cli @args
        exit $LASTEXITCODE
    }
    $py = Get-Command python -ErrorAction SilentlyContinue
    if ($py) {
        $env:PYTHONPATH = $ToolsDir
        & $py.Source -m holocube_cli @args
        exit $LASTEXITCODE
    }
    $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        $env:PYTHONPATH = $ToolsDir
        & $pyLauncher.Source -3 -m holocube_cli @args
        exit $LASTEXITCODE
    }
}

$node = Get-Command node -ErrorAction SilentlyContinue
if ($node) {
    & $node.Source (Join-Path $ToolsDir "fallback_node\cli.mjs") @args
    exit $LASTEXITCODE
}

[Console]::Error.WriteLine("[holocube] ERROR: Neither Python 3.11+ nor Node.js LTS was found on PATH.")
exit 30
