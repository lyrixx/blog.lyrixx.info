"""git-relay: the sandbox pushes to the relay, and only the relay holds the token that writes to GitHub."""
from blueprint import CREAM, PALE, SOFT, arrow, draw, ring, stroke, text


def box(left, top, right, bottom, rng, colour=PALE, width=3.4):
    return stroke([(left, top), (right, top), (right, bottom), (left, bottom), (left, top)], rng, colour, width)


def relay(rng):
    out = box(40, 150, 216, 280, rng) + text('sandbox', 128, 226, 38, 'middle', rot=0)
    out += box(302, 150, 478, 280, rng) + text('git-relay', 390, 226, 38, 'middle', rot=0)
    out += box(574, 150, 740, 280, rng) + text('GitHub', 657, 226, 38, 'middle', rot=0)

    out += arrow(226, 215, 292, 215, rng, PALE, bend=0)
    out += text('git push', 259, 122, 32, 'middle', SOFT)
    out += arrow(488, 215, 564, 215, rng, PALE, bend=0)
    out += text('main, when every', 560, 94, 30, 'middle', SOFT)
    out += text('file is allowed', 560, 124, 30, 'middle', SOFT)

    out += text('no token, and no way', 128, 330, 28, 'middle', SOFT)
    out += text('to change the checks', 128, 358, 28, 'middle', SOFT)

    out += text('GitHub token', 390, 344, 32, 'middle', CREAM, rot=0) + ring(390, 334, rng, r=92, squash=.36)
    out += text('only the relay has it', 390, 404, 28, 'middle', CREAM)

    out += arrow(470, 290, 560, 332, rng, SOFT, bend=.2)
    out += text('other branches', 652, 346, 28, 'middle', SOFT)
    out += text('wait in the relay', 652, 374, 28, 'middle', SOFT)
    return out


draw(__file__, 'relay', 47, relay)
