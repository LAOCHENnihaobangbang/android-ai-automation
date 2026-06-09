# Uninstall Android AI Automation scheduled tasks
$ErrorActionPreference = "Continue"

$taskNames = @("android-ai-download-api", "android-ai-backend")

foreach ($name in $taskNames) {
    try {
        Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction Stop
        Write-Host "[OK] Removed task: $name"
    } catch {
        Write-Host "[SKIP] Task not found: $name"
    }
}

Write-Host "Uninstall complete."
