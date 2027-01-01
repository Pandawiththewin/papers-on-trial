<#
Runs one paper, or a list of papers, on the licensed data. The owner starts this by hand, with Claude closed.

  open-vault.ps1 -Approve -Commit <commit>                          accept the engine at a commit
  open-vault.ps1 -Paper <paper-id> -Mode check -Commit <commit>     own-years statistics
  open-vault.ps1 -Paper <paper-id> -Mode sealed -Commit <commit>    the one monthly series
  open-vault.ps1 -Batch <file> -Commit <commit>                     several runs, one line each: <paper-id> check

In a batch the vault is opened once. Every run counts and is recorded like a single one, and one that
fails or is refused does not stop the rest. All reports leave together, after the last run.

Settings are read from wall.json next to this file. Use the copy installed outside the
repository, never the one inside it: docs/owner-setup.md explains why.
With -DryRun the vault is an ordinary folder and nothing on the PC is mounted or locked.
The report leaves the vault, and the drive is locked, a multiple of run_whole_minutes after the run
started. So the times of both say little about how long the paper's code took.

This script prints fixed sentences, names of files in the commit, the commit, and what the scan
of the repository found before the first run (rule, count, file). It never prints anything else that
it read from the vault.
#>
param(
    [string]$Paper = '',
    [ValidateSet('check', 'sealed')][string]$Mode = 'check',
    [string]$Batch = '',
    [Parameter(Mandatory = $true)][string]$Commit,
    [switch]$Approve,
    [switch]$DryRun,
    [string]$Config = (Join-Path $PSScriptRoot 'wall.json')
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2

$Results = @{
    0  = 'Report released. It is in the outbox.'
    10 = 'The release rules refused this run. The refusal report is in the outbox.'
    11 = 'The run stopped with an error. The report without values is in the outbox.'
    12 = 'STOP: the scanner found something in the outbox or the repository. Do not start Claude. See docs/owner-setup.md, "If something goes wrong".'
    13 = 'Nothing left the vault. The reason is in the run''s log, inside the vault. Do not paste it anywhere.'
    14 = 'Stopped before any run: the scanner found something in the repository. No run was counted. See docs/owner-setup.md, "If something goes wrong". A file with a code but no name is not part of the commit.'
    20 = 'Stopped: a Claude process is running. Close Claude completely and try again.'
    21 = 'Stopped: the engine does not match the approved lock file.'
    22 = 'Stopped: the commit cannot be used.'
    23 = 'Stopped: the settings file is missing something or does not fit this mode.'
    24 = 'Stopped: the vault could not be opened safely.'
    25 = 'Stopped: outgoing network access of the vault''s Python is not blocked.'
    26 = 'Stopped: not confirmed.'
    27 = 'Stopped: the batch file cannot be used. It needs 1 to 50 different lines, each a paper id, one space, and check or sealed.'
}
$script:Step = 'start'
$script:Opened = $false
$script:Day = (Get-Date).ToUniversalTime().ToString('yyyyMMdd', [System.Globalization.CultureInfo]::InvariantCulture)
$script:Released = ''  # the run id, once the release program may have written to the outbox

# A refusal with one of the codes above. Its text is the code only.
function Stop-Run([int]$Code) { throw [System.OperationCanceledException]::new([string]$Code) }

function Get-Setting($Settings, [string]$Name) {
    if ($Settings.PSObject.Properties.Name -notcontains $Name -or -not $Settings.$Name) { Stop-Run 23 }
    return [string]$Settings.$Name
}

# The runs the owner asked for. A line that is not exactly as expected stops everything, and only its number is shown.
function Read-Batch([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf) -or (Get-Item -LiteralPath $Path).Length -gt 10000) { Stop-Run 27 }
    $lines = @(Get-Content -LiteralPath $Path -Encoding UTF8)
    if ($lines.Count -lt 1 -or $lines.Count -gt 50) { Stop-Run 27 }
    $seen = @{}
    foreach ($number in 1..$lines.Count) {
        $line = $lines[$number - 1]
        if ($line -cnotmatch '^([a-z][a-z0-9_]{2,39}) (check|sealed)\z' -or $seen.ContainsKey($line)) {
            Write-Host "Line $number of the batch file is not usable."
            Stop-Run 27
        }
        $seen[$line] = $true
        [pscustomobject]@{ Paper = $Matches[1]; Mode = $Matches[2]; Id = ''; Code = 0 }
    }
}

