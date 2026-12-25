$w=New-Object -ComObject Word.Application
$w.Visible=$false
$w.DisplayAlerts=0
try{
$f=Join-Path (Get-Location) 'Bao-cao.docx'
$d=$w.Documents.Open($f,$false,$true)
$d.ExportAsFixedFormat((Join-Path (Get-Location) 'Bao-cao.pdf'),17)
$d.Close(0)
}finally{$w.Quit()}
