param(
    [Parameter(Mandatory=$true)][string]$Document,
    [Parameter(Mandatory=$true)][string]$Pdf
)
$documentPath = (Resolve-Path -LiteralPath $Document).Path
$pdfPath = [System.IO.Path]::GetFullPath($Pdf)
New-Item -ItemType Directory -Force -Path ([System.IO.Path]::GetDirectoryName($pdfPath)) | Out-Null
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $opened = $word.Documents.Open($documentPath, $false, $false)
    $opened.Fields.Update() | Out-Null
    foreach ($toc in $opened.TablesOfContents) { $toc.Update() }
    $opened.Repaginate()
    $opened.Save()
    $opened.ExportAsFixedFormat($pdfPath, 17)
    Write-Output "Rendered revised SSDS with Microsoft Word"
    $opened.Close(0)
} finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
