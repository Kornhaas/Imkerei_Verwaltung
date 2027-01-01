param([Parameter(Mandatory)][string]$Repository, [Parameter(Mandatory)][string]$Restic)
$ErrorActionPreference = 'Stop'
if (!(Test-Path -LiteralPath (Join-Path $Repository 'config'))) { throw 'Restic-Repository zuerst initialisieren.' }
$python = (Get-Command python.exe).Source
$base = Join-Path $env:LOCALAPPDATA 'Standbuch'
$settings = @{repository=(Resolve-Path $Repository).ProviderPath;restic=(Resolve-Path $Restic).ProviderPath}
$settings | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $base 'schedule.json') -Encoding utf8
$principal = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
foreach ($job in 'save','verify') {
    $action = New-ScheduledTaskAction -Execute $python -Argument "-m scripts.backup $job --scheduled" -WorkingDirectory (Split-Path $PSScriptRoot)
    if ($job -eq 'save') {
        $trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) -RepetitionInterval (New-TimeSpan -Hours 1)
    } else {
        $trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At '03:30'
    }
    $options = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName "Standbuch-$job" -Action $action -Trigger $trigger -Settings $options -Principal $principal
}
