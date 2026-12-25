param(
    [string]$DocxPath = "D:\ChatGPt\Hệ thống thông tin không gian\Bao-cao.docx",
    [string]$PdfPath = "D:\ChatGPt\Hệ thống thông tin không gian\Bao-cao.pdf"
)
$ErrorActionPreference = "Stop"
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($DocxPath)
    # Update all fields (TOC, PAGE, etc.) and compact TOC styles so TOC fits cleanly on 1 page
    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    foreach ($sn in @("TOC 1", "TOC 2", "TOC 3")) {
        try {
            $st = $doc.Styles.Item($sn)
            $st.Font.Name = "Arial"
            $st.Font.Size = if ($sn -eq "TOC 1") { 9.2 } else { 8.6 }
            $st.ParagraphFormat.SpaceBefore = if ($sn -eq "TOC 1") { 3 } else { 0.5 }
            $st.ParagraphFormat.SpaceAfter = if ($sn -eq "TOC 1") { 1 } else { 0.5 }
            $st.ParagraphFormat.LineSpacingRule = 0
        } catch {}
    }
    $doc.Fields.Update() | Out-Null
    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) { $toc.UpdatePageNumbers() }
    $doc.Save()
    $doc.ExportAsFixedFormat($PdfPath, 17)
    Write-Output "Exported PDF: $PdfPath (Pages=$($doc.ComputeStatistics(2)))"
} finally {
    if ($doc) { $doc.Close($false) }
    $word.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($word) | Out-Null
}
