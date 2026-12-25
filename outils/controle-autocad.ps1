<#
Contrôle des DWG dans AutoCAD sans fenêtre (accoreconsole).
Le dossier contient des paires nom.dxf / nom.dwg. Pour chacune :
 - AUDIT du DWG dans AutoCAD 2018 et dans le moteur d'AutoCAD LT 2027 ;
 - tracé en PNG de l'espace objet et de chaque présentation, du DXF et du DWG,
   comparés pixel par pixel.
Rien n'est enregistré : les fichiers du dossier restent comme ils sont.
#>
param([Parameter(Mandatory)][string]$Dossier, [string]$Sortie = "$Dossier\controle", [string]$Filtre = '*', [int]$Limite = 45, [int]$Ensemble = 5, [switch]$SansTrace,
    [string]$AutoCAD = "$env:ProgramFiles\Autodesk\AutoCAD 2018", [string]$AutoCADLT = "$env:ProgramFiles\Autodesk\AutoCAD LT 2027")
$ErrorActionPreference = 'Stop'
$ac = "$AutoCAD\accoreconsole.exe"
$lt = "$AutoCADLT\accoreconsole.exe"
foreach ($e in $ac, $lt) { if (-not (Test-Path $e)) { throw "Introuvable : $e (voir -AutoCAD et -AutoCADLT)" } }
New-Item -ItemType Directory -Force $Sortie | Out-Null
$Dossier = (Resolve-Path $Dossier).Path; $Sortie = (Resolve-Path $Sortie).Path
# LT crée un dossier ErrorReports dans le dossier courant.
Set-Location $Sortie
$file = New-Object System.Collections.Queue
foreach ($d in Get-ChildItem "$Dossier\$Filtre.dwg") {
    $file.Enqueue(@("$($d.BaseName)-lt", $lt, $d.FullName, $false))
    $file.Enqueue(@("$($d.BaseName)-dwg", $ac, $d.FullName, $true))
    $x = "$Dossier\$($d.BaseName).dxf"
    if (Test-Path $x) { $file.Enqueue(@("$($d.BaseName)-dxf", $ac, $x, $true)) }
}
$plot = '"_L" "_N" "_E" "_F" "_C" "_Y" "." "_Y"'
$cours = @(); $audits = @{}
while ($file.Count -or $cours.Count) {
    while ($file.Count -and $cours.Count -lt $Ensemble) {
        $nom, $exe, $fichier, $trace = $file.Dequeue()
        Get-ChildItem "$Sortie\$nom*.png" | Remove-Item
        $base = "$Sortie\$nom".Replace('\', '/')
        $s = "_.AUDIT`r`n_N`r`n"
        if ($trace -and -not $SansTrace) {
            $s += "(setvar `"FILEDIA`" 0)`r`n(setvar `"CTAB`" `"Model`")`r`n"
            $s += "(command `"_.-PLOT`" `"_Y`" `"`" `"PublishToWeb PNG.pc3`" `"`" $plot `"_A`" `"$base-0.png`" `"_N`" `"_Y`")`r`n"
            $s += "(setq n 0)`r`n(foreach l (vl-remove `"Model`" (mapcar 'cdr (vl-remove-if-not '(lambda (x) (= (car x) 3)) (dictsearch (namedobjdict) `"ACAD_LAYOUT`")))) (setq n (1+ n)) (setvar `"CTAB`" l) (command `"_.-PLOT`" `"_Y`" `"`" `"PublishToWeb PNG.pc3`" `"`" $plot `"_N`" `"_N`" `"_N`" (strcat `"$base-`" (itoa n) `".png`") `"_N`" `"_Y`"))`r`n"
        }
        $s += "_.QUIT`r`n_Y`r`n"
        # Le chemin passe par un script : en ANSI pour 2018.
        [IO.File]::WriteAllText("$Sortie\$nom.scr", $s, [Text.Encoding]::Default)
        $p = Start-Process $exe -ArgumentList "/i `"$fichier`" /s `"$Sortie\$nom.scr`"" -RedirectStandardOutput "$Sortie\$nom.txt" -PassThru -WindowStyle Hidden
        $null = $p.Handle; $cours += [pscustomobject]@{P = $p; N = $nom; T = (Get-Date) }
    }
    Start-Sleep -Milliseconds 150
    foreach ($r in @($cours)) {
        $tard = ((Get-Date) - $r.T).TotalSeconds -gt $Limite
        if (-not ($r.P.HasExited -or $tard)) { continue }
        if (-not $r.P.HasExited) { Stop-Process -Id $r.P.Id -Force; "$($r.N) : ARRETE apres $Limite s" }
        $cours = @($cours | Where-Object { $_ -ne $r }); Start-Sleep -Milliseconds 100
        $e = (Get-Content "$Sortie\$($r.N).txt" -Encoding Unicode | Select-String "Nombre total d'erreurs|Total errors" | Select-Object -First 1).Line
        $audits[$r.N] = if ($e) { $e.Trim() } else { 'PAS D''AUDIT' }
    }
}
Add-Type -ReferencedAssemblies System.Drawing @'
using System;using System.Drawing;using System.Drawing.Imaging;using System.Runtime.InteropServices;
public class Pixels{static int[] Lire(string f,out int w,out int h){using(var b=new Bitmap(f)){w=b.Width;h=b.Height;var d=b.LockBits(new Rectangle(0,0,w,h),ImageLockMode.ReadOnly,PixelFormat.Format32bppArgb);var t=new int[w*h];Marshal.Copy(d.Scan0,t,0,t.Length);b.UnlockBits(d);return t;}}
public static string Compare(string a,string b){int w,h,w2,h2;var x=Lire(a,out w,out h);var y=Lire(b,out w2,out h2);if(w!=w2||h!=h2)return "tailles differentes";int n=0,d=0;for(int i=0;i<x.Length;i++){if((x[i]&0xFFFFFF)!=0xFFFFFF)n++;if(x[i]!=y[i])d++;}return "dessines="+n+" differents="+d;}}
'@
foreach ($d in Get-ChildItem "$Dossier\$Filtre.dwg") {
    $n = $d.BaseName
    "{0} | 2018 : {1} | LT : {2}" -f $n, $audits["$n-dwg"], $audits["$n-lt"]
    foreach ($a in Get-ChildItem "$Sortie\$n-dxf-*.png" | Sort-Object Name) {
        $i = $a.BaseName -replace '^.*-', ''; $b = "$Sortie\$n-dwg-$i.png"
        $q = if ($i -eq '0') { 'objet' } else { "presentation $i" }
        "    {0} : {1}" -f $q, $(if (Test-Path $b) { [Pixels]::Compare($a.FullName, $b) } else { 'PAS DE TRACE DU DWG' })
    }
}
