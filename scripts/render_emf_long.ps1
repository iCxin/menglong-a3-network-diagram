# Render a Menglong-exported EMF to one high-resolution long PNG.
# Windows PowerShell 5.1+, .NET System.Drawing (GDI+). No external tools required.
param(
    [Parameter(Mandatory = $true)][string]$Emf,
    [Parameter(Mandatory = $true)][string]$OutPng,
    [int]$Width = 36000,
    [string]$PreviewJpg = ""
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

if ($Width -lt 4000 -or $Width -gt 50000) { throw "Width ($Width px) must be between 4000 and 50000 px; build_a3_pdf.py caps the default width at 50000 px (adjust --width or --pages)." }
if (-not (Test-Path -LiteralPath $Emf)) { throw "EMF not found: $Emf" }
$outDir = Split-Path -Parent $OutPng
if ($outDir -and -not (Test-Path -LiteralPath $outDir)) {
    New-Item -ItemType Directory -Path $outDir -Force | Out-Null
}

$mf = New-Object System.Drawing.Imaging.Metafile($Emf)
try {
    $srcW = [double]$mf.Width
    $srcH = [double]$mf.Height
    if ($srcW -le 0 -or $srcH -le 0) { throw "Invalid EMF dimensions" }
    $w = $Width
    $h = [int][Math]::Max(1, [Math]::Round($srcH / $srcW * $w))
    Write-Output ("EMF source: {0} x {1}; output: {2} x {3}" -f $srcW, $srcH, $w, $h)

    $bmp = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
    try {
        $g = [System.Drawing.Graphics]::FromImage($bmp)
        try {
            $g.Clear([System.Drawing.Color]::White)
            $g.CompositingQuality = [System.Drawing.Drawing2D.CompositingQuality]::HighQuality
            $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
            $g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
            $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
            $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
            $dest = New-Object System.Drawing.Rectangle(0, 0, $w, $h)
            $g.DrawImage($mf, $dest)
        } finally {
            $g.Dispose()
        }
        $bmp.Save($OutPng, [System.Drawing.Imaging.ImageFormat]::Png)
        Write-Output ("saved {0} ({1} bytes)" -f $OutPng, (Get-Item -LiteralPath $OutPng).Length)
    } finally {
        $bmp.Dispose()
    }
} finally {
    $mf.Dispose()
}

if ($PreviewJpg -ne "") {
    # A small JPEG overview for visual checks / documentation.
    $img = [System.Drawing.Image]::FromFile($OutPng)
    try {
        $pw = [Math]::Min(5000, $img.Width)
        $ph = [int][Math]::Round($img.Height * $pw / $img.Width)
        $pb = New-Object System.Drawing.Bitmap($pw, $ph, [System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
        try {
            $pg = [System.Drawing.Graphics]::FromImage($pb)
            try {
                $pg.Clear([System.Drawing.Color]::White)
                $pg.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
                $pg.DrawImage($img, 0, 0, $pw, $ph)
            } finally { $pg.Dispose() }
            $pb.Save($PreviewJpg, [System.Drawing.Imaging.ImageFormat]::Jpeg)
            Write-Output ("saved preview {0}" -f $PreviewJpg)
        } finally { $pb.Dispose() }
    } finally { $img.Dispose() }
}
