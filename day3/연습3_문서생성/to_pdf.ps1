# 폴더 안의 Word 파일(.docx)을 모두 PDF로 바꿉니다. 설치된 Microsoft Word를 화면 없이 사용합니다.
#
#   powershell -ExecutionPolicy Bypass -File to_pdf.ps1 -Src output\수료증2 -Dst output\수료증2_PDF
#   (확인용으로 앞 3개만: -Limit 3)

param(
    [string]$Src = "output\수료증2",
    [string]$Dst = "output\수료증2_PDF",
    [int]$Limit = 0
)

$srcDir = Join-Path $PSScriptRoot $Src
$dstDir = Join-Path $PSScriptRoot $Dst
New-Item -ItemType Directory -Force $dstDir | Out-Null

$files = @(Get-ChildItem $srcDir -Filter *.docx | Where-Object { $_.Name -notlike '~$*' } | Sort-Object Name)
if ($Limit -gt 0) { $files = @($files | Select-Object -First $Limit) }
Write-Output "변환: $($files.Count)개  $srcDir -> $dstDir"

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
$attached = $word.Documents.Count -gt 0   # 사용자가 쓰던 Word에 붙었으면 끝에 종료하지 않음

$ok = 0; $fail = 0
try {
    foreach ($f in $files) {
        # Word에는 꼭 [string]으로 넘김: PowerShell 래핑 값을 그대로 넘기면 PDF 저장에서 멈춤
        $pdf = [string](Join-Path $dstDir ($f.BaseName + ".pdf"))
        try {
            $doc = $word.Documents.Open([string]$f.FullName, $false, $true)
            $doc.ExportAsFixedFormat($pdf, 17)   # 17 = PDF
            $doc.Close($false)
            $ok++
        } catch {
            $fail++
            Write-Output "  [실패] $($f.Name): $($_.Exception.Message)"
        }
    }
} finally {
    if (-not $attached) { $word.Quit() }
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word)
}
Write-Output "완료 ${ok}개, 실패 ${fail}개"
if ($fail -gt 0) { exit 1 }
