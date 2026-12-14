param([switch]$NoPause)

& "$PSScriptRoot\run_demo.ps1" -Question 5 -NoPause:$NoPause
exit $LASTEXITCODE
