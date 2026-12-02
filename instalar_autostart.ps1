$ErrorActionPreference = "Stop"

$projectDir = "c:\Agentes\Beer_promo"
$vbsPath = Join-Path $projectDir "iniciar_bot_oculto.vbs"
$taskName = "BeerPromoBot"

Write-Host "Configurando auto-inicialização para $projectDir..."

try {
    $action = New-ScheduledTaskAction -Execute "wscript.exe" -Argument "`"$vbsPath`"" -WorkingDirectory $projectDir
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
    $settings = New-ScheduledTaskSettingsSet `
        -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries `
        -ExecutionTimeLimit (New-TimeSpan -Days 0) `
        -RestartCount 3 `
        -RestartInterval (New-TimeSpan -Minutes 1)

    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
    Write-Host "OK: Tarefa agendada '$taskName' registrada no Windows Task Scheduler (AtLogOn)."
}
catch {
    Write-Warning "Não foi possível registrar no Task Scheduler ($($_.Exception.Message)). Usando pasta Startup..."
    $startupDir = [Environment]::GetFolderPath("Startup")
    $shortcutPath = Join-Path $startupDir "$taskName.lnk"
    $wsh = New-Object -ComObject WScript.Shell
    $shortcut = $wsh.CreateShortcut($shortcutPath)
    $shortcut.TargetPath = "wscript.exe"
    $shortcut.Arguments = "`"$vbsPath`""
    $shortcut.WorkingDirectory = $projectDir
    $shortcut.WindowStyle = 7
    $shortcut.Save()
    Write-Host "OK: Atalho criado em $shortcutPath"
}
