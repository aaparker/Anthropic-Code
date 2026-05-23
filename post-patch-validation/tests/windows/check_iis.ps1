# IIS Application Pools and Sites status check
param([string]$ServerName = $env:TEST_SERVERNAME ?? "localhost")

try {
    Import-Module WebAdministration -ErrorAction Stop

    $appPools = Get-ChildItem IIS:\AppPools | Select-Object Name, State, @{n='AutoStart';e={$_.autoStart}}
    $sites    = Get-ChildItem IIS:\Sites     | Select-Object Name, State, @{n='Bindings';e={($_.bindings.Collection | ForEach-Object { $_.bindingInformation }) -join '; '}}

    $stoppedPools = $appPools | Where-Object { $_.State -ne 'Started' }
    $stoppedSites = $sites    | Where-Object { $_.State -ne 'Started' }

    $status = if ($stoppedPools.Count -gt 0 -or $stoppedSites.Count -gt 0) { 'FAIL' } else { 'PASS' }
    $message = if ($status -eq 'PASS') {
        "$($appPools.Count) app pool(s) and $($sites.Count) site(s) all started"
    } else {
        $parts = @()
        if ($stoppedPools.Count -gt 0) { $parts += "$($stoppedPools.Count) pool(s) stopped: $($stoppedPools.Name -join ', ')" }
        if ($stoppedSites.Count -gt 0) { $parts += "$($stoppedSites.Count) site(s) stopped: $($stoppedSites.Name -join ', ')" }
        $parts -join '; '
    }

    @{
        test    = 'IIS Sites and App Pools'
        status  = $status
        message = $message
        details = @{
            app_pools = ($appPools | ForEach-Object { @{ name = $_.Name; state = $_.State.ToString() } })
            sites     = ($sites    | ForEach-Object { @{ name = $_.Name; state = $_.State.ToString(); bindings = $_.Bindings } })
        }
    } | ConvertTo-Json -Depth 5
} catch {
    @{
        test    = 'IIS Sites and App Pools'
        status  = 'WARN'
        message = "IIS check failed (IIS may not be installed): $($_.Exception.Message)"
        details = @{}
    } | ConvertTo-Json -Depth 4
}
