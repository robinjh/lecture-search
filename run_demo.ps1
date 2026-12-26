param(
 [string]$Python='python',
 [string]$Output='demo-generated',
 [switch]$RunWinOcr
)
$ErrorActionPreference='Stop'
$here=Split-Path -Parent $MyInvocation.MyCommand.Path
Push-Location $here
try{
 if(Test-Path -LiteralPath $Output){throw 'Choose a new output directory'}
 New-Item -ItemType Directory -Path $Output|Out-Null
 function RunPy { & $Python -X utf8 @args; if($LASTEXITCODE -ne 0){throw 'Python step failed'} }
 RunPy make_fixture.py "$Output/corpus" "$Output/labels.json"
 RunPy indexer.py "$Output/corpus" "$Output/base.db"
 if(-not $RunWinOcr){RunPy validate.py "$Output/base.db";return}
 $body=Get-Content -Raw -Encoding UTF8 (Resolve-Path run_winocr.ps1).Path
 foreach($angle in 0,90,180,270){
  $dir="$Output/rotation$angle"
  RunPy ocr_ingest.py prepare "$Output/corpus" $dir 8 150 $angle
  & ([scriptblock]::Create($body)) -Root $dir -Language ko
 }
 RunPy select_ocr.py "$Output/rotation0/selected.json" "$Output/rotation0/ocr_results.json" "$Output/rotation90/ocr_results.json" "$Output/rotation180/ocr_results.json" "$Output/rotation270/ocr_results.json"
 RunPy evaluate_ocr.py "$Output/labels.json" "$Output/rotation0/ocr_results.json"
 RunPy evaluate_ocr.py "$Output/labels.json" "$Output/rotation0/selected.json"
 RunPy ocr_ingest.py ingest "$Output/corpus" "$Output/base.db" "$Output/rotation0/selected.json" "$Output/with-ocr.db"
 RunPy validate.py "$Output/with-ocr.db"
}finally{Pop-Location}
