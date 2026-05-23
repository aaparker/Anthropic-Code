# SQL Server service status check
param(
    [string]$ServerName   = $env:TEST_SERVERNAME ?? "localhost",
    [string]$InstanceName = $env:TEST_INSTANCENAME ?? "MSSQLSERVER"
)

try {
    $svc = Get-Service -Name $InstanceName -ComputerName $ServerName -ErrorAction Stop
    $status = if ($svc.Status -eq 'Running') { 'PASS' } else { 'FAIL' }
    @{
        test    = 'SQL Server Service Status'
        status  = $status
        message = "Service '$InstanceName' on '$ServerName' is $($svc.Status)"
        details = @{
            service_name = $svc.Name
            status       = $svc.Status.ToString()
            start_type   = $svc.StartType.ToString()
        }
    } | ConvertTo-Json -Depth 4
} catch {
    @{
        test    = 'SQL Server Service Status'
        status  = 'FAIL'
        message = "Could not query service '$InstanceName' on '$ServerName': $($_.Exception.Message)"
        details = @{}
    } | ConvertTo-Json -Depth 4
}
