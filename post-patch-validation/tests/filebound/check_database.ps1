# Filebound SQL Server database connectivity check
param(
    [string]$ServerName = $env:TEST_SERVERNAME ?? "localhost",
    [string]$Database   = $env:TEST_DATABASE   ?? "FileBound"
)

$connStr = "Server=$ServerName;Database=$Database;Integrated Security=True;Connection Timeout=10;"

try {
    $conn = New-Object System.Data.SqlClient.SqlConnection($connStr)
    $conn.Open()

    $cmd = $conn.CreateCommand()
    $cmd.CommandText = "SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE='BASE TABLE'"
    $tableCount = [int]$cmd.ExecuteScalar()

    $cmd.CommandText = "SELECT @@VERSION"
    $version = $cmd.ExecuteScalar().ToString().Split("`n")[0].Trim()

    $conn.Close()

    @{
        test    = 'Filebound Database'
        status  = 'PASS'
        message = "Connected to '$Database' on '$ServerName' — $tableCount table(s) found"
        details = @{
            server      = $ServerName
            database    = $Database
            table_count = $tableCount
            sql_version = $version
        }
    } | ConvertTo-Json -Depth 4
} catch {
    @{
        test    = 'Filebound Database'
        status  = 'FAIL'
        message = "Cannot connect to '$Database' on '$ServerName': $($_.Exception.Message)"
        details = @{ server = $ServerName; database = $Database }
    } | ConvertTo-Json -Depth 4
}
