# Network connectivity check — adapters and gateway ping
param([string]$ServerName = $env:TEST_SERVERNAME ?? "localhost")

try {
    $adapters = Get-NetAdapter -CimSession $ServerName -ErrorAction Stop |
                Where-Object { $_.Status -ne 'Disabled' } |
                Select-Object Name, Status, LinkSpeed, MacAddress

    $upAdapters   = $adapters | Where-Object { $_.Status -eq 'Up' }
    $downAdapters = $adapters | Where-Object { $_.Status -ne 'Up' }

    # Attempt to find and ping the default gateway
    $gwReachable  = $null
    $gwAddress    = $null
    try {
        $route   = Get-NetRoute -DestinationPrefix '0.0.0.0/0' -CimSession $ServerName -ErrorAction Stop |
                   Sort-Object RouteMetric | Select-Object -First 1
        $gwAddress = $route.NextHop
        if ($gwAddress) {
            $ping       = Test-Connection -ComputerName $gwAddress -Count 2 -Quiet -ErrorAction Stop
            $gwReachable = $ping
        }
    } catch { }

    $issues = @()
    if ($upAdapters.Count -eq 0)      { $issues += "No network adapters are Up" }
    if ($gwAddress -and -not $gwReachable) { $issues += "Default gateway $gwAddress is unreachable" }

    $status  = if ($issues.Count -gt 0) { 'FAIL' } else { 'PASS' }
    $message = if ($status -eq 'PASS') {
        "$($upAdapters.Count) adapter(s) up$(if ($gwAddress) { "; gateway $gwAddress reachable" })"
    } else {
        $issues -join '; '
    }

    @{
        test    = 'Network Connectivity'
        status  = $status
        message = $message
        details = @{
            adapters        = ($adapters | ForEach-Object { @{ name = $_.Name; status = $_.Status; speed = $_.LinkSpeed } })
            default_gateway = $gwAddress
            gateway_ping    = $gwReachable
        }
    } | ConvertTo-Json -Depth 5
} catch {
    @{
        test    = 'Network Connectivity'
        status  = 'FAIL'
        message = "Failed to query network on '$ServerName': $($_.Exception.Message)"
        details = @{}
    } | ConvertTo-Json -Depth 4
}
