[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$ManifestPath,

    [Parameter(Mandatory = $true)]
    [string]$RootPath,

    [Parameter(Mandatory = $true)]
    [string]$RunId,

    [string]$PythonExe = "python",

    [switch]$UseS4U,

    [switch]$CloudRunner,

    [switch]$ExpectedIdempotentReuse,

    [ValidateRange(30, 900)]
    [int]$TimeoutSeconds = 360
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

function ConvertTo-WindowsArgument([string]$Value) {
    if ($null -eq $Value -or $Value.Contains([char]13) -or $Value.Contains([char]10)) {
        throw "ARGUMENT_INVALID"
    }

    $builder = New-Object System.Text.StringBuilder
    [void]$builder.Append('"')
    $slashes = 0
    foreach ($character in $Value.ToCharArray()) {
        if ($character -eq '\') {
            $slashes++
            continue
        }
        if ($character -eq '"') {
            [void]$builder.Append(('\' * (2 * $slashes + 1)))
            [void]$builder.Append('"')
            $slashes = 0
            continue
        }
        if ($slashes -gt 0) {
            [void]$builder.Append(('\' * $slashes))
            $slashes = 0
        }
        [void]$builder.Append($character)
    }
    if ($slashes -gt 0) {
        [void]$builder.Append(('\' * (2 * $slashes)))
    }
    [void]$builder.Append('"')
    return $builder.ToString()
}

function Assert-NotReparsePoint([string]$Path, [string]$Code) {
    if (Test-Path -LiteralPath $Path) {
        $item = Get-Item -LiteralPath $Path -Force
        if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw $Code
        }
    }
}

function Write-JsonCreateOnly([string]$Path, [object]$Value) {
    $parent = Split-Path -Parent $Path
    if (-not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    Assert-NotReparsePoint $parent "RECEIPT_DIRECTORY_LINKED"
    Assert-NotReparsePoint $Path "RECEIPT_PATH_LINKED"

    $json = ($Value | ConvertTo-Json -Depth 20) + [Environment]::NewLine
    $bytes = [System.Text.UTF8Encoding]::new($false).GetBytes($json)
    $stream = [System.IO.File]::Open(
        $Path,
        [System.IO.FileMode]::CreateNew,
        [System.IO.FileAccess]::Write,
        [System.IO.FileShare]::None
    )
    try {
        $stream.Write($bytes, 0, $bytes.Length)
        $stream.Flush($true)
    }
    finally {
        $stream.Dispose()
    }
}

function Get-Sha256([string]$Path) {
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Assert-ReceiptBinding(
    [object]$Manifest,
    [object]$MainReceipt,
    [object]$RunReceipt,
    [string]$ExpectedEnvironment,
    [string]$ExpectedRunId,
    [string]$ExpectedManifestSha,
    [bool]$ExpectReuse
) {
    if ($MainReceipt.status -ne "PASS" -or $MainReceipt.source_sync_pass -ne $true) {
        throw "SOURCE_SYNC_RECEIPT_NOT_PASS"
    }
    if ($MainReceipt.protected_repo_read -ne $false -or
        $MainReceipt.local_code_sync_pass -ne $false -or
        $MainReceipt.product_e2e_pass -ne $false -or
        $MainReceipt.e2e_pass -ne $false) {
        throw "SOURCE_SYNC_RECEIPT_AUTHORITY_INVALID"
    }
    if ($MainReceipt.store_submission_allowed -ne $false -or
        $MainReceipt.certification_allowed -ne $false -or
        $MainReceipt.publish_allowed -ne $false) {
        throw "SOURCE_SYNC_RECEIPT_STORE_GUARD_INVALID"
    }
    if ($MainReceipt.execution_environment -ne $ExpectedEnvironment -or
        $MainReceipt.manifest_sha256 -ne $ExpectedManifestSha -or
        $MainReceipt.source_sha_count -ne 1 -or
        @($MainReceipt.products).Count -ne 1) {
        throw "SOURCE_SYNC_RECEIPT_MANIFEST_OR_COUNT_MISMATCH"
    }

    $expectedBySlug = @{}
    foreach ($product in $Manifest.products) {
        $expectedBySlug[$product.slug] = $product
    }
    $seen = @{}
    foreach ($record in $MainReceipt.products) {
        if (-not $expectedBySlug.ContainsKey([string]$record.slug) -or $seen.ContainsKey([string]$record.slug)) {
            throw "SOURCE_SYNC_RECEIPT_PRODUCT_SET_MISMATCH"
        }
        $seen[[string]$record.slug] = $true
        $expected = $expectedBySlug[[string]$record.slug]
        if ($record.product -ne $expected.product -or
            $record.repository -ne $expected.repository -or
            $record.branch -ne $expected.branch -or
            $record.expected_source_sha -ne $expected.source_sha -or
            $record.remote_branch_sha -ne $expected.source_sha -or
            $record.fetched_sha -ne $expected.source_sha -or
            $record.measured_source_sha -ne $expected.source_sha -or
            $record.checkout_mode -ne "DETACHED_EXACT_SHA" -or
            $record.worktree_clean -ne $true) {
            throw "SOURCE_SYNC_RECEIPT_EXACT_SOURCE_MISMATCH"
        }
    }
    if ($seen.Count -ne 1) {
        throw "SOURCE_SYNC_RECEIPT_PRODUCT_SET_MISMATCH"
    }

    if ($RunReceipt.status -ne "PASS" -or
        $RunReceipt.run_id -ne $ExpectedRunId -or
        $RunReceipt.execution_environment -ne $ExpectedEnvironment -or
        $RunReceipt.source_sync_pass -ne $true -or
        $RunReceipt.protected_repo_read -ne $false -or
        $RunReceipt.local_code_sync_pass -ne $false -or
        $RunReceipt.source_sha_count -ne 1 -or
        $RunReceipt.product_e2e_pass -ne $false -or
        $RunReceipt.e2e_pass -ne $false -or
        $RunReceipt.idempotent_reuse -ne $ExpectReuse) {
        throw "SOURCE_SYNC_RUN_RECEIPT_INVALID"
    }
    $expectedShas = @($Manifest.products | ForEach-Object { $_.source_sha })
    $actualShas = @($RunReceipt.source_shas)
    if ($actualShas.Count -ne 1) {
        throw "SOURCE_SYNC_RUN_RECEIPT_SHA_COUNT_INVALID"
    }
    for ($index = 0; $index -lt 1; $index++) {
        if ($actualShas[$index] -ne $expectedShas[$index]) {
            throw "SOURCE_SYNC_RUN_RECEIPT_SHA_ORDER_INVALID"
        }
    }
}

if ($RunId -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]{7,79}$') {
    throw "RUN_ID_INVALID"
}

$repoRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
if (-not [System.IO.Path]::IsPathRooted($ManifestPath)) {
    $ManifestPath = Join-Path $repoRoot $ManifestPath
}
$ManifestPath = [System.IO.Path]::GetFullPath($ManifestPath)
$RootPath = [System.IO.Path]::GetFullPath($RootPath)
Assert-NotReparsePoint $ManifestPath "MANIFEST_LINKED"
Assert-NotReparsePoint $RootPath "SYNC_ROOT_LINKED"
if (-not (Test-Path -LiteralPath $ManifestPath -PathType Leaf)) {
    throw "MANIFEST_MISSING"
}

$pythonCommand = Get-Command $PythonExe -ErrorAction Stop
$pythonPath = [System.IO.Path]::GetFullPath($pythonCommand.Source)
if (-not (Test-Path -LiteralPath $pythonPath -PathType Leaf)) {
    throw "PYTHON_EXECUTABLE_MISSING"
}

$manifest = Get-Content -LiteralPath $ManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
if (@($manifest.products).Count -ne 1 -or $manifest.products[0].slug -ne "offline-notes-canary" -or $manifest.products[0].repository -ne "shihuiarenjinba-png/AI-App-Factory") {
    throw "MANIFEST_PRODUCT_SCOPE_INVALID"
}
foreach ($field in @("identity_read", "package_bytes", "store_write", "protected_repo_read", "product_source_write", "main_release_write", "merge", "force_push")) {
    if ($manifest.safety.$field -ne $false) { throw "MANIFEST_SAFETY_POLICY_INVALID" }
}
$manifestSha = Get-Sha256 $ManifestPath
$isCloud = $CloudRunner.IsPresent -or ($env:GITHUB_ACTIONS -eq "true")
$expectedEnvironment = if ($isCloud) { "GITHUB_ACTIONS" } else { "LOCAL_WORKSTATION" }
$logonType = if ($UseS4U.IsPresent) { "S4U" } else { "Interactive"}
$currentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$taskName = "FAH-LocalCodeSync-" + $RunId
$taskName = $taskName -replace '[^A-Za-z0-9._-]', '-'
if ($taskName.Length -gt 200) {
    throw "TASK_NAME_TOO_LONG"
}

$mainReceiptPath = Join-Path $RootPath ".local-code-sync\receipt.json"
$runReceiptPath = Join-Path $RootPath (".local-code-sync\runs\" + $RunId + ".json")
$schedulerReceiptDirectory = Join-Path $RootPath ".local-code-sync\scheduler-runs"
$schedulerReceiptPath = Join-Path $schedulerReceiptDirectory ($RunId + ".json")
$registered = $false
$receiptWritten = $false

try {
    if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
        throw "TASK_NAME_ALREADY_EXISTS"
    }

    $pythonArguments = @(
        "-m",
        "scripts.local_code_sync",
        "sync",
        "--manifest",
        $ManifestPath,
        "--root",
        $RootPath,
        "--run-id",
        $RunId
    )
    if ($CloudRunner.IsPresent) {
        $pythonArguments += "--cloud-runner"
    }
    $argumentLine = ($pythonArguments | ForEach-Object { ConvertTo-WindowsArgument ([string]$_) }) -join " "

    $action = New-ScheduledTaskAction -Execute $pythonPath -Argument $argumentLine -WorkingDirectory $repoRoot
    $scheduledAt = (Get-Date).AddMinutes(2)
    $trigger = New-ScheduledTaskTrigger -Once -At $scheduledAt
    $principal = New-ScheduledTaskPrincipal -UserId $currentUser -LogonType $logonType -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 8) -MultipleInstances IgnoreNew -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description "One-shot exact-source local code sync; no package, Identity, or Store authority." | Out-Null
    $registered = $true

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    $completed = $false
    $taskInfo = $null
    $taskState = "UNKNOWN"

    do {
        Start-Sleep -Seconds 2
        $taskInfo = Get-ScheduledTaskInfo -TaskName $taskName
        $taskState = [string](Get-ScheduledTask -TaskName $taskName).State
        $hasRun = ($taskInfo.LastRunTime -gt [datetime]::MinValue) -and
                  ($taskInfo.LastRunTime -ge $scheduledAt.AddSeconds(-5))
        if ($hasRun -and $taskState -ne "Running") {
            $completed = $true
            break
        }
    } while ((Get-Date) -lt $deadline)

    if (-not $completed) {
        throw "TASK_SCHEDULER_EXECUTION_TIMEOUT"
    }
    if ([int]$taskInfo.LastTaskResult -ne 0) {
        throw ("TASK_SCHEDULER_LAST_RESULT_" + [string]$taskInfo.LastTaskResult)
    }
    if ($taskState -ne "Ready") {
        throw "TASK_SCHEDULER_STATE_NOT_READY"
    }

    Assert-NotReparsePoint $mainReceiptPath "MAIN_RECEIPT_LINKED"
    Assert-NotReparsePoint $runReceiptPath "RUN_RECEIPT_LINKED"
    if (-not (Test-Path -LiteralPath $mainReceiptPath -PathType Leaf) -or
        -not (Test-Path -LiteralPath $runReceiptPath -PathType Leaf)) {
        throw "SOURCE_SYNC_RECEIPT_MISSING"
    }

    $mainReceipt = Get-Content -LiteralPath $mainReceiptPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $runReceipt = Get-Content -LiteralPath $runReceiptPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $expectReuse = $ExpectedIdempotentReuse.IsPresent
    Assert-ReceiptBinding -Manifest $manifest -MainReceipt $mainReceipt -RunReceipt $runReceipt -ExpectedEnvironment $expectedEnvironment -ExpectedRunId $RunId -ExpectedManifestSha $manifestSha -ExpectReuse $expectReuse

    $mainReceiptSha = Get-Sha256 $mainReceiptPath
    $runReceiptSha = Get-Sha256 $runReceiptPath
    $localPass = (-not $isCloud) -and
                 ($expectedEnvironment -eq "LOCAL_WORKSTATION") -and
                 ($mainReceipt.execution_environment -eq "LOCAL_WORKSTATION") -and
                 ([int]$taskInfo.LastTaskResult -eq 0)

    $receipt = [ordered]@{
        schema_version = 1
        record_type = "LOCAL_CODE_SYNC_SCHEDULER_RECEIPT"
        status = "PASS"
        run_id = $RunId
        execution_environment = $expectedEnvironment
        task_scheduler_pass = $true
        task_name = $taskName
        task_principal = $currentUser
        task_logon_type = $logonType
        task_trigger_type = "SCHEDULED_ONCE"
        task_scheduled_time_utc = $scheduledAt.ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
        task_state_after_completion = $taskState
        task_last_result = [int]$taskInfo.LastTaskResult
        task_last_run_time_utc = $taskInfo.LastRunTime.ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
        manifest_sha256 = $manifestSha
        main_receipt_sha256 = $mainReceiptSha
        run_receipt_sha256 = $runReceiptSha
        source_sync_pass = $true
        protected_repo_read = $false
        source_sha_count = 1
        products = @($mainReceipt.products)
        idempotent_reuse = [bool]$runReceipt.idempotent_reuse
        local_code_sync_pass = [bool]$localPass
        product_e2e_pass = $false
        e2e_pass = $false
        store_submission_allowed = $false
        certification_allowed = $false
        publish_allowed = $false
    }
    Write-JsonCreateOnly $schedulerReceiptPath $receipt
    $receiptWritten = $true
    Write-Output (($receipt | ConvertTo-Json -Depth 20 -Compress))
}
catch {
    if (-not $receiptWritten -and $RootPath -and $RunId) {
        try {
            $holdReceipt = [ordered]@{
                schema_version = 1
                record_type = "LOCAL_CODE_SYNC_SCHEDULER_RECEIPT"
                status = "HOLD"
                run_id = $RunId
                execution_environment = $expectedEnvironment
                task_scheduler_pass = $false
                reason = "LOCAL_CODE_SYNC_TASK_FAILED"
                local_code_sync_pass = $false
                product_e2e_pass = $false
                e2e_pass = $false
                store_submission_allowed = $false
                certification_allowed = $false
                publish_allowed = $false
            }
            Write-JsonCreateOnly $schedulerReceiptPath $holdReceipt
        }
        catch {
            # Preserve the original failure; never overwrite an existing receipt.
        }
    }
    throw
}
finally {
    if ($registered) {
        Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
    }
}
