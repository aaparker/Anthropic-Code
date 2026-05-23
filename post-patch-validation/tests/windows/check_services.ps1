# Critical Windows services status check
param([string]$ServerName = $env:TEST_SERVERNAME ?? "localhost")

# Extend this list with any services critical to your environment
$criticalServices = @(
    'W32Time',      # Windows Time
    'Winmgmt',      # WMI
    'EventLog',     # Windows Event Log
    'Dnscache',     # DNS Client
    'LanmanServer', # Server (file sharing)
    'RpcSs',        # RPC
    'Spooler'       # Print Spooler — remove if not needed
)

try {
    $results = @()
    $failed  = @()

    foreach ($svcName in $criticalServices) {
        try {
            $svc = Get-Service -Name $svcName -ComputerName $ServerName -ErrorAction Stop
            $ok  = $svc.Status -eq 'Running'
            if (-not $ok) { $failed += $svcName }
            $results += @{
                name       = $svc.Name
                display    = $svc.DisplayName
                status     = $svc.Status.ToString()
                start_type = $svc.StartType.ToString()
            }
        } catch {
            $failed += $svcName
            $results += @{ name = $svcName; status = 'NOT_FOUND'; error = $_.Exception.Message }
        }
    }

    $status  = if ($failed.Count -eq 0) { 'PASS' } else { 'FAIL' }
    $message = if ($failed.Count -eq 0) {
        "All $($criticalServices.Count) critical services are running on '$ServerName'"
    } else {
        "$($failed.Count) service(s) not running: $($failed -join ', ')"
    }

    @{
        test    = 'Critical Services Status'
        status  = $status
        message = $message
        details = @{ services = $results }
    } | ConvertTo-Json -Depth 5
} catch {
    @{
        test    = 'Critical Services Status'
        status  = 'FAIL'
        message = "Failed to query services on '$ServerName': $($_.Exception.Message)"
        details = @{}
    } | ConvertTo-Json -Depth 4
}
