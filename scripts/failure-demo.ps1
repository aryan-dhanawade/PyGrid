$ErrorActionPreference = 'Stop'

# Run this script from the PyGrid project root (the folder containing docker-compose.yml).
$ApiUrl = 'http://localhost:8000'
$InputFile = 'large.txt'
$Partitions = 64
$TimeoutSeconds = 180
$PollSeconds = 2

function Invoke-Compose {
    param([string[]]$ComposeArgs)
    & docker compose @ComposeArgs
    if ($LASTEXITCODE -ne 0) {
        throw "docker compose $($ComposeArgs -join ' ') failed with exit code $LASTEXITCODE"
    }
}

function Get-Job {
    param([string]$JobId)
    return Invoke-RestMethod -Method Get -Uri "$ApiUrl/api/jobs/$JobId" -TimeoutSec 10
}

function Get-Tasks {
    param([string]$JobId)
    return Invoke-RestMethod -Method Get -Uri "$ApiUrl/api/jobs/$JobId/tasks" -TimeoutSec 10
}

Write-Host "`n=== PyGrid worker failure demonstration ===" -ForegroundColor Cyan

if (-not (Test-Path 'docker-compose.yml')) {
    throw 'Run this script from the PyGrid project root, where docker-compose.yml is located.'
}

# The delay is deliberately configured only on worker-2 in docker-compose.yml.
Invoke-Compose @('up', '-d', 'worker-1', 'worker-2', 'worker-3')

$delay = (& docker compose exec -T worker-2 sh -c 'printf "%s" "$TASK_DELAY_SECONDS"').Trim()
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($delay) -or [double]$delay -le 0) {
    throw 'TASK_DELAY_SECONDS is not set to a positive value inside worker-2. Add TASK_DELAY_SECONDS: "15" to worker-2 in docker-compose.yml, then run docker compose up -d --build worker-2.'
}
Write-Host "worker-2 delay configured: $delay seconds" -ForegroundColor Green

# Generate the larger test input if it does not already exist.
if (-not (Test-Path "data/inputs/$InputFile")) {
    Write-Host 'Generating large.txt...'
    & python scripts/generate_sample.py
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path "data/inputs/$InputFile")) {
        throw 'Could not generate data/inputs/large.txt. Run: python scripts/generate_sample.py'
    }
}

# Wait for the API before submitting the job.
$health = $null
for ($i = 0; $i -lt 30; $i++) {
    try {
        $health = Invoke-RestMethod -Method Get -Uri "$ApiUrl/api/health" -TimeoutSec 3
        break
    } catch {
        Start-Sleep -Seconds 2
    }
}
if (-not $health -or $health.status -ne 'ok') {
    throw 'PyGrid API is not responding at http://localhost:8000. Check docker compose ps and API logs.'
}

# Capture a timestamp so old worker logs cannot trigger the crash.
$demoStarted = Get-Date
$since = $demoStarted.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')

Write-Host "Submitting $InputFile with $Partitions partitions..."
$body = @{ input_file = $InputFile; partitions = $Partitions } | ConvertTo-Json
$created = Invoke-RestMethod -Method Post -Uri "$ApiUrl/api/jobs" -ContentType 'application/json' -Body $body -TimeoutSec 20
$jobId = $created.job_id
if (-not $jobId) { throw 'The API did not return a job_id.' }
Write-Host "Job created: $jobId" -ForegroundColor Green

# Wait until worker-2 has definitely entered the artificial delay.
Write-Host 'Waiting for worker-2 to start a delayed task...'
$delaySeen = $false
$deadline = (Get-Date).AddSeconds(60)
while ((Get-Date) -lt $deadline) {
    $logs = & docker compose logs --since $since --no-color worker-2 2>&1 | Out-String
    if ($logs -match 'Simulating processing delay') {
        $delaySeen = $true
        break
    }

    $job = Get-Job $jobId
    if ($job.status -eq 'COMPLETED') {
        throw 'The job completed before worker-2 entered its delay. Check that worker-2 is receiving tasks and that TASK_DELAY_SECONDS is active.'
    }
    Start-Sleep -Milliseconds 500
}

if (-not $delaySeen) {
    Write-Host 'Recent worker-2 logs:' -ForegroundColor Yellow
    Invoke-Compose @('logs', '--tail=40', 'worker-2')
    throw 'Timed out waiting for worker-2 to log its simulated delay. No container was killed.'
}

Write-Host 'worker-2 is processing a task. Sending SIGKILL now...' -ForegroundColor Yellow
Invoke-Compose @('kill', '-s', 'SIGKILL', 'worker-2')
Write-Host 'worker-2 killed.' -ForegroundColor Red

# Wait for the coordinator to detect the missed heartbeat, retry the task,
# and complete the job using the remaining workers.
Write-Host 'Waiting for task recovery and job completion...'
$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
$job = $null
while ((Get-Date) -lt $deadline) {
    $job = Get-Job $jobId
    if ($job.status -eq 'COMPLETED' -or $job.status -eq 'FAILED') { break }
    Start-Sleep -Seconds $PollSeconds
}

$tasks = Get-Tasks $jobId
$retriedTasks = @($tasks | Where-Object { $_.attempt_count -ge 2 })
$recoveredTasks = @($retriedTasks | Where-Object { $_.status -eq 'COMPLETED' -and $_.assigned_worker_id -ne 'worker-2' })

Write-Host "`n=== Demo result ===" -ForegroundColor Cyan
Write-Host "Job: $jobId"
Write-Host "Status: $($job.status)"
Write-Host "Completed tasks: $($job.completed_tasks)/$($job.total_tasks)"
Write-Host "Tasks with 2+ attempts: $($retriedTasks.Count)"
Write-Host "Retried tasks completed by another worker: $($recoveredTasks.Count)"

if ($job.status -ne 'COMPLETED') {
    Write-Host 'Coordinator/API logs:' -ForegroundColor Yellow
    Invoke-Compose @('logs', '--tail=80', 'api')
    throw "The job did not complete successfully. Final status: $($job.status)."
}
if ($recoveredTasks.Count -lt 1) {
    Write-Host 'Task details:' -ForegroundColor Yellow
    $tasks | Format-Table partition_id, status, assigned_worker_id, attempt_count, last_error -AutoSize
    throw 'The job completed, but no completed task shows a retry on another worker. Inspect the task history and coordinator logs.'
}

$result = Invoke-RestMethod -Method Get -Uri "$ApiUrl/api/jobs/$jobId/result" -TimeoutSec 10
Write-Host "Final word count: $($result.total_words)"
Write-Host "Unique words: $($result.unique_words)"
Write-Host "`nSUCCESS: worker-2 was killed during processing, and the job completed after task retry." -ForegroundColor Green
Write-Host 'To restore worker-2, run: docker compose up -d worker-2'
