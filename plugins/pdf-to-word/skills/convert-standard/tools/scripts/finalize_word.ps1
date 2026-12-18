# Windows half of finalize.sh: Word updates the TOC, saves the docx and exports the PDF, through COM.
# usage (finalize.sh runs it): powershell.exe -NoProfile -ExecutionPolicy Bypass -File finalize_word.ps1
#          -Docx <in-place docx> -Pdf <pdf to write> [-PidFile <file>]
#
# The run uses a hidden Word instance of its own and quits only that instance.  Its process id goes to
# -PidFile as soon as it is known, so finalize.sh can end that instance (and only it) on a timeout.
# If no new Word process can be told apart (another Word started at the same moment), the script
# closes its own document but never quits or ends any Word process.
param(
    [Parameter(Mandatory = $true)][string]$Docx,
    [Parameter(Mandatory = $true)][string]$Pdf,
    [string]$PidFile = ""
)
$ErrorActionPreference = "Stop"

$wdAlertsNone = 0
$wdDoNotSaveChanges = 0
$wdExportFormatPDF = 17
$wdExportOptimizeForPrint = 0
$wdExportAllDocument = 0
$wdExportDocumentContent = 0
$wdExportCreateHeadingBookmarks = 1
$msoAutomationSecurityForceDisable = 3

function Get-WordIds { @(Get-Process -Name WINWORD -ErrorAction SilentlyContinue | ForEach-Object { $_.Id }) }

if (-not (Test-Path -LiteralPath $Docx)) { Write-Output "finalize_word.ps1: $Docx not found"; exit 1 }
$before = Get-WordIds
try {
    $word = New-Object -ComObject Word.Application
} catch {
    Write-Output "finalize_word.ps1: cannot start Microsoft Word through COM (Word.Application): $($_.Exception.Message)"
    exit 1
}
$new = @(Get-WordIds | Where-Object { $before -notcontains $_ })
$ownId = $null
if ($new.Count -eq 1) {
    $ownId = $new[0]
    if ($PidFile) { Set-Content -LiteralPath $PidFile -Value $ownId -Encoding Ascii }
} else {
    Write-Output "finalize_word.ps1: note: could not tell this run's Word process apart ($($new.Count) new); Word will not be quit"
}

$doc = $null
$rc = 0
try {
    if ($ownId -ne $null) {
        # settings of this run's own hidden instance only, never of a Word the user has open
        $word.Visible = $false
        $word.DisplayAlerts = $wdAlertsNone
        $word.AutomationSecurity = $msoAutomationSecurityForceDisable
    }
    # Open(FileName, ConfirmConversions, ReadOnly, AddToRecentFiles)
    $doc = $word.Documents.Open($Docx, $false, $false, $false)
    if ($doc.TablesOfContents.Count -gt 0) { $doc.TablesOfContents.Item(1).Update() }
    $doc.Save()
    # ExportAsFixedFormat(OutputFileName, ExportFormat, OpenAfterExport, OptimizeFor, Range, From, To,
    #                     Item, IncludeDocProps, KeepIRM, CreateBookmarks, DocStructureTags)
    $doc.ExportAsFixedFormat($Pdf, $wdExportFormatPDF, $false, $wdExportOptimizeForPrint, $wdExportAllDocument,
        1, 1, $wdExportDocumentContent, $true, $true, $wdExportCreateHeadingBookmarks, $true)
    if (-not (Test-Path -LiteralPath $Pdf)) { throw "Word did not write $Pdf" }
} catch {
    Write-Output "finalize_word.ps1: Word failed: $($_.Exception.Message)"
    $rc = 1
} finally {
    if ($doc -ne $null) {
        # Close and Quit take their arguments by reference from PowerShell ([ref]), or they fail
        try { $doc.Close([ref]$wdDoNotSaveChanges) } catch { Write-Output "finalize_word.ps1: closing the document failed: $($_.Exception.Message)" }
        [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($doc)
    }
    if ($ownId -ne $null) {
        try { $word.Quit([ref]$wdDoNotSaveChanges) } catch { Write-Output "finalize_word.ps1: quitting Word failed: $($_.Exception.Message)" }
    }
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($word)
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
    if ($ownId -ne $null) {
        # Word normally exits on Quit; end this run's own instance if it lingers
        $p = Get-Process -Id $ownId -ErrorAction SilentlyContinue
        if ($p -ne $null) {
            if (-not $p.WaitForExit(15000)) { Stop-Process -Id $ownId -Force -ErrorAction SilentlyContinue }
        }
    }
}
exit $rc
