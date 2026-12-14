param(
    [Parameter(Mandatory=$true)]
    [ValidateRange(1, 5)]
    [int]$Question,
    [switch]$NoPause
)

$projectRoot = Split-Path -Parent $PSScriptRoot
$demoPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $demoPython)) {
    $demoPython = 'python'
}

[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding
$demoArgs = @('-X', 'utf8', '-u', (Join-Path $projectRoot 'run_demo.py'), $Question)
if ($NoPause) {
    $demoArgs += '--no-pause'
}
& $demoPython @demoArgs
exit $LASTEXITCODE
