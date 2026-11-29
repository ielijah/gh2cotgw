param([Parameter(Mandatory=$true)][string]$RetroArchDir,
      [Parameter(Mandatory=$true)][string]$SessionDir)
$ErrorActionPreference = 'Stop'

# Resolve the same system directory as a portable Windows RetroArch install.
$system = Join-Path $RetroArchDir 'system'
$config = Join-Path $RetroArchDir 'retroarch.cfg'
if (Test-Path -LiteralPath $config) {
    $setting = Select-String -LiteralPath $config -Pattern '^\s*system_directory\s*=\s*"([^"]*)"' | Select-Object -Last 1
    if ($setting) {
        $value = $setting.Matches[0].Groups[1].Value
        if ($value -and $value -ne 'default') {
            if ($value.StartsWith(':')) { $value = $value.Substring(1).TrimStart('\','/') }
            $system = if ([IO.Path]::IsPathRooted($value)) { $value } else { Join-Path $RetroArchDir $value }
        }
    }
}
$bios = Join-Path $system 'bios_CD_J.bin'
$settings = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'retroarch-mouse.cfg'))
[void][IO.Directory]::CreateDirectory($SessionDir)
$digest = ''
if ([IO.File]::Exists($bios)) {
    $rom = [IO.File]::ReadAllBytes($bios)
    $sha = [Security.Cryptography.SHA256]::Create()
    try { $digest = [BitConverter]::ToString($sha.ComputeHash($rom)).Replace('-','') }
    finally { $sha.Dispose() }
}
if ($digest -eq '3AECCD967F34EBB678BBB7B3CAA232ABA11C6D6F71CE7BC21033733724C7B112') {
    # Wondermega 2 player, H40 (320 x 224). The code runs once per player
    # update. Only the Graphic Board pen inside the visible GAME tab sends Start.
    $code = [Collections.Generic.List[byte]]::new()
    $labels = @{}
    $branches = @{}
    function Emit([string]$hex) {
        for ($i=0; $i -lt $hex.Length; $i+=2) {
            $code.Add([Convert]::ToByte($hex.Substring($i,2),16))
        }
    }
    function Branch([string]$opcode, [string]$label) {
        Emit ($opcode + '000000')
        $branches[$code.Count-2] = $label
    }
    Emit '40e7007c070048e7fe8041f900a10005'  # save SR, d0-d6/a0
    Emit '10100200001f'
    Branch '66' 'done'
    Emit '1a2800061c10117c0060000610bc006010bc0040'
    Emit '1610460302030004183900ff05e813c300ff05e8' # game IP's reserved button latch
    Emit '4a03'
    Branch '67' 'restore'
    Emit '4a04'
    Branch '66' 'restore'
    Emit '08380003fddd'                      # native player has identified a disc
    Branch '67' 'restore'
    Emit '08380002df04'                      # GAME tab available
    Branch '67' 'restore'
    foreach ($level in @('0000','0040')) {
        Emit ('10bc'+$level+'10100200001f0c00000f')
        Branch '66' 'restore'
    }
    Emit '10bc0000700010100200000fe94810bc004012100201000f8001'
    Emit '10bc0000740014100202000fe94a10bc004012100201000f8401'
    Emit '044000140c400038'                  # raw X 20..75 (screen 25..94)
    Branch '64' 'restore'
    Emit '044200130c420010'                  # raw Y 19..34 (screen 17..30)
    Branch '64' 'restore'
    Emit '00788080fe20'                      # ordinary pad 1 Start, held and edge
    $labels['restore'] = $code.Count
    Emit '108611450006'                      # restore port data and direction
    $labels['done'] = $code.Count
    Emit '4cdf017f46df43e8004270004e75'       # replay lea $42(a0),a1 / moveq #0,d0
    foreach ($pos in $branches.Keys) {
        $offset = $labels[$branches[$pos]] - $pos
        $code[$pos] = [byte]($offset -shr 8)
        $code[$pos+1] = [byte]($offset -band 255)
    }
    $code.CopyTo($rom,0x1f600)
    ([byte[]](0x4e,0xb9,0x00,0x01,0xf6,0x00)).CopyTo($rom,0x2924)
    $privateSystem = Join-Path $SessionDir 'system'
    if ([IO.Path]::GetFullPath($privateSystem) -eq [IO.Path]::GetFullPath($system)) {
        $privateSystem = Join-Path $SessionDir 'game-system'
    }
    [void][IO.Directory]::CreateDirectory($privateSystem)
    [IO.File]::WriteAllBytes((Join-Path $privateSystem 'bios_CD_J.bin'),$rom)
    $settings += [Environment]::NewLine + 'system_directory = "' + $privateSystem.Replace('\','/') + '"' + [Environment]::NewLine
} else {
    Write-Warning 'GAME mouse input requires the Wondermega 2 Japanese BIOS. Use Start on this firmware.'
}
[IO.File]::WriteAllText((Join-Path $SessionDir 'mouse.cfg'),$settings,[Text.UTF8Encoding]::new($false))
