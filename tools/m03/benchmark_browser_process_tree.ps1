param(
    [Parameter(Mandatory = $true)]
    [string]$Output,
    [ValidateRange(1, 10)]
    [int]$Repeats = 3,
    [ValidateRange(100, 5000)]
    [int]$SampleIntervalMs = 500
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$frontend = Join-Path $repo 'frontend'
$outputPath = [System.IO.Path]::GetFullPath($Output)
$relative = [System.IO.Path]::GetRelativePath($repo, $outputPath)
if (-not [System.IO.Path]::IsPathFullyQualified($Output) -or
    ($relative -ne '..' -and -not $relative.StartsWith("..$([System.IO.Path]::DirectorySeparatorChar)") -and
     -not [System.IO.Path]::IsPathRooted($relative))) {
    throw 'Output must be an absolute path outside the repository.'
}
if (Test-Path -LiteralPath $outputPath) { throw "Refusing to overwrite $outputPath" }
$outputDirectory = Split-Path -Parent $outputPath
if (-not (Test-Path -LiteralPath $outputDirectory -PathType Container)) {
    throw "Output directory does not exist: $outputDirectory"
}

$node = (Get-Command node.exe -ErrorAction Stop).Source
$logPath = "$outputPath.process-tree.stdout"
$errorPath = "$outputPath.process-tree.stderr"
$arguments = @('scripts/benchmark-magnetic-local.mjs', '--output', $outputPath, '--repeats', "$Repeats")
$startedAt = [DateTimeOffset]::UtcNow
$process = Start-Process -FilePath $node -ArgumentList $arguments -WorkingDirectory $frontend `
    -RedirectStandardOutput $logPath -RedirectStandardError $errorPath -PassThru
$peakBytes = [int64]0
$sampleCount = 0
$endPid = $process.Id

try {
    while (-not $process.HasExited) {
        $snapshot = @(Get-CimInstance Win32_Process -Property ProcessId, ParentProcessId, WorkingSetSize, Name)
        $children = @{}
        foreach ($entry in $snapshot) {
            $parentId = [int]$entry.ParentProcessId
            if (-not $children.ContainsKey($parentId)) { $children[$parentId] = [System.Collections.Generic.List[int]]::new() }
            $children[$parentId].Add([int]$entry.ProcessId)
        }
        $pids = [System.Collections.Generic.HashSet[int]]::new()
        $queue = [System.Collections.Generic.Queue[int]]::new()
        $queue.Enqueue($process.Id)
        while ($queue.Count -gt 0) {
            $current = $queue.Dequeue()
            if (-not $pids.Add($current)) { continue }
            if ($children.ContainsKey($current)) {
                foreach ($child in $children[$current]) { $queue.Enqueue($child) }
            }
        }
        $total = [int64]0
        foreach ($entry in $snapshot) {
            if ($pids.Contains([int]$entry.ProcessId)) { $total += [int64]$entry.WorkingSetSize }
        }
        $peakBytes = [Math]::Max($peakBytes, $total)
        $sampleCount++
        Start-Sleep -Milliseconds $SampleIntervalMs
        $process.Refresh()
    }
    $process.WaitForExit()
    $exitCode = $process.ExitCode
} finally {
    $process.Dispose()
}

$stdout = if (Test-Path -LiteralPath $logPath) { Get-Content -Raw -LiteralPath $logPath } else { '' }
$stderr = if (Test-Path -LiteralPath $errorPath) { Get-Content -Raw -LiteralPath $errorPath } else { '' }
if ($exitCode -ne 0) {
    Write-Output $stdout
    Write-Error "Benchmark process failed with exit code $exitCode. $stderr"
}
if (-not (Test-Path -LiteralPath $outputPath -PathType Leaf)) {
    throw 'Benchmark exited successfully without producing its receipt.'
}

$receiptBytes = [System.IO.File]::ReadAllBytes($outputPath)
$receipt = [System.Text.Encoding]::UTF8.GetString($receiptBytes) | ConvertFrom-Json
$receipt | Add-Member -NotePropertyName process_tree -NotePropertyValue ([ordered]@{
    measurement = 'sum of Windows working sets for the benchmark Node process and its live descendants'
    peak_aggregate_working_set_bytes = $peakBytes
    samples = $sampleCount
    sample_interval_ms = $SampleIntervalMs
    elapsed_wall_seconds = [Math]::Round(([DateTimeOffset]::UtcNow - $startedAt).TotalSeconds, 3)
    root_pid = $endPid
    limitations = @(
        'A 500 ms sampler can miss short-lived peaks between observations.'
        'Working set includes shared pages and is not equivalent to private commit or incremental app-only RAM.'
        'One Windows host and one authored control do not qualify other device classes or field surveys.'
    )
})
$temporaryPath = "$outputPath.atomic-tmp"
try {
    $updated = "$($receipt | ConvertTo-Json -Depth 12)`n"
    [System.IO.File]::WriteAllText($temporaryPath, $updated, [System.Text.UTF8Encoding]::new($false))
    [System.IO.File]::Move($temporaryPath, $outputPath, $true)
} finally {
    if (Test-Path -LiteralPath $temporaryPath) { Remove-Item -LiteralPath $temporaryPath }
}

Write-Output $stdout
Write-Output ($receipt.process_tree | ConvertTo-Json -Depth 4)
Remove-Item -LiteralPath $logPath, $errorPath -Force -ErrorAction SilentlyContinue
