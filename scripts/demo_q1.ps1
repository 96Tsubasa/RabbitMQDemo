param([switch]$NoPause)

& "$PSScriptRoot\run_demo.ps1" -Question 1 -NoPause:$NoPause
exit $LASTEXITCODE
