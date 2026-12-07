# The master is a native-size bitmap. Each source pixel is one console pixel.
Add-Type -AssemblyName System.Drawing
$project = Split-Path $PSScriptRoot -Parent
$target = Join-Path $project 'assets/title-russian-pixels.bin'
$bitmap = [Drawing.Bitmap]::new((Join-Path $project 'assets/title-subtitle-source.png'))
try {
    $pixels = [IO.File]::ReadAllBytes($target)
    if ($bitmap.Width -ne 192 -or $bitmap.Height -ne 18 -or $pixels.Length -ne (192 * 88)) {
        throw 'Unexpected dimensions for the title artwork.'
    }
    for ($y = 0; $y -lt $bitmap.Height; $y++) {
        for ($x = 0; $x -lt $bitmap.Width; $x++) {
            $rgb = $bitmap.GetPixel($x, $y).ToArgb() -band 0xffffff
            $pixels[(70 + $y) * 192 + $x] = switch ($rgb) {
                0xffdf00 { 1 }  # yellow lettering
                0x000000 { 2 }  # olive strip
                default { throw "Unexpected subtitle colour at ($x, $y)." }
            }
        }
    }
    [IO.File]::WriteAllBytes($target, $pixels)
} finally {
    $bitmap.Dispose()
}
