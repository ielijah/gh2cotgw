"""Pointer gestures shared by the Windows and Android Sega CD data track."""
import argparse
from pathlib import Path
import sys


def emit_gestures(c):
    # +7 is negative for a three-button pad, positive for explicit touch
    # contact, zero for an ordinary mouse. +4 is the latched action, +5/+6
    # its origin. Keep the target stationary until the gesture is released.
    c.emit("4a290007"); c.branch("6e", "finger")
    c.branch("67", "pointer_up")
    c.emit("0c40007f"); c.branch("66", "finger")
    c.emit("0c42007f"); c.branch("66", "finger")
    c.label("pointer_up")
    c.emit("18290004"); c.branch("67", "pointer_done")  # native mouse pass-through
    c.emit("02040007 1604 42290004")    # release only the latched A/B/C bits
    c.branch("60", "anchor")
    c.label("finger")
    c.emit("7600 18290004")             # suppress a mouse click synthesized from touch
    c.branch("67", "begin_touch")
    c.emit("5904"); c.branch("66", "anchor")
    c.emit("7801 7200 12290006 9242")   # wheel up = +1, dy = initial Y - current Y
    c.branch("6a", "vertical_distance")
    c.emit("4441 4404")                 # abs(dy), wheel down = -1
    c.label("vertical_distance")
    c.emit("0c41000c"); c.branch("65", "horizontal")
    c.emit("d9290001 7808")             # exactly one wheel detent per swipe
    c.branch("60", "latch")
    c.label("horizontal")
    c.emit("7200 12290005 9240")        # dx = initial X - current X
    c.emit("7802 0c41000a"); c.branch("6c", "latch")  # left = A
    c.emit("0c41fff6"); c.branch("6e", "anchor")
    c.emit("7801")                      # right = B
    c.label("latch"); c.emit("13440004")
    c.label("anchor"); c.emit("10290005 14290006")
    c.branch("60", "pointer_done")
    c.label("begin_touch")
    c.emit("13400005 13420006 137c00040004")  # save origin; a tap releases C
    c.label("pointer_done")


def build_touch_track(source):
    """Upgrade an existing mouse-enabled track or reuse the shared track."""
    from mouse_menu import boot_patches

    shared = boot_patches()
    image = bytearray(source)
    if all(image[at:at+len(code)] == code for at, _, code in shared):
        return image
    for at, original, old in boot_patches(shared_input=False):
        if image[at:at+len(old)] != old:
            raise ValueError("Expected a translated data track with the mouse reader")
        image[at:at+len(old)] = original
    for at, blank, code in shared:
        if image[at:at+len(blank)] != blank:
            raise ValueError(f"Unexpected initial program at {at:#x}")
        image[at:at+len(code)] = code
    return image


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("Use a separate output track")
    args.output.write_bytes(build_touch_track(args.source.read_bytes()))