function Get-Sha256([string]$Path) { return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }

function Test-ClaudeRunning {
    if ($DryRun) { return Test-Path -LiteralPath $script:ClaudeFlag }
    if ($env:CLAUDECODE -or $env:CLAUDE_CODE_CHILD_SESSION) { return $true }
    foreach ($process in Get-CimInstance Win32_Process) {
        if ($process.ProcessId -eq $PID) { continue }
        if ("$($process.Name) $($process.ExecutablePath) $($process.CommandLine)" -match 'claude') { return $true }
    }
    return $false
}

function Open-Vault {
    $script:Opened = $true  # set first, so a half-finished opening is closed again
    if ($DryRun) { Set-Content -LiteralPath (Join-Path $script:Vault 'OPEN') -Value 'open' -Encoding ascii; return }
    Mount-DiskImage -ImagePath $script:VaultFile | Out-Null
    $password = Read-Host -AsSecureString 'Vault password'
    Unlock-BitLocker -MountPoint $script:Drive -Password $password | Out-Null
    $volume = Get-BitLockerVolume -MountPoint $script:Drive
    if ($volume.AutoUnlockEnabled -or $volume.ProtectionStatus -ne 'On' -or $volume.LockStatus -ne 'Unlocked') { Stop-Run 24 }
}

function Close-Vault {
    if ($DryRun) { Remove-Item -LiteralPath (Join-Path $script:Vault 'OPEN') -ErrorAction SilentlyContinue; return }
    try { Lock-BitLocker -MountPoint $script:Drive -ForceDismount | Out-Null } catch { }
    try { Dismount-DiskImage -ImagePath $script:VaultFile | Out-Null } catch { }
    if (Test-Path -LiteralPath $script:Vault) {
        Write-Host 'WARNING: the vault is still open. Do not start Claude. Restart the PC now: that locks it.'
    }
}

# The commit's files, as git stores them. Never the working folder.
function Export-Commit([string]$Name, [string]$Target) {
    $sha = & $script:Git -C $script:Repository rev-parse --verify --quiet "$Name^{commit}"
    if ($LASTEXITCODE -ne 0 -or $sha -notmatch '^[0-9a-f]{40}$') { Stop-Run 22 }
    $listed = @(& $script:Git -C $script:Repository -c core.quotepath=off ls-tree -r --name-only $sha)
    if ($LASTEXITCODE -ne 0) { Stop-Run 22 }
    New-Item -ItemType Directory -Force -Path (Split-Path $Target) | Out-Null
    $archive = "$Target.zip"
    & $script:Git -C $script:Repository -c core.autocrlf=false archive --format=zip -o $archive $sha
    if ($LASTEXITCODE -ne 0) { Stop-Run 22 }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::ExtractToDirectory($archive, $Target)
    Remove-Item -LiteralPath $archive
    # Two git attributes can leave files out of an export or rewrite them. Then the code that runs
    # would not be the code that was read.
    $exported = @(Get-ChildItem -LiteralPath $Target -Recurse -File -Force)
    if ($exported.Count -ne $listed.Count) { Stop-Run 22 }
    $attributes = @($exported | Where-Object { $_.Name -eq '.gitattributes' })
    if ($attributes -and ($attributes | Select-String -Pattern 'export-ignore|export-subst' -Quiet)) { Stop-Run 22 }
    return $sha
}

