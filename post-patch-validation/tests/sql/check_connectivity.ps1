# SQL Server connection and basic query test
param(
    [string]$ServerName   = $env:TEST_SERVERNAME ?? "localhost",
    [string]$InstanceName = $env:TEST_INSTANCENAME ?? "MSSQLSERVER",
    [string]$Database     = $env:TEST_DATABASE ?? "master"
)

$dsn = if ($InstanceName -eq 'MSSQLSERVER') { $ServerName } else { "$ServerName\$InstanceName" }
$connStr = "Server=$dsn;Database=$Database;Integrated Security=True;Connection Timeout=10;"

try {
    $conn = New-Object System.Data.SqlClient.SqlConnection($connStr)
    $conn.Open()

    $cmd = $conn.CreateCommand()
    $cmd.CommandText = "SELECT @@VERSION AS Version, GETDATE() AS ServerTime, @@SERVERNAME AS ServerName"
    $reader = $cmd.ExecuteReader()
    $null = $reader.Read()
    $version = $reader["Version"].ToString().Split("`n")[0].Trim()
    $serverTime = $reader["ServerTime"].ToString()
    $serverName = $reader["ServerName"].ToString()
    $reader.Close()
    $conn.Close()

    @{
        test    = 'Database Connectivity'
        status  = 'PASS'
        message = "Connected to '$dsn' successfully"
        details = @{
            server      = $serverName
            server_time = $serverTime
            version     = $version
        }
    } | ConvertTo-Json -Depth 4
} catch {
    @{
        test    = 'Database Connectivity'
        status  = 'FAIL'
        message = "Cannot connect to '$dsn': $($_.Exception.Message)"
        details = @{ connection_string_dsn = $dsn }
    } | ConvertTo-Json -Depth 4
}
