"""Nativella: the path of a request, from the webview to PHP, inside the application's process."""
from blueprint import CREAM, PALE, SOFT, arrow, draw, stroke, text


def box(left, top, right, bottom, rng, colour=PALE, width=3.4, dash=''):
    return stroke([(left, top), (right, top), (right, bottom), (left, bottom), (left, top)], rng, colour, width, dash=dash)


def request(rng):
    out = box(24, 150, 174, 270, rng)
    out += text('the', 99, 200, 32, 'middle', rot=0) + text('webview', 99, 242, 32, 'middle', rot=0)
    out += text('php://localhost/', 99, 314, 24, 'middle', SOFT, rot=0)

    out += box(296, 72, 758, 404, rng, SOFT, 2.4, dash='2 11')
    out += text("the application's process", 527, 58, 28, 'middle', SOFT, rot=0)

    out += box(320, 150, 464, 270, rng)
    out += text('Rust,', 392, 200, 32, 'middle', rot=0) + text('Tauri', 392, 242, 32, 'middle', rot=0)
    out += text('public/ files:', 392, 318, 26, 'middle', SOFT)
    out += text('read from disk', 392, 350, 26, 'middle', SOFT)

    out += box(590, 140, 746, 350, rng)
    rows = (('PHP thread', 30), ('custom SAPI', 28), ('index.php', 28))
    for i, (label, size) in enumerate(rows):
        out += text(label, 668, 186 + 70 * i, size, 'middle', rot=0)
        if i:
            out += stroke([(604, 140 + 70 * i), (732, 140 + 70 * i)], rng, SOFT, 2.4, dash='2 11', amp=.4)

    out += arrow(182, 186, 312, 186, rng, PALE, bend=.08)
    out += arrow(312, 238, 182, 238, rng, PALE, bend=.08)
    out += text('request', 240, 162, 26, 'middle', SOFT)
    out += text('response', 240, 286, 26, 'middle', SOFT)

    out += arrow(472, 186, 582, 186, rng, CREAM, bend=.08)
    out += arrow(582, 238, 472, 238, rng, CREAM, bend=.08)
    out += text('in memory,', 527, 120, 28, 'middle', CREAM)
    out += text('no port', 527, 152, 28, 'middle', CREAM)
    return out


draw(__file__, 'request', 43, request)
