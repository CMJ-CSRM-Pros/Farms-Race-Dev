param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('start', 'stop', 'status')]
    [string]$Action,
    [Parameter(Mandatory = $true)]
    [string]$SubscriptionId,
    [Parameter(Mandatory = $true)]
    [string]$ResourceGroup,
    [string]$AppName = 'farms-race'
)

$ErrorActionPreference = 'Stop'
$id = "/subscriptions/$SubscriptionId/resourceGroups/$ResourceGroup/providers/Microsoft.App/containerApps/$AppName"
if ($Action -eq 'status') {
    az rest --method get --url "https://management.azure.com${id}?api-version=2026-07-01" --subscription $SubscriptionId --query 'properties.runningStatus' --output tsv
    if ($LASTEXITCODE -ne 0) { throw "Azure status failed (exit code $LASTEXITCODE)." }
    return
} else {
    az rest --method post --url "https://management.azure.com${id}/${Action}?api-version=2026-07-01" --subscription $SubscriptionId --output none
}
if ($LASTEXITCODE -ne 0) { throw "Azure $Action failed (exit code $LASTEXITCODE)." }

$expected = if ($Action -eq 'start') { 'Running' } else { 'Stopped' }
$deadline = (Get-Date).AddMinutes(3)
do {
    Start-Sleep -Seconds 4
    $current = az rest --method get --url "https://management.azure.com${id}?api-version=2026-07-01" --subscription $SubscriptionId --query 'properties.runningStatus' --output tsv
    if ($LASTEXITCODE -ne 0) { throw "Could not verify Azure status (exit code $LASTEXITCODE)." }
} while ($current -ne $expected -and (Get-Date) -lt $deadline)
if ($current -ne $expected) { throw "Timed out waiting for $expected; current status: $current." }

if ($Action -eq 'start') {
    $fqdn = az rest --method get --url "https://management.azure.com${id}?api-version=2026-07-01" --subscription $SubscriptionId --query 'properties.configuration.ingress.fqdn' --output tsv
    if ($LASTEXITCODE -ne 0 -or -not $fqdn) { throw 'Could not retrieve the game address.' }
    $healthy = $false
    do {
        try {
            $response = Invoke-WebRequest -Uri "https://$fqdn/health" -UseBasicParsing -TimeoutSec 10
            $healthy = $response.StatusCode -eq 200
        } catch {
            Start-Sleep -Seconds 4
        }
    } while (-not $healthy -and (Get-Date) -lt $deadline)
    if (-not $healthy) { throw "App is running, but https://$fqdn/health did not become ready." }
    Write-Output "Ready: https://$fqdn/"
} else {
    Write-Output 'Stopped.'
}
