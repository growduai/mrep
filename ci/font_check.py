"""Probe the same Cairo backend used by aiv, including bold glyphs."""
import json
import sys
from pathlib import Path


def probe(pipeline, episode, candidates):
    sys.path.insert(0, str(pipeline))
    import cairo
    from pyv import fonts

    sample = "中文连接后端进程数据库"
    for name in ("contract.json", "storyboard.json", "口播稿.md"):
        sample += (episode / name).read_text()
    chars = "".join(sorted({ch for ch in sample if "一" <= ch <= "鿿"}))
    for face in dict.fromkeys([*candidates, fonts.font_family()]):
        ctx = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 16, 16))
        for bold in (False, True):
            fonts.select_font(ctx, face, bold=bold)
            ctx.set_font_size(32)
            glyphs = ctx.get_scaled_font().text_to_glyphs(0, 0, chars, False)
            if len(glyphs) != len(chars) or any(g.index == 0 for g in glyphs):
                break
        else:
            return face
    raise ValueError("没有能显示本期中文的字体，请配置 fonts.candidates")


if __name__ == "__main__":
    print(probe(Path(sys.argv[1]), Path(sys.argv[2]), json.loads(sys.argv[3])))
