"""Use the same turquoise country fill on startup maps and ownership changes."""

WIDTH, HEIGHT = 23 * 8, 24 * 8
OWNER = 14  # Holds province 7 in the first Mongolian scenario.
OLD_TILE = bytes.fromhex('ee99ee99 99ee99ee') * 4
NEW_TILE = bytes.fromhex('88dd88dd dd88dd88') * 4

# The map loader reads these sectors of GH2GRP.DAT directly. Country 14
# also starts with provinces 16 and 18 on each of the three world maps.
WORLD_SEEDS = ((57, 121), (38, 132))
START_MAPS = (
    (0x63, ((109, 129),)),
    (0x6c, WORLD_SEEDS),
    (0x75, WORLD_SEEDS),
    (0x7e, WORLD_SEEDS),
)


def patches(source, graphics_base):
    offset = graphics_base + 0x38 * 2048 + OWNER * 32
    assert source[offset:offset+32] == OLD_TILE
    yield offset, NEW_TILE

    for sector, seeds in START_MAPS:
        start = graphics_base + sector * 2048
        pixels = bytearray(source[start:start + WIDTH * HEIGHT // 2])
        pending = list(seeds)
        # Native province outlines enclose each fill. Stop at every pixel
        # outside its original weave, including the province number.
        while pending:
            x, y = pending.pop()
            if not (0 <= x < WIDTH and 0 <= y < HEIGHT):
                continue
            tile = (y // 8) * (WIDTH // 8) + x // 8
            within = 4 * (y % 8) + (x % 8) // 2
            index = 32 * tile + within
            shift = 0 if x % 2 else 4
            mask = 15 << shift
            if pixels[index] & mask != OLD_TILE[within] & mask:
                continue
            pixels[index] = (pixels[index] & ~mask) | (NEW_TILE[within] & mask)
            pending.extend(((x-1, y), (x+1, y), (x, y-1), (x, y+1)))
        yield start, pixels
