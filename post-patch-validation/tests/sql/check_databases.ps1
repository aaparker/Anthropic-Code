# SQL Server database availability check
param(
    [string]$ServerName   = $env:TEST_SERVERNAME ?? "localhost",
    [string]$InstanceName = $env:TEST_INSTANCENAME ?? "MSSQLSERVER"
)

$dsn = if ($InstanceName -eq 'MSSQLSERVER') { $ServerName } else { "$ServerName\$InstanceName" }
$connStr = "Server=$dsn;Database=master;Integrated Security=True;Connection Timeout=10;"

try {
    $conn = New-Object System.Data.SqlClient.SqlConnection($connStr)
    $conn.Open()

    $cmd = $conn.CreateCommand()
    $cmd.CommandText = @"
SELECT name, state_desc, recovery_model_desc, is_read_only
FROM sys.databases
WHERE database_id > 4
ORDER BY name
"@
    $reader = $cmd.ExecuteReader()
    $databases = @()
    while ($reader.Read()) {
        $databases += @{
            name           = $reader["name"].ToString()
            state          = $reader["state_desc"].ToString()
            recovery_model = $reader["recovery_model_desc"].ToString()
            read_only      = [bool]$reader["is_read_only"]
        }
    }
    $reader.Close()
    $conn.Close()

    $offlineDBs = $databases | Where-Object { $_.state -ne 'ONLINE' }
    $status  = if ($offlineDBs.Count -eq 0) { 'PASS' } else { 'FAIL' }
    $message = if ($offlineDBs.Count -eq 0) {
        "All $($databases.Count) user database(s) are ONLINE"
    } else {
        "$($offlineDBs.Count) database(s) not online: $($offlineDBs.name -join ', ')"
    }

    @{
        test      = 'Database Availability'
        status    = $status
        message   = $message
        details   = @{
            total_databases   = $databases.Count
            offline_databases = $offlineDBs.Count
            databases         = $databases
        }
    } | ConvertTo-Json -Depth 5
} catch {
    @{
        test    = 'Database Availability'
        status  = 'FAIL'
        message = "Failed to query databases on '$dsn': $($_.Exception.Message)"
        details = @{}
    } | ConvertTo-Json -Depth 4
}
