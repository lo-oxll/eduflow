$startup = [Environment]::GetFolderPath('Startup')
$lnk = Join-Path $startup 'NFC Attendance.lnk'
if (Test-Path -LiteralPath $lnk) {
  Remove-Item -LiteralPath $lnk -Force
  Write-Output "[OK] Removed startup shortcut."
} else {
  Write-Output "[i] Startup shortcut not found."
}
