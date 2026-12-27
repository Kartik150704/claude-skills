"""Example custom text effect: a rubber-stamp hit, words land one by one with a tilt.

Copy this file to make a new effect. Anything decorated with @effect is picked up automatically by
render_reel.py and `text_fx.py list`. See references/text-effects.md for the glyph API.
"""
from text_fx import effect, ease, clamp


@effect("stamp", "in", unit="word", window=0.25, aliases=("rubber_stamp",),
        desc="words thump down one by one from big + tilted, like a rubber stamp (custom example)")
def stamp(G, S, el):
    tilt = float(el.opt("tilt", 12))
    for g in G:
        u = el.u(g)
        e = ease.out_cubic(u)
        g.alpha *= clamp(u * 4)
        g.scale *= 1 + 1.4 * (1 - e)
        g.rot += (tilt if g.wi % 2 else -tilt) * (1 - e)
        g.pivot = (g.wcx, g.cy)
