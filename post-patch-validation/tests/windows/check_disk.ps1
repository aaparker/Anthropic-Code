# Disk space check for all local drives
param(
    [string]$ServerName  = $env:TEST_SERVERNAME ?? "localhost",
    [int]$WarnPct        = 80,
    [int]$CritPct        = 90
)

try {
    $drives = Get-WmiObject Win32_LogicalDisk -ComputerName $ServerName -Filter "DriveType=3" -ErrorAction Stop

    $results = @()
    $warnings = @()
    $critical = @()

    foreach ($d in $drives) {
        $totalGB = [math]::Round($d.Size / 1GB, 2)
        $freeGB  = [math]::Round($d.FreeSpace / 1GB, 2)
        $usedPct = if ($totalGB -gt 0) { [math]::Round(($totalGB - $freeGB) / $totalGB * 100, 1) } else { 0 }

        $results += @{
            drive    = $d.DeviceID
            total_gb = $totalGB
            free_gb  = $freeGB
            used_pct = $usedPct
        }

        if ($usedPct -ge $CritPct) { $critical += "$($d.DeviceID) ${usedPct}%" }
        elseif ($usedPct -ge $WarnPct) { $warnings += "$($d.DeviceID) ${usedPct}%" }
    }

    $status = if ($critical.Count -gt 0) { 'FAIL' } elseif ($warnings.Count -gt 0) { 'WARN' } else { 'PASS' }
    $message = switch ($status) {
        'PASS' { "All drives below ${WarnPct}% utilization on '$ServerName'" }
        'WARN' { "Drives approaching capacity: $($warnings -join ', ')" }
        'FAIL' { "Drives critically low on space: $($critical -join ', ')" }
    }

    @{
        test    = 'Disk Space'
        status  = $status
        message = $message
        details = @{
            warn_threshold_pct = $WarnPct
            crit_threshold_pct = $CritPct
            drives             = $results
        }
    } | ConvertTo-Json -Depth 5
} catch {
    @{
        test    = 'Disk Space'
        status  = 'FAIL'
        message = "Failed to query disk space on '$ServerName': $($_.Exception.Message)"
        details = @{}
    } | ConvertTo-Json -Depth 4
}
