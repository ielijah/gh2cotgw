// Work at the console's native resolution, before the upscaler changes the palette.
bool repeatPair(vec2 start, vec2 stepUV, vec3 a, vec3 b)
{
    vec3 p = pixel(start), q = pixel(start + stepUV);
    return (p == a && q == b) || (p == b && q == a);
}

bool fourTexels(vec2 start, vec2 axis, vec3 a, vec3 b)
{
    return pixel(start) == a && pixel(start + axis) == b &&
           pixel(start + 2.0 * axis) == a && pixel(start + 3.0 * axis) == b;
}

bool longRow(vec2 start, vec2 axis, vec3 a, vec3 b)
{
    vec3 first = pixel(start), second = first == a ? b : a;
    if (first != a && first != b) return false;
    return fourTexels(start, axis, first, second) &&
           fourTexels(start + 4.0 * axis, axis, first, second) &&
           fourTexels(start + 8.0 * axis, axis, first, second);
}

bool paletteMatch(vec3 c, vec3 rgb8)
{
    // Allow for channel rounding when the emulator supplies an RGB565 frame.
    return all(lessThanEqual(abs(c * 255.0 - rgb8), vec3(4.0)));
}

bool inkColor(vec3 c)
{
    return paletteMatch(c, vec3(33.0, 239.0, 99.0)) ||  // active menu item
           paletteMatch(c, vec3(239.0, 207.0, 99.0)) || // gold command button lettering
           paletteMatch(c, vec3(239.0, 101.0, 66.0)) || // red counter digits and minus sign
           max(c.r, max(c.g, c.b)) < 0.14 || min(c.r, min(c.g, c.b)) > 0.83;
}

bool provinceDot(vec3 c)
{
    return paletteMatch(c, vec3(206.0, 207.0, 66.0)) ||
           paletteMatch(c, vec3(98.0, 101.0, 32.0));
}

bool broadInkPattern(vec2 start, vec2 axis, vec2 side, vec3 a, vec3 b)
{
    // A glyph and the edge of its neighbour can alternate for eight pixels.
    // Require six complete cycles across three rows before blending text ink.
    if (fourTexels(start - 4.0 * axis, axis, a, b)) start -= 4.0 * axis;
    if (fourTexels(start - 4.0 * axis, axis, a, b)) start -= 4.0 * axis;
    if (!longRow(start, axis, a, b)) return false;
    bool above = longRow(start - side, axis, a, b);
    bool below = longRow(start + side, axis, a, b);
    return (above && below) || (above && longRow(start - 2.0 * side, axis, a, b)) ||
           (below && longRow(start + 2.0 * side, axis, a, b));
}

bool stripePair(vec2 axis, vec2 side, vec3 center, out vec3 partner)
{
    if (pixel(axis) == center && pixel(-axis) == center) return false;
    // Slide the four-pixel window to include the first and last rows of a fill.
    for (int i = 0; i < 4; ++i) {
        vec2 start = -float(i) * axis;
        vec3 a = pixel(start), b = pixel(start + axis);
        if (a == b || pixel(start + 2.0 * axis) != a || pixel(start + 3.0 * axis) != b) continue;
        if (!repeatPair(start - side, axis, a, b) && !repeatPair(start + side, axis, a, b)) continue;
        if ((inkColor(a) || inkColor(b)) && !broadInkPattern(start, axis, side, a, b)) continue;
        partner = center == a ? b : a;
        return true;
    }
    return false;
}

vec4 blendPatterns()
{
    vec2 x = vec2(1.0, 0.0), y = vec2(0.0, 1.0);
    vec3 center = pixel(vec2(0.0)), partner;
    // A province fill repeats one ochre dot every four columns, staggered by
    // two on the next row. Sample the ground: faction and shadow palettes vary.
    vec3 east = pixel(x), west = pixel(-x), south = pixel(y), north = pixel(-y);
    if ((east != center || west != center || south != center || north != center) &&
        !inkColor(center) && (provinceDot(center) || provinceDot(east) || provinceDot(west) ||
                              provinceDot(south) || provinceDot(north))) {
        for (int i = 0; i < 4; ++i) {
            vec2 start = -float(i) * x;
            vec3 a = pixel(start), b = pixel(start+x), c = pixel(start+2.0*x), d = pixel(start+3.0*x);
            vec3 base, dotColor;
            if (a == b && a == c && a != d) { base = a; dotColor = d; }
            else if (a == b && a == d && a != c) { base = a; dotColor = c; }
            else if (a == c && a == d && a != b) { base = a; dotColor = b; }
            else if (b == c && b == d && a != b) { base = b; dotColor = a; }
            else continue;
            if (!provinceDot(dotColor) || inkColor(base)) continue;
            for (int k = -1; k <= 1; k += 2) {
                vec2 next = start + float(k) * y;
                if (pixel(next) == c && pixel(next+x) == d &&
                    pixel(next+2.0*x) == a && pixel(next+3.0*x) == b)
                    return vec4(mix(base, dotColor, 0.25), 1.0);
            }
        }
    }
    if (stripePair(y, x, center, partner)) return vec4((center + partner) * 0.5, 1.0);
    if (stripePair(x, y, center, partner)) return vec4((center + partner) * 0.5, 1.0);
    return vec4(center, 1.0);
}
