param([ValidateRange(1,65535)][int]$Port=8080,[switch]$Remove)
$ErrorActionPreference='Stop'
$rule="Farms Race private LAN TCP $Port"
$admin=([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) {
  Write-Host 'Administrator approval is required. Right-click ALLOW_PRIVATE_LAN.bat and choose Run as administrator.'
  Write-Host 'Or open an administrator PowerShell and run the commands in NETWORK_HELP.txt.'
  exit 1
}
try {
  if ($Remove) { Get-NetFirewallRule -DisplayName $rule -ErrorAction SilentlyContinue | Remove-NetFirewallRule; Write-Host 'Rule removed.'; exit }
  Write-Host "Allow incoming TCP $Port from the local subnet on PRIVATE networks only. This does not disable the firewall."
  if ((Read-Host 'Type YES to continue') -ne 'YES') { Write-Host 'No changes made.'; exit }
  Get-NetFirewallRule -DisplayName $rule -ErrorAction SilentlyContinue | Remove-NetFirewallRule
  New-NetFirewallRule -DisplayName $rule -Direction Inbound -Action Allow -Protocol TCP -LocalPort $Port -Profile Private -RemoteAddress LocalSubnet | Out-Null
  Write-Host 'Private LAN rule installed. Check that the game network is marked Private.'
  Get-NetConnectionProfile | Format-Table InterfaceAlias,NetworkCategory
} catch { Write-Error $_; exit 1 }
