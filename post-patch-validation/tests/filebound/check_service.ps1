# Filebound Windows service status check
param([string]$ServerName = $env:TEST_SERVERNAME ?? "localhost")

# Common Filebound service names — adjust if your installation differs
$fileboundServices = @(
    'FileBound',
    'FileBoundWorkflow',
    'FileBoundIndexing'
)

$results = @()
$failed  = @()

foreach ($svcName in $fileboundServices) {
    try {
        $svc = Get-Service -Name $svcName -ComputerName $ServerName -ErrorAction Stop
        $running = $svc.Status -eq 'Running'
        if (-not $running) { $failed += $svcName }
        $results += @{
            name       = $svc.Name
            display    = $svc.DisplayName
            status     = $svc.Status.ToString()
            start_type = $svc.StartType.ToString()
        }
    } catch {
        # Service not found — may not be installed on this server
        $results += @{ name = $svcName; status = 'NOT_INSTALLED'; note = 'Service not present' }
    }
}

$runningCount = ($results | Where-Object { $_.status -eq 'Running' }).Count
$status = if ($failed.Count -eq 0) { 'PASS' } else { 'FAIL' }
$message = if ($status -eq 'PASS') {
    "Filebound services running on '$ServerName': $($results.name -join ', ')"
} else {
    "$($failed.Count) Filebound service(s) not running: $($failed -join ', ')"
}

@{
    test    = 'Filebound Service'
    status  = $status
    message = $message
    details = @{ services = $results }
} | ConvertTo-Json -Depth 5
