# Run from the existing Windows project; captures evidence without rebuilding databases.
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path "$PSScriptRoot\..\..").Path
$Python = Join-Path $Root ".venv\Scripts\python.exe"
$Sqlcmd = (Get-Command sqlcmd -ErrorAction Stop).Source
$RunID = (Get-Date -Format "yyyyMMdd_HHmmss") + "_" + [guid]::NewGuid().ToString("N").Substring(0,8)
$Output = Join-Path $Root "reports\validation\$RunID"
if (-not (Test-Path $Python)) { throw "Python virtual environment missing." }
New-Item -ItemType Directory -Path $Output -ErrorAction Stop | Out-Null
$Results = New-Object System.Collections.Generic.List[object]

function Invoke-Gate {
    param([string]$Name,[string]$Executable,[string[]]$Arguments)
    $Watch = [System.Diagnostics.Stopwatch]::StartNew()
    Write-Host "`nRunning $Name..."
    $Log = Join-Path $Output "$Name.log"
    # Native processes may emit warnings on stderr. Decide by process exit code, not stderr alone.
    $Previous = $ErrorActionPreference
    $ExitCode = 1
    try {
        $ErrorActionPreference = "Continue"
        & $Executable @Arguments 2>&1 | Tee-Object -FilePath $Log
        $ExitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $Previous
        $Watch.Stop()
        $Results.Add([pscustomobject]@{
            Gate=$Name; ExitCode=$ExitCode
            Status=if ($ExitCode -eq 0) {"PASS"} else {"FAIL"}
            DurationSeconds=[math]::Round($Watch.Elapsed.TotalSeconds,2)
        })
        $Results | Export-Csv (Join-Path $Output "validation_summary.csv") -NoTypeInformation
    }
    if ($ExitCode -ne 0) { throw "$Name failed (exit code $ExitCode). Review $Log." }
}

Push-Location $Root
try {
    Invoke-Gate -Name "regression" -Executable $Python -Arguments @(
        "-m","pytest","tests","-q","--junitxml",(Join-Path $Output "pytest_results.xml")
    )
    # Run after tests, so unexpected persistent writes are detected.
    Invoke-Gate -Name "operational_database" -Executable $Python -Arguments @(
        "-m","src.database.database_validator"
    )
    Invoke-Gate -Name "warehouse_reconciliation" -Executable $Sqlcmd -Arguments @(
        "-S","localhost","-E","-C","-b","-t","900",
        "-i","sql/validation/01_final_warehouse_checks.sql"
    )
    $Artifacts = @(
        "reports/powerbi/import/IM_Monthly_Performance.pbip",
        "reports/excel/IM_Operational_Reporting.xlsx",
        "reports/excel/IM_Operational_Reporting_dashboard.html",
        "reports/tableau/IM_Monthly_Performance.csv",
        "reports/paginated/IM_Monthly_Performance.rdl",
        "reports/paginated/IM_Monthly_Performance_2025.pdf",
        "apps/powerapps/IM_Purchase_Requisition_Manager.msapp"
    )
    $Artifacts | ForEach-Object {
        [pscustomobject]@{Path=$_; Present=[bool](Test-Path -LiteralPath $_ -PathType Leaf)}
    } | Export-Csv (Join-Path $Output "artifact_inventory.csv") -NoTypeInformation
    Write-Host "`nAUTOMATED FINAL VALIDATION: PASS"
    Write-Host "Review artifact_inventory.csv and complete manual UAT before final project sign-off."
    Write-Host "Evidence: $Output"
}
finally {
    Pop-Location
}
