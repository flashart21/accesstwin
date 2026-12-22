"""Replay video of a visit: every step on screen, where the visitor aimed or what the screen reader said,
and what they were thinking. Saved as an animated GIF (plays everywhere, no extra software needed)."""

import io
import re
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, SHOT_H, BAR_H = 960, 768, 230
INK, SUN, RED, GREEN, WHITE = (22, 48, 42), (242, 169, 59), (180, 81, 58), (29, 92, 76), (255, 255, 255)

FONT_PATHS = [
    "/System/Library/Fonts/Supplemental/Arial.ttf",  # macOS
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",  # Linux
    "C:/Windows/Fonts/arial.ttf",  # Windows
]
BOLD_PATHS = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


def _font(size, bold=False):
    for path in BOLD_PATHS if bold else FONT_PATHS:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)


def _shot(jpeg, scale):
    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    return img.resize((int(img.width * scale), int(img.height * scale)))


def _caption(draw, top, title, lines, color=WHITE):
    draw.rectangle([0, top, W, top + BAR_H], fill=INK)
    font = _font(26, bold=True)
    while draw.textlength(title, font=font) > W - 56 and len(title) > 10:
        title = title.rstrip("…")[:-1].rstrip() + "…"
    draw.text((28, top + 18), title, font=font, fill=SUN)
    y = top + 60
    for text, size, fill in lines:
        for row in textwrap.wrap(text, width=int(1650 / size))[:3]:
            draw.text((28, y), row, font=_font(size), fill=fill or color)
            y += size + 8
        y += 6


def screen(persona, step):
    """The browser window as this visitor perceives it, with the focus or the click drawn on it."""
    marks = step.marks or {}
    jpeg = marks.get("shot") or step.screenshot
    canvas = Image.new("RGB", (W, SHOT_H), (238, 242, 240))
    if jpeg:
        img = _shot(jpeg, W / 1000)
        if getattr(persona, "view_blur", 0):  # show the page as this visitor sees it
            img = img.filter(ImageFilter.GaussianBlur(persona.view_blur))
        canvas.paste(img.crop((0, 0, W, min(img.height, SHOT_H))), (0, 0))
    draw = ImageDraw.Draw(canvas)
    k = W / 1000
    if "box" in marks:  # pointer visitor: the target and where the click landed
        x, y, w, h = (v * k for v in marks["box"])
        draw.rectangle([x - 3, y - 3, x + w + 3, y + h + 3], outline=SUN, width=4)
        px, py = (v * k for v in marks["point"])
        color = GREEN if marks["hit"] else RED
        draw.ellipse([px - 12, py - 12, px + 12, py + 12], outline=color, width=5)
        draw.line([px - 18, py, px + 18, py], fill=color, width=3)
        draw.line([px, py - 18, px, py + 18], fill=color, width=3)
    if marks.get("focus"):  # Sarah: the element the keyboard is on
        x, y, w, h = (v * k for v in marks["focus"])
        draw.rectangle([x - 4, y - 4, x + w + 4, y + h + 4], outline=SUN, width=5)
    return canvas


def spoken(text):
    """What a screen reader says, without the link address the accessibility tree adds."""
    text = re.sub(r"^\s*-\s*", "", str(text or ""))
    return re.split(r":?\s*-\s*/url:", text)[0].strip()


def frame(persona, step, total):
    canvas = Image.new("RGB", (W, SHOT_H + BAR_H), INK)
    canvas.paste(screen(persona, step), (0, 0))
    draw = ImageDraw.Draw(canvas)
    marks = step.marks or {}
    lines = [(f"\u201c{step.thought}\u201d", 24, WHITE)]
    if marks.get("announce"):
        lines.append((f"Screen reader: {spoken(marks['announce'])[:120]}", 21, (201, 222, 214)))
    count = f"step {step.number} of {total}" if total else f"step {step.number}"
    _caption(draw, SHOT_H, f"{persona.name}  ·  {count}", lines)
    return canvas


def verdict_frame(visit, goal):
    p = visit.persona
    ok = visit.status == "success"
    canvas = Image.new("RGB", (W, SHOT_H + BAR_H), INK)
    last = visit.steps[-1].screenshot if visit.steps else b""
    if last:
        img = _shot(last, W / 1000).crop((0, 0, W, SHOT_H)).point(lambda v: int(v * 0.35))
        canvas.paste(img, (0, 0))
    draw = ImageDraw.Draw(canvas)
    word, color = (("Made it", (120, 200, 160)) if ok else ("Not counted", SUN) if visit.status == "refused"
                   else ("Stuck", SUN) if visit.status == "stuck" else ("Blocked", (232, 140, 118)))
    draw.text((60, 240), word, font=_font(84, bold=True), fill=color)
    draw.text((60, 350), p.name, font=_font(30, bold=True), fill=WHITE)
    draw.text((60, 400), goal, font=_font(26), fill=(201, 222, 214))
    y = 460
    for row in textwrap.wrap(visit.reason, width=62)[:6]:
        draw.text((60, y), row, font=_font(26), fill=WHITE)
        y += 36
    draw.text((60, SHOT_H + BAR_H - 60), "AccessTwin", font=_font(24, bold=True), fill=(201, 222, 214))
    return canvas


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "task"


def jpeg(image, width=720, quality=72):
    """A small JPEG of a frame, fast enough to refresh at every step of a live visit."""
    img = image.resize((width, int(image.height * width / image.width)))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def make_gif(visit, goal, path=None, step_ms=1700, end_ms=4000):
    """Build the replay. Returns the GIF bytes (and writes them to `path` if given)."""
    frames = [frame(visit.persona, s, len(visit.steps)) for s in visit.steps] + [verdict_frame(visit, goal)]
    durations = [step_ms] * (len(frames) - 1) + [end_ms]
    small = [f.resize((W * 3 // 4, (SHOT_H + BAR_H) * 3 // 4)).quantize(colors=128) for f in frames]
    buf = io.BytesIO()
    small[0].save(buf, format="GIF", save_all=True, append_images=small[1:], duration=durations, loop=0, optimize=False)
    data = buf.getvalue()
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(data)
    return data
