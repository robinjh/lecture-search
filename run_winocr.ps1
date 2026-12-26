param([Parameter(Mandatory=$true)][string]$Root,[ValidateSet('ko','en-US')][string]$Language='ko')
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask=[System.WindowsRuntimeSystemExtensions].GetMethods()|Where-Object {$_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetGenericArguments().Count -eq 1 -and $_.GetParameters().Count -eq 1}|Select-Object -First 1
function Await($Operation,[Type]$Type){$t=$asTask.MakeGenericMethod($Type).Invoke($null,@($Operation));$t.Wait(-1)|Out-Null;$t.Result}
$null=[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null=[Windows.Storage.Streams.IRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.SoftwareBitmap,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Media.Ocr.OcrResult,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Globalization.Language,Windows.Globalization,ContentType=WindowsRuntime]
$engine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new($Language));if($null -eq $engine){throw 'Requested OCR language unavailable'}
$root=(Resolve-Path -LiteralPath $Root).Path;$manifest=Get-Content -LiteralPath (Join-Path $root 'manifest.json') -Raw -Encoding UTF8|ConvertFrom-Json
$res=@();foreach($entry in $manifest){if($entry.id -notmatch '^page-\d{2}\.png$'){throw 'invalid image name'};$img=Join-Path $root $entry.id;$sw=[Diagnostics.Stopwatch]::StartNew();$stream=$null;$bmp=$null;try{$file=Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($img)) ([Windows.Storage.StorageFile]);$stream=Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream]);$dec=Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder]);$bmp=Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap]);$r=Await ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult]);$res+=@{path=$entry.path;page=$entry.page;language=$Language;rotation=$entry.rotation;text=$r.Text;chars=$r.Text.Length;seconds=[math]::Round($sw.Elapsed.TotalSeconds,3)}}catch{$res+=@{path=$entry.path;page=$entry.page;language=$Language;rotation=$entry.rotation;error=$_.Exception.GetType().Name;chars=0;seconds=[math]::Round($sw.Elapsed.TotalSeconds,3)}}finally{if($bmp){$bmp.Dispose()};if($stream){$stream.Dispose()}}}
ConvertTo-Json -InputObject @($res) -Depth 4|Set-Content -LiteralPath (Join-Path $root 'ocr_results.json') -Encoding UTF8; $res|ForEach-Object {"Page $($_.page): $($_.chars) chars, $($_.seconds)s, $($_.error)"}
