param([switch]$NoPause)

& "$PSScriptRoot\run_demo.ps1" -Question 2 -NoPause:$NoPause
exit $LASTEXITCODE
