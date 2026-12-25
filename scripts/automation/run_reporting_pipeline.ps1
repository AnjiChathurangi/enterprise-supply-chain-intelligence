$ErrorActionPreference = "Stop"

$Root = (Resolve-Path "$PSScriptRoot\..\..").Path

$Python = Join-Path $Root ".venv\Scripts\python.exe"

$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"

$RunID = [guid]::NewGuid().ToString("N").Substring(0, 8)

$OutputDirectory = Join-Path `
    $Root "reports\automation\${Timestamp}_${RunID}"

Push-Location $Root

try {

    if (-not (Test-Path $Python)) {
        throw "Python virtual environment not found."
    }

    New-Item `
        -ItemType Directory `
        -Path $OutputDirectory `
        -Force | Out-Null

    Write-Host "IM APPAREL MANUFACTURING"
    Write-Host "Automated Reporting Pipeline"
    Write-Host "Started: $(Get-Date)"
    Write-Host ""

    # Generate Excel reporting files

    Write-Host "Generating Excel reports..."

    $ExcelOutput = Join-Path `
        $OutputDirectory "excel\IM_Operational_Reporting.xlsx"

    & $Python -m src.reporting.excel_report `
        --output $ExcelOutput

    if ($LASTEXITCODE -ne 0) {
        throw "Excel report generation failed."
    }

    # Generate Tableau and paginated reporting files

    Write-Host "Generating Tableau and paginated reports..."

    & $Python -m src.reporting.phase12_reports `
        --output-root $OutputDirectory

    if ($LASTEXITCODE -ne 0) {
        throw "Tableau and paginated report generation failed."
    }

    # Generate inventory exception alerts

    Write-Host "Generating inventory exception alerts..."

    $AlertOutput = Join-Path `
        $OutputDirectory "inventory\IM_Inventory_Alerts.csv"

    & $Python -m src.automation.inventory_alerts `
        --output $AlertOutput

    if ($LASTEXITCODE -ne 0) {
        throw "Inventory alert generation failed."
    }

    Write-Host ""
    Write-Host "AUTOMATED REPORTING: PASS"
    Write-Host "Output: $OutputDirectory"
    Write-Host "Completed: $(Get-Date)"

    exit 0

}
catch {

    Write-Error $_.Exception.Message -ErrorAction Continue

    Write-Host "AUTOMATED REPORTING: FAIL"

    exit 1

}
finally {

    Pop-Location

}