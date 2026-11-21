"""Additional 8x16 punctuation for the Russian paired-glyph compositor."""

# Compact N with a raised, underlined o. Same baseline as the imported font.
ROWS = {'№': bytes([0,0,0x93,0x95,0xd5,0x95,0xd3,0xb0,0xb7,0x96,0x96,0x92,0x92,0,0,0])}
assert all(len(rows)==16 for rows in ROWS.values())
