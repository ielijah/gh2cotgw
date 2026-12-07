param([string]$OutputDirectory = (Join-Path $env:TEMP ('gh2-editor-' + [guid]::NewGuid())))
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$null = [Reflection.Assembly]::LoadFrom((Join-Path $PSScriptRoot 'GenghisEditor.exe'))
$root = Split-Path $PSScriptRoot
$null = New-Item -ItemType Directory -Path $OutputDirectory -Force
function Check($condition, $message) { if (!$condition) { throw $message } }
$disc = [GenghisEditor.Disc]::new((Join-Path $root 'build/playable-dub/game.cue'))
$japanese = [GenghisEditor.Disc]::new((Get-ChildItem (Join-Path $root 'disc/*.cue')).FullName)
Check ($disc.Cards.Count -eq 11 -and $japanese.Cards.Count -eq 11) 'Ordo banks'
Check ($disc.Catalogue.Count -eq 593 -and $japanese.Catalogue.Count -eq 453) 'Catalogue tables'
$originalHash = (Get-FileHash -LiteralPath $disc.Source).Hash
foreach ($bank in @(@($false,0), @($false,1909), @($true,0), @($true,10))) {
    $card,$id=$bank
    $img=$disc.Picture($card,$id)
    $copy=$disc.Fit($img,$card,$id)
    $disc.PutPicture($card,$id,$copy)
    $img.Dispose(); $copy.Dispose()
    Check (!$disc.Dirty) "PNG roundtrip changed slot $id"
}
$ruler = $disc.People[0]
$kid = @($disc.People | Where-Object Role -eq CourtChild)[0]
$spouse = @($disc.People | Where-Object Role -eq Wife)[0]
$child = @($disc.People | Where-Object Role -eq Child)[0]
$disc.SetAge($ruler,37)
$disc.SetHealth($ruler,7,13)
$disc.SetGrade($ruler,0,1)
$disc.SetGrade($kid,1,4)
$disc.SetGrade($kid,2,0)
$disc.SetGrade($child,2,3)
$disc.SetGrade($spouse,3,1-$disc.Grade($spouse,3))
$fresh=$disc.UnassignedFace($ruler)
Check (@(($disc.People+$disc.Catalogue)|Where-Object {$disc.FaceOf($_) -eq $fresh}).Count -eq 0) 'Personal face collision'
$disc.SetFace($ruler,$fresh)
$catalogueOfficer=$disc.Catalogue[0]
$disc.SetGrade($catalogueOfficer,2,1)
$disc.SetFace($catalogueOfficer,77)
Check ($disc.FaceOf($ruler) -eq $fresh) 'Assigned face'
foreach ($bank in @(@($false,0), @($false,$fresh), @($true,0), @($true,10))) {
    $card,$id=$bank
    $img=$disc.Picture($card,$id)
    $brush=[Drawing.Graphics]::FromImage($img)
    $brush.Clear($disc.Colors($card)[7])
    $brush.Dispose()
    $disc.PutPicture($card,$id,$img)
    $img.Dispose()
}
# The current directory CUE should point to the source WAVs. Use an isolated
# local test fixture, then exercise the same-folder CUE exporter in full.
$iso = Join-Path $OutputDirectory 'fixture.iso'
Copy-Item -LiteralPath $disc.Source -Destination $iso
$cue = Join-Path $OutputDirectory 'fixture.cue'
$cueText = [IO.File]::ReadAllText($disc.Cue)
$cueText = $cueText.Replace('"track01.iso"','"fixture.iso"')
foreach ($wave in (Get-ChildItem -LiteralPath (Split-Path $disc.Cue) -Filter '*.wav')){
    $cueText=$cueText.Replace('"'+$wave.Name+'"','"'+$wave.FullName+'"')
}
[IO.File]::WriteAllText($cue,$cueText)
$output = [GenghisEditor.Disc]::new($cue)
[Array]::Copy($disc.Bytes,$output.Bytes,$disc.Bytes.Length)
$saved=$output.SaveCopy((Join-Path $OutputDirectory 'edited.cue'))
$next=[GenghisEditor.Disc]::new($saved)
Check ($next.FaceOf($next.People[0]) -eq $fresh -and $next.Bytes[$ruler.Age] -eq 37) 'Ruler save'
Check ($next.Grade($next.People[0],0) -eq 1 -and $next.Health($next.People[0],$false) -eq 7) 'Officer fields'
$nextKid=@($next.People|Where-Object Role -eq CourtChild)[0]
Check ($next.Grade($nextKid,1) -eq 4 -and $next.Grade($nextKid,2) -eq 0) 'Court child grades'
Check ($next.Grade(@($next.People|Where-Object Role -eq Wife)[0],3) -eq $disc.Grade($spouse,3)) 'Wife traits'
Check ($next.Grade(@($next.People|Where-Object Role -eq Child)[0],2) -eq 3) 'Native child grades'
Check ($next.Grade($next.Catalogue[0],2) -eq 1 -and $next.FaceOf($next.Catalogue[0]) -eq 77) 'Catalogue save'
Check ((Get-FileHash -LiteralPath $disc.Source).Hash -eq $originalHash) 'Source was modified'
$rejected=$false
try{$null=$next.SaveCopy($saved)}catch{$rejected=$true}
Check $rejected 'Existing CUE/ISO was overwritten'
Write-Output ("PASS · {0} records, {1} portraits, {2} Ordo images · {3}" -f $next.People.Count,1910,$next.Cards.Count,$saved)
