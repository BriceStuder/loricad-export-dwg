# Dessine plugin\icon.png : une feuille, « DWG » et une flèche de sortie.
Add-Type -AssemblyName System.Drawing
$b = New-Object Drawing.Bitmap 128, 128; $g = [Drawing.Graphics]::FromImage($b)
$g.SmoothingMode = 'AntiAlias'; $g.TextRenderingHint = 'AntiAliasGridFit'; $g.Clear([Drawing.Color]::Transparent)
$feuille = New-Object Drawing.Drawing2D.GraphicsPath
$feuille.AddPolygon([Drawing.PointF[]]@((New-Object Drawing.PointF 14, 6), (New-Object Drawing.PointF 74, 6), (New-Object Drawing.PointF 100, 32), (New-Object Drawing.PointF 100, 122), (New-Object Drawing.PointF 14, 122)))
$bleu = [Drawing.Color]::FromArgb(255, 38, 110, 190)
$g.FillPath([Drawing.Brushes]::White, $feuille); $g.DrawPath((New-Object Drawing.Pen $bleu, 6), $feuille)
$g.DrawLines((New-Object Drawing.Pen $bleu, 5), [Drawing.PointF[]]@((New-Object Drawing.PointF 74, 6), (New-Object Drawing.PointF 74, 32), (New-Object Drawing.PointF 100, 32)))
$f = New-Object Drawing.Font 'Arial', 22, ([Drawing.FontStyle]::Bold), ([Drawing.GraphicsUnit]::Pixel)
$c = New-Object Drawing.StringFormat; $c.Alignment = 'Center'
$g.DrawString('DWG', $f, (New-Object Drawing.SolidBrush $bleu), (New-Object Drawing.RectangleF 14, 46, 86, 30), $c)
$vert = New-Object Drawing.SolidBrush ([Drawing.Color]::FromArgb(255, 30, 150, 90))
$g.FillPolygon($vert, [Drawing.PointF[]]@((New-Object Drawing.PointF 48, 88), (New-Object Drawing.PointF 90, 88), (New-Object Drawing.PointF 90, 76), (New-Object Drawing.PointF 122, 97), (New-Object Drawing.PointF 90, 118), (New-Object Drawing.PointF 90, 106), (New-Object Drawing.PointF 48, 106)))
$b.Save("$PSScriptRoot\..\plugin\icon.png")
