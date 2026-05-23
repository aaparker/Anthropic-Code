# SQL Server recent backup check
param(
    [string]$ServerName   = $env:TEST_SERVERNAME ?? "localhost",
    [string]$InstanceName = $env:TEST_INSTANCENAME ?? "MSSQLSERVER",
    [int]$WarnHours       = 25
)

$dsn = if ($InstanceName -eq 'MSSQLSERVER') { $ServerName } else { "$ServerName\$InstanceName" }
$connStr = "Server=$dsn;Database=msdb;Integrated Security=True;Connection Timeout=10;"

try {
    $conn = New-Object System.Data.SqlClient.SqlConnection($connStr)
    $conn.Open()

    $cmd = $conn.CreateCommand()
    $cmd.CommandText = @"
SELECT d.name,
       MAX(b.backup_finish_date) AS last_backup,
       DATEDIFF(HOUR, MAX(b.backup_finish_date), GETDATE()) AS hours_since_backup
FROM master.sys.databases d
LEFT JOIN msdb.dbo.backupset b
    ON b.database_name = d.name AND b.type = 'D'
WHERE d.database_id > 4
  AND d.state_desc = 'ONLINE'
GROUP BY d.name
ORDER BY d.name
"@
    $reader = $cmd.ExecuteReader()
    $results = @()
    while ($reader.Read()) {
        $lastBackup = if ($reader["last_backup"] -is [DBNull]) { $null } else { $reader["last_backup"].ToString() }
        $hoursSince = if ($reader["hours_since_backup"] -is [DBNull]) { 9999 } else { [int]$reader["hours_since_backup"] }
        $results += @{
            database         = $reader["name"].ToString()
            last_backup      = $lastBackup
            hours_since_backup = $hoursSince
        }
    }
    $reader.Close()
    $conn.Close()

    $stale = $results | Where-Object { $_.hours_since_backup -gt $WarnHours }
    $noBackup = $results | Where-Object { $_.hours_since_backup -eq 9999 }

    $status = 'PASS'
    if ($noBackup.Count -gt 0) { $status = 'FAIL' }
    elseif ($stale.Count -gt 0) { $status = 'WARN' }

    $message = if ($status -eq 'PASS') {
        "All $($results.Count) database(s) have recent backups"
    } elseif ($status -eq 'FAIL') {
        "No backup found for: $($noBackup.database -join ', ')"
    } else {
        "$($stale.Count) database(s) have backups older than ${WarnHours}h: $($stale.database -join ', ')"
    }

    @{
        test    = 'Recent Backup Status'
        status  = $status
        message = $message
        details = @{
            warn_threshold_hours = $WarnHours
            databases            = $results
        }
    } | ConvertTo-Json -Depth 5
} catch {
    @{
        test    = 'Recent Backup Status'
        status  = 'FAIL'
        message = "Failed to query backup history on '$dsn': $($_.Exception.Message)"
        details = @{}
    } | ConvertTo-Json -Depth 4
}
