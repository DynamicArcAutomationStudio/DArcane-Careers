<#
.SYNOPSIS
    Removes DArcane Careers that was installed with install.ps1. At the end it asks whether to delete your files in
    %USERPROFILE%\DarcaneCareers too (kept unless you type yes).
#>
$ErrorActionPreference = "Continue"
$AppRoot = Join-Path $env:LOCALAPPDATA "DarcaneCareers"
$DataDir = Join-Path $env:USERPROFILE "DarcaneCareers"
$StartMenu = Join-Path ([Environment]::GetFolderPath("Programs")) "DArcane Careers"

Write-Host "This removes the DArcane Careers program, its Start menu items and its daily run."
Write-Host "Your tracker, sites list and settings in $DataDir are KEPT."
$answer = Read-Host "Continue? (y/n)"
if ($answer -notmatch "^(y|yes)$") { Write-Host "Nothing was removed."; exit 0 }

schtasks /Delete /TN DarcaneCareers /F 2>$null | Out-Null
if (Test-Path $StartMenu) { Remove-Item -Recurse -Force $StartMenu }
$JobsLink = Join-Path ([Environment]::GetFolderPath("Desktop")) "DArcane Careers jobs.lnk"  # made by Setup
if (Test-Path $JobsLink) { Remove-Item -Force $JobsLink }
$AppLink = Join-Path ([Environment]::GetFolderPath("Desktop")) "DArcane Careers.lnk"  # made by the first setup
if (Test-Path $AppLink) { Remove-Item -Force $AppLink }
Set-Location $env:USERPROFILE
if (Test-Path $AppRoot) { Remove-Item -Recurse -Force $AppRoot }
$removed = $false
if ((Test-Path $DataDir) -and -not $env:DARCANE_HOME) {
    Write-Host ""
    Write-Host "Also delete your files in $DataDir? This deletes your settings, company list and job list (jobs.xlsx)."
    $wipe = Read-Host "It cannot be undone. Type yes to delete them, or press Enter to keep them"
    if ($wipe -eq "yes") { Remove-Item -Recurse -Force $DataDir; $removed = $true }
}
if ($removed) { Write-Host "DArcane Careers and your files have been removed." }
else { Write-Host "DArcane Careers has been removed. Your files are still in $DataDir; delete that folder yourself if you no longer need them." }
Read-Host "Press Enter to close"
