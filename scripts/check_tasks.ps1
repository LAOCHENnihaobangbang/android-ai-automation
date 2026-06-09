# Check status of Android AI Automation scheduled tasks
$taskNames = @("android-ai-download-api", "android-ai-backend")

foreach ($name in $taskNames) {
    try {
        $task = Get-ScheduledTask -TaskName $name -ErrorAction Stop
        $info = Get-ScheduledTaskInfo -TaskName $name -ErrorAction SilentlyContinue
        Write-Host "=== $name ==="
        Write-Host "  State:     $($task.State)"
        if ($info) {
            Write-Host "  Last Run:  $($info.LastRunTime)"
            Write-Host "  Last Exit: $($info.LastTaskResult)"
        }
        Write-Host ""
    } catch {
        Write-Host "=== $name === NOT FOUND`n"
    }
}

Write-Host "To restart a task:"
Write-Host "  Stop-ScheduledTask -TaskName 'android-ai-backend'"
Write-Host "  Start-ScheduledTask -TaskName 'android-ai-backend'"