function Get-Hashes([string]$Source, [string[]]$Folders) {
    $hashes = [ordered]@{}
    $files = @($Folders | ForEach-Object { Get-ChildItem -LiteralPath (Join-Path $Source $_) -Recurse -File -Force })
    foreach ($file in $files | Sort-Object FullName) {
        $hashes[$file.FullName.Substring($Source.Length + 1).Replace('\', '/')] = Get-Sha256 $file.FullName
    }
    return $hashes
}

# Everything the release program runs or reads its rules from: the whole engine and all rule files.
function Get-WallHashes([string]$Source) { return Get-Hashes $Source @('pot', 'protocol') }

# The same and all papers' code, as one text. Between two runs of a batch nothing in it may change.
function Get-SourceState([string]$Source) { return Get-Hashes $Source @('pot', 'protocol', 'cases') | ConvertTo-Json -Compress }

# The next free run id of the day the launcher was started: a date and a running number. Never a time of day, because how long a run
# takes depends on the paper's code. The ledger remembers ids whose work folder is gone.
function Get-NextRunId {
    foreach ($number in 1..999) {
        $id = 'r-{0}-{1:d3}' -f $script:Day, $number
        $taken = @((Join-Path $script:Vault "work\$id"), (Join-Path $script:Vault "gate\ledger\*\runs\$id"), (Join-Path $script:Outbox "$id.json"))
        if (-not ($taken | Where-Object { Test-Path -Path $_ })) { return $id }
    }
    Stop-Run 24
}

function Set-FileTimes($Item, [string]$Day) {
    $styles = [System.Globalization.DateTimeStyles]'AssumeUniversal, AdjustToUniversal'
    $midnight = [datetime]::ParseExact($Day, 'yyyyMMdd', [System.Globalization.CultureInfo]::InvariantCulture, $styles)
    $Item.CreationTimeUtc = $midnight
    $Item.LastWriteTimeUtc = $midnight
    $Item.LastAccessTimeUtc = $midnight
}

# Files in the outbox show the day of their run and no time. The folder shows the day of this run.
function Hide-OutboxTimes([string]$RunId) {
    if (-not (Test-Path -LiteralPath $script:Outbox)) { return }
    foreach ($file in Get-ChildItem -LiteralPath $script:Outbox -File -Force) {
        if ($file.Name -match '^r-([0-9]{8})-[0-9]{3}\.json(\.sig)?$') { Set-FileTimes $file $Matches[1] }
    }
    Set-FileTimes (Get-Item -LiteralPath $script:Outbox) $RunId.Substring(2, 8)
}

function Read-Lock {
    if (-not (Test-Path -LiteralPath $script:LockFile)) { return $null }
    return Get-Content -LiteralPath $script:LockFile -Raw -Encoding UTF8 | ConvertFrom-Json
}

# Names of files that differ between the lock file and a set of hashes.
function Compare-Lock($Lock, $Hashes) {
    $old = @{}
    if ($null -ne $Lock) { foreach ($entry in $Lock.files.PSObject.Properties) { $old[$entry.Name] = $entry.Value } }
    $names = @($old.Keys) + @($Hashes.Keys) | Sort-Object -Unique
    return $names | Where-Object { $old[$_] -ne $Hashes[$_] }
}

function Confirm-Typed([string]$Question, [string]$Expected) {
    if ($DryRun) { return }
    if ((Read-Host $Question) -cne $Expected) { Stop-Run 26 }
}

function ConvertTo-Argument([string]$Text) {
    if ($Text.EndsWith('\')) { $Text += '\' }  # a single backslash before the closing quote would swallow it
    return '"' + $Text + '"'
}

# Start the vault's Python with no console and a bare environment.
function Start-VaultPython([string[]]$Arguments, [string]$Temp) {
    New-Item -ItemType Directory -Force -Path $Temp | Out-Null
    $start = New-Object System.Diagnostics.ProcessStartInfo
    $start.FileName = $script:Python
    $start.Arguments = ($Arguments | ForEach-Object { ConvertTo-Argument $_ }) -join ' '
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.WorkingDirectory = $Temp
    $start.EnvironmentVariables.Clear()
    $system = Join-Path $env:SystemRoot 'System32'
    $start.EnvironmentVariables['SystemRoot'] = $env:SystemRoot
    $start.EnvironmentVariables['ProgramData'] = $env:ProgramData  # Windows' ssh-keygen does not start without it
    $start.EnvironmentVariables['PATH'] = "$system;$system\OpenSSH"
    foreach ($name in 'TEMP', 'TMP', 'HOME', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA') { $start.EnvironmentVariables[$name] = $Temp }
    return [System.Diagnostics.Process]::Start($start)
}

# The firewall rule must exist, and a connection attempt by the vault's Python must fail.
function Assert-NetworkBlocked([string]$Temp) {
    if ($DryRun) { return }
    $rules = @(Get-NetFirewallRule -DisplayName 'pot vault python' -ErrorAction SilentlyContinue |
            Where-Object { $_.Direction -eq 'Outbound' -and $_.Action -eq 'Block' -and $_.Enabled -eq 'True' -and $_.Profile -eq 'Any' } |
            Get-NetFirewallApplicationFilter | Where-Object { $_.Program -eq $script:Python })
    if ($rules.Count -eq 0) { Stop-Run 25 }
    $attempt = Start-VaultPython @('-I', '-c', "import socket; socket.create_connection(('1.1.1.1', 443), 5)") $Temp
    $attempt.WaitForExit()
    if ($attempt.ExitCode -eq 0) { Stop-Run 25 }
}

# Wait until the time since the start is a whole multiple of the step. Stops at once if Claude appears.
function Wait-WholeStep($Clock) {
    $step = 1000 * $script:StepSeconds
    $end = $step * [math]::Ceiling($Clock.ElapsedMilliseconds / $step)
    while (($left = $end - $Clock.ElapsedMilliseconds) -gt 0) {
        if (Test-ClaudeRunning) { Stop-Run 20 }
        Start-Sleep -Milliseconds ([math]::Min(1000, $left))
    }
}

# Run one part of the release program, and stop it if Claude appears.
function Invoke-ReleaseProgram([string]$Source, [string[]]$Arguments, [string]$Temp) {
    $process = Start-VaultPython (@('-I', '-B', (Join-Path $Source 'pot\vault\run.py')) + $Arguments) $Temp
    while (-not $process.WaitForExit(1000)) {
        if (Test-ClaudeRunning) {
            & "$env:SystemRoot\System32\taskkill.exe" /PID $process.Id /T /F | Out-Null
            $process.WaitForExit()
            Stop-Run 20
        }
    }
    return $process.ExitCode
}

# Scan the repository before the first run. A finding stops the session here, so no run is spent on it and
# whatever the scan at the end finds is new. Nothing licensed has been read yet.
function Assert-CleanRepository([string]$Source, [string]$RunId) {
    $folder = Join-Path $script:Vault "work\$RunId"
    $code = Invoke-ReleaseProgram $Source @('before', $script:Vault, $Source, $script:Repository, $RunId) (Join-Path $folder 'before')
    if ($code -eq 0) { return }
    if ($code -ne 14) { Stop-Run 13 }
    Get-Content -LiteralPath (Join-Path $folder 'before.txt') -TotalCount 20 |
        Where-Object { $_ -cmatch '^[0-9]+: [a-z-]+ \([0-9]+\) path [0-9a-f]{8}( [A-Za-z0-9_./ -]+)?\z' } |
        ForEach-Object { Write-Host $_ }
    Stop-Run 14
}

# One paper up to the signed report, which stays in the vault.
function Invoke-Run([string]$Source, [string]$Paper, [string]$Mode, [string]$RunId, [string]$Sha) {
    $arguments = @('stage', $script:Vault, $Source, $Paper, $Mode, $RunId, $Sha, (Get-Sha256 $script:LockFile))
    return Invoke-ReleaseProgram $Source $arguments (Join-Path $script:Vault "work\$RunId\temp")
}

# Copy the reports of the finished runs to the outbox. The release program waits for a whole step before it
# writes there. If it did not get that far, this waits, so that the drive is locked on a whole step anyway.
function Send-Reports([string]$Source, [string[]]$RunIds, $Clock, [long]$Started) {
    $code = 0
    if ($RunIds.Count -gt 0) {
        $script:Released = $RunIds[0]
        $arguments = @('send', $script:Vault, $Source, $script:Outbox, $script:Repository, "$Started", "$($script:StepSeconds)") + $RunIds
        $code = Invoke-ReleaseProgram $Source $arguments (Join-Path $script:Vault "work\$($RunIds[0])\temp")
        $late = $Clock.Elapsed.TotalSeconds % $script:StepSeconds
        if (($code -eq 0 -or $code -eq 12) -and $late -lt $script:StepSeconds / 5) { return $code }
    }
    Wait-WholeStep $Clock
    return $code
}

$code = 1
$clock = $null  # runs from the start of the first paper on
try {
    $script:Step = 'reading the settings'
    $settings = Get-Content -LiteralPath $Config -Raw -Encoding UTF8 | ConvertFrom-Json
    $names = $settings.PSObject.Properties.Name
    $script:Repository = Get-Setting $settings 'repository'
    $script:Outbox = Get-Setting $settings 'outbox'
    $minutes = Get-Setting $settings 'run_whole_minutes'
    if ($minutes -notmatch '^[1-9][0-9]{0,2}$') { Stop-Run 23 }
    $script:StepSeconds = 60 * [int]$minutes
    if ($DryRun) {
        if ($names -contains 'vault_file') { Stop-Run 23 }
        $script:Vault = Get-Setting $settings 'vault_folder'
        $script:Python = Get-Setting $settings 'python'
        $script:ClaudeFlag = Get-Setting $settings 'claude_flag'
        $script:StepSeconds = [int](Get-Setting $settings 'seconds_per_minute') * [int]$minutes  # tests cannot wait for minutes
    }
    else {
        if ($names -contains 'vault_folder' -or $names -contains 'claude_flag' -or $names -contains 'seconds_per_minute') { Stop-Run 23 }
        $script:VaultFile = Get-Setting $settings 'vault_file'
        $script:Drive = Get-Setting $settings 'drive'
        if ($script:Drive -notmatch '^[D-Z]:$') { Stop-Run 23 }
        $script:Vault = "$($script:Drive)\"
        $script:Python = Join-Path $script:Vault 'python\python.exe'
    }
    $runs = @()
    if ($Batch) {
        if ($Approve -or $Paper -or $PSBoundParameters.ContainsKey('Mode')) { Stop-Run 23 }
        $runs = @(Read-Batch $Batch)
    }
    elseif (-not $Approve) {
        if ($Paper -cnotmatch '^[a-z][a-z0-9_]{2,39}\z') { Stop-Run 23 }
        $runs = @([pscustomobject]@{ Paper = $Paper; Mode = $Mode; Id = ''; Code = 0 })
    }
    $script:Git = (Get-Command git -CommandType Application | Select-Object -First 1).Source
    $script:LockFile = Join-Path $script:Vault 'gate\wall.lock.json'

    $script:Step = 'looking for Claude'
    if (Test-ClaudeRunning) { Stop-Run 20 }

    $script:Step = 'opening the vault'
    Open-Vault

    $script:Step = 'exporting the commit'
    $runId = Get-NextRunId
    $source = Join-Path $script:Vault "work\$runId\source"
    $sha = Export-Commit $Commit $source

    $script:Step = 'checking the engine'
    $lock = Read-Lock
    $hashes = Get-WallHashes $source
    $changed = @(Compare-Lock $lock $hashes)
    $launcher = Get-Sha256 $PSCommandPath
    Write-Host "Commit $sha"
    if ($Approve) {
        # The launcher that checks the engine must be the one from the same commit.
        if ((Get-Sha256 (Join-Path $source 'tools\open-vault.ps1')) -ne $launcher) { Stop-Run 21 }
        Write-Host "$($changed.Count) engine files differ from the last approval:"
        $changed | ForEach-Object { Write-Host "  $_" }
        Confirm-Typed 'Type "approve" if you have read these changes' 'approve'
        $new = [ordered]@{ commit = $sha; launcher = $launcher; files = $hashes }
        New-Item -ItemType Directory -Force -Path (Split-Path $script:LockFile) | Out-Null
        [System.IO.File]::WriteAllText($script:LockFile, ($new | ConvertTo-Json))
        Write-Host 'Approved.'
        $code = 0
    }
    else {
        if ($null -eq $lock -or $changed.Count -gt 0 -or $lock.launcher -ne $launcher) { Stop-Run 21 }
        foreach ($run in $runs) {
            if (-not (Test-Path -LiteralPath (Join-Path $source "cases\$($run.Paper)\signal.py"))) { Stop-Run 22 }
        }
        foreach ($run in $runs) {
            $run.Id = if ($run -eq $runs[0]) { $runId } else { Get-NextRunId }
            New-Item -ItemType Directory -Force -Path (Join-Path $script:Vault "work\$($run.Id)") | Out-Null  # taken from now on
            Write-Host "Paper $($run.Paper), mode $($run.Mode). The code that will run is cases/$($run.Paper)/signal.py at this commit."
        }
        Assert-NetworkBlocked (Join-Path $script:Vault "work\$runId\temp")
        $script:Step = 'scanning the repository'
        Assert-CleanRepository $source $runId
        if ($Batch) { Confirm-Typed "Type `"run $($runs.Count)`" to start these $($runs.Count) runs" "run $($runs.Count)" }
        else { Confirm-Typed 'Type the paper id to start' $Paper }

        $script:Step = 'running the release program'
        $clock = [System.Diagnostics.Stopwatch]::StartNew()
        $started = [System.DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
        $state = Get-SourceState $source
        foreach ($run in $runs) {
            if ($run -ne $runs[0] -and (Get-SourceState $source) -cne $state) {
                Wait-WholeStep $clock
                Stop-Run 21
            }
            $run.Code = Invoke-Run $source $run.Paper $run.Mode $run.Id $sha
        }
        $ready = @($runs | Where-Object { $_.Code -in 0, 10, 11 } | ForEach-Object { $_.Id })
        $sent = Send-Reports $source $ready $clock $started
        # The worst news decides the exit code: a finding, then a run that left nothing, then how a single run ended.
        $codes = @($runs | ForEach-Object { $_.Code }) + $sent
        $code = if ($codes -contains 12) { 12 }
        elseif ($sent -ne 0) { $sent }
        elseif (-not $Batch) { $runs[0].Code }
        elseif ($ready.Count -lt $runs.Count) { 13 }
        else { 0 }
        foreach ($run in $runs) {
            $text = 'The release program ended without a result. Its log is in the vault.'
            if ($Results.ContainsKey($run.Code)) { $text = $Results[$run.Code] }
            if ($Batch) { Write-Host "$($run.Id) $($run.Paper) $($run.Mode): $text" }
            elseif ($code -eq $run.Code) { Write-Host $text }
        }
        if ($sent -ne 0) { Write-Host $(if ($Results.ContainsKey($sent)) { $Results[$sent] } else { $Results[13] }) }
        if ($Batch) { Write-Host 'The batch has finished.' }
    }
}
catch [System.OperationCanceledException] {
    $code = [int]$_.Exception.Message
    Write-Host $Results[$code]
}
catch {
    # The error's own text could quote a path or a value, so only the step is named.
    $code = 1
    if ($clock) { try { Wait-WholeStep $clock } catch { Write-Host 'Claude is running.' } }
    Write-Host "Stopped by an unexpected error while $($script:Step)."
}
finally {
    try { if ($script:Released) { Hide-OutboxTimes $script:Released } }
    catch { Write-Host 'WARNING: the times of the files in the outbox could not be set. They can show how long the run took.' }
    if ($script:Opened) { Close-Vault }
}
exit $code
