# Windows Event Log error check — looks for critical/error events since last boot
param(
    [string]$ServerName = $env:TEST_SERVERNAME ?? "localhost",
    [int]$LookbackMinutes = 60
)

try {
    $since   = (Get-Date).AddMinutes(-$LookbackMinutes)
    $errors  = Get-EventLog -LogName System -ComputerName $ServerName `
                    -EntryType Error,Warning -After $since -ErrorAction Stop |
               Select-Object -First 20 |
               ForEach-Object {
                   @{
                       time    = $_.TimeGenerated.ToString("yyyy-MM-dd HH:mm:ss")
                       source  = $_.Source
                       id      = $_.EventID
                       type    = $_.EntryType.ToString()
                       message = ($_.Message -split "`n")[0].Trim()
                   }
               }

    $errorCount   = ($errors | Where-Object { $_.type -eq 'Error' }).Count
    $warningCount = ($errors | Where-Object { $_.type -eq 'Warning' }).Count

    $status = if ($errorCount -gt 5) { 'WARN' } else { 'PASS' }
    $message = if ($errorCount -eq 0 -and $warningCount -eq 0) {
        "No errors or warnings in System Event Log in the last ${LookbackMinutes} minutes"
    } else {
        "$errorCount error(s) and $warningCount warning(s) found in the last ${LookbackMinutes} minutes"
    }

    @{
        test    = 'Event Log Errors'
        status  = $status
        message = $message
        details = @{
            lookback_minutes = $LookbackMinutes
            error_count      = $errorCount
            warning_count    = $warningCount
            recent_events    = $errors
        }
    } | ConvertTo-Json -Depth 5
} catch {
    @{
        test    = 'Event Log Errors'
        status  = 'WARN'
        message = "Could not query event log on '$ServerName': $($_.Exception.Message)"
        details = @{}
    } | ConvertTo-Json -Depth 4
}
