# Changelog

## 1.0.2 (not published yet)

- Built on acadrust 0.7.0, used unmodified. The two defects of 0.6.9 that the plugin worked around, inverted image clipping and unloaded external references, are fixed there.
- Some drawings with an incomplete multiline text, which LoriCAD builds from before 16 December 2026 could write, gave a DWG that AutoCAD refused. It now opens.

## 1.0.1 (2026-12-28)

- A drawing with a data field in an attribute can be exported, with a LoriCAD from 27 December 2026 or later. The field becomes plain text with the value it shows, and the plugin says so.
- With an older LoriCAD, the message now says to update it.

## 1.0.0 (2026-12-25)

First version.

- `EXPORTDWG` (also `EXPORTERDWG` and `DWGOUT`) and a button on the **Plugins** ribbon tab save a copy of the open drawing as DWG 2018.
- The DWG is read back and compared with the drawing before it is put in place. If anything goes wrong, a DWG that was already there stays as it was.
- After the export, the plugin lists what was not kept in the DWG.
- Images and external references are still found when the DWG is saved in another folder than the drawing.
- Repairs three defects of the DXF written by LoriCAD builds of December 2026: coded accents, turned images that AutoCAD shows empty, and handles used twice, which make AutoCAD refuse the file.
- Messages in French and English, following the language of Windows.
- Windows only.

Built on acadrust 0.6.9 with one correction (inverted image clipping).
