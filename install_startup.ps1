$ErrorActionPreference = "Stop"
$base = Split-Path -Parent $MyInvocation.MyCommand.Path
$startup = [Environment]::GetFolderPath('Startup')
$lnk = Join-Path $startup 'NFC Attendance.lnk'
$w = New-Object -ComObject WScript.Shell
$s = $w.CreateShortcut($lnk)
$s.TargetPath = Join-Path $env:SystemRoot 'System32\wscript.exe'
$s.Arguments = '"' + (Join-Path $base 'run_server_hidden.vbs') + '"'
$s.WorkingDirectory = $base
$s.WindowStyle = 7
$s.Description = 'NFC school attendance server'
$s.Save()
Write-Output "[OK] Startup shortcut: $lnk"
Write-Output "     Launcher: $(Join-Path $base 'run_server_hidden.vbs')"
Write-Output "     Working dir: $base"
