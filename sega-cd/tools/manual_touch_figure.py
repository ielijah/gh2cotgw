"""Original front-view diagram of the AYANEO Pocket AIR Mini, in vector form."""
from math import hypot


def draw_touch_figure(c, x, y, width):
    # Front controls and silhouette follow AYANEO's Pocket AIR Mini user manual.
    # Local coordinates use a 560 x 254 face plate with y increasing upwards.
    c.saveState()
    c.translate(x, y)
    c.scale(width / 560, width / 560)
    ink, shell, plastic = '#323b38', '#e1d8c2', '#57574e'
    teal, display = '#21606a', '#f7f5eb'
    c.setLineCap(1)
    c.setLineJoin(1)

    def rounded(x, y, w, h, radius, fill, edge, weight=1.2):
        c.setFillColor(fill); c.setStrokeColor(edge); c.setLineWidth(weight)
        c.roundRect(x, y, w, h, radius, fill=1, stroke=1)

    def disc(x, y, r, fill, edge, weight=1.2):
        c.setFillColor(fill); c.setStrokeColor(edge); c.setLineWidth(weight)
        c.circle(x, y, r, fill=1, stroke=1)

    def label(text, x, y, size, color=ink):
        c.setFillColor(color); c.setFont('Bold', size)
        c.drawCentredString(x, y, text)

    def arrow(x1, y1, x2, y2):
        length = hypot(x2-x1, y2-y1)
        dx, dy = (x2-x1)/length, (y2-y1)/length
        c.setStrokeColor(teal); c.setLineWidth(4)
        c.line(x1, y1, x2, y2)
        for side in (-1, 1):
            c.line(x2, y2, x2-8*dx+side*6*dy, y2-8*dy-side*6*dx)

    for left in (19, 468):
        rounded(left, 231, 73, 16, 7, plastic, ink)
    rounded(2, 4, 556, 239, 35, shell, ink, 2.2)
    rounded(122, 12, 316, 223, 13, '#343935', ink)
    rounded(141, 20, 278, 208.5, 5, display, ink)
    # Cross-shaped D-pad, then both convex sticks, including their collars.
    px, py = 58, 174
    cross = c.beginPath()
    for i, (dx, dy) in enumerate([(-9,27),(9,27),(9,9),(27,9),(27,-9),
                                   (9,-9),(9,-27),(-9,-27),(-9,-9),
                                   (-27,-9),(-27,9),(-9,9)]):
        (cross.moveTo if i == 0 else cross.lineTo)(px+dx, py+dy)
    cross.close(); c.setFillColor(plastic); c.setStrokeColor(ink)
    c.drawPath(cross, stroke=1, fill=1)
    for sx in (75, 485):
        disc(sx, 93, 26, '#c2b9a2', '#817c6c')
        disc(sx, 93, 21, plastic, ink)
        disc(sx, 93, 15, '#64655b', '#88887a', .8)
    for dx, dy, letter, color in [(0,22,'Y','#817c69'),(-22,0,'X','#727c80'),
                                   (22,0,'B','#945d52'),(0,-22,'A','#805349')]:
        disc(502+dx, 174+dy, 10.5, color, ink)
        label(letter, 502+dx, 170.5+dy, 8.5, '#fffdf1')
    for bx in (39, 67, 475, 503):
        rounded(bx, 31, 17, 7, 3.5, '#888475', '#625f53', .7)

    # All four movements start beside the tap target on the display.
    cx, cy = 280, 124
    arrow(cx-24, cy, 188, cy); arrow(cx+24, cy, 372, cy)
    arrow(cx, cy+25, cx, 186); arrow(cx, cy-25, cx, 63)
    disc(cx, cy, 18, display, teal, 2.5)
    label('C', cx, cy-7, 20, teal)
    label('A', 164, cy-8, 24, teal); label('B', 395, cy-8, 24, teal)
    label('Колесо вверх', cx, 202, 15, teal)
    label('Колесо вниз', cx, 34, 15, teal)
    c.restoreState()
