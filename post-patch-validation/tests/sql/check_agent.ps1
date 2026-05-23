# SQL Server Agent service status check
param(
    [string]$ServerName   = $env:TEST_SERVERNAME ?? "localhost",
    [string]$InstanceName = $env:TEST_INSTANCENAME ?? "MSSQLSERVER"
)

$agentName = if ($InstanceName -eq 'MSSQLSERVER') { 'SQLSERVERAGENT' } else { "SQLAgent`$$InstanceName" }

try {
    $svc = Get-Service -Name $agentName -ComputerName $ServerName -ErrorAction Stop
    $status = if ($svc.Status -eq 'Running') { 'PASS' } else { 'WARN' }
    @{
        test    = 'SQL Server Agent Status'
        status  = $status
        message = "SQL Agent '$agentName' on '$ServerName' is $($svc.Status)"
        details = @{
            service_name = $svc.Name
            status       = $svc.Status.ToString()
            start_type   = $svc.StartType.ToString()
        }
    } | ConvertTo-Json -Depth 4
} catch {
    @{
        test    = 'SQL Server Agent Status'
        status  = 'WARN'
        message = "Could not query SQL Agent '$agentName' on '$ServerName': $($_.Exception.Message)"
        details = @{}
    } | ConvertTo-Json -Depth 4
}
