# Title artwork, 10 November 2026

The brush title uses an ImageGen master. The subtitle uses native pixel lettering.

* `title-brush-source.png`: reference `analysis/title-original.png`; prompt requested the exact two lines `СЕРЫЙ ВОЛК` / `И БЕЛАЯ ЛАНЬ`, rough thick calligraphic brushwork, tapered angular strokes, readable Cyrillic, flat white with thin indigo outline on black, 16-bit pixel art, no additional text.
* `title-subtitle-source.png` contains the lettering for `ТАЙНАЯ ИСТОРИЯ ЮАНЬ` at its in-game size of 192×18. Edit it on the pixel grid. Yellow (#FFDF00) maps to palette index 1 and black to the olive strip at index 2.

Reproduce the indexed assets from the project root:

```powershell
& sega-cd/tools/render_title_brush.ps1
& sega-cd/tools/render_title_subtitle.ps1
.runtime/python/python.exe -X utf8 sega-cd/tools/render_title_labels.py
```

The last script draws native Cyrillic prompt glyphs and keeps the original START pixels. Its palette indices are copied row by row from START, including both dark bands. The М glyph is horizontally symmetric. All graphic tiles, pointers and blink rectangles are checked by `tools/verify.py`.

Emulator evidence: `analysis/qa-title-brush.png`, cold boot using the trial CUE, then START successfully opens the main menu. Both distributed CUE packages contain the rebuilt ISO. Biography card frame and glyph-pool fix is documented in `analysis/catalog-card-fix-20261110.json`.
