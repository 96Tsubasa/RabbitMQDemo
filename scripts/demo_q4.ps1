param([switch]$NoPause)

& "$PSScriptRoot\run_demo.ps1" -Question 4 -NoPause:$NoPause
exit $LASTEXITCODE
