"""UniPromote AI - video assembler (v2).
Drop-in replacement: same build_video(segments, photos_by_section, work_dir, out_path, dept) signature.
All text is drawn with Pillow (auto-wrapped, auto-sized, never cut off); every uploaded photo is used;
background music is generated automatically if storage/music/bg.mp3 is missing."""
import math
import os
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

os.environ["IMAGEIO_FFMPEG_EXE"] = imageio_ffmpeg.get_ffmpeg_exe()

from moviepy import (  # noqa: E402
    AudioFileClip,
    ColorClip,
    CompositeAudioClip,
    CompositeVideoClip,
    ImageClip,
    VideoFileClip,
    afx,
    concatenate_videoclips,
    vfx,
)

from app.config import BASE_DIR  # noqa: E402
from app.services.voice import synthesize_speech  # noqa: E402

W, H = 1280, 720
FPS = 24
MUSIC_PATH = BASE_DIR / "storage" / "music" / "bg.mp3"  # optional: your own royalty-free track
MUSIC_VOLUME = 0.12
TITLE_DUR = 2.2
MIN_PHOTO_DUR = 3.2

FONTS_BOLD = [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/Library/Fonts/Arial Bold.ttf"]
FONTS_REG = [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/Library/Fonts/Arial.ttf"]


# ------------------------------------------------------------------ text helpers (Pillow)
def _font(size, bold=False):
    for f in (FONTS_BOLD if bold else FONTS_REG):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _wrap(text, font, max_w):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if font.getlength(trial) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def _fit(text, max_w, max_lines, start, minimum, bold=True):
    size = start
    while size > minimum:
        f = _font(size, bold)
        if len(_wrap(text, f, max_w)) <= max_lines:
            return f
        size -= 4
    return _font(minimum, bold)


def _shadow_text(d, xy, text, font, fill=(255, 255, 255), anchor="ma"):
    x, y = xy
    d.text((x + 2, y + 2), text, font=font, fill=(0, 0, 0, 150) if len(fill) == 4 else (6, 9, 30), anchor=anchor)
    d.text((x, y), text, font=font, fill=fill, anchor=anchor)


def _gradient(c1, c2):
    yy, xx = np.mgrid[0:H, 0:W]
    t = ((xx / W) * 0.6 + (yy / H) * 0.4)[..., None]
    arr = np.array(c1, dtype=float) * (1 - t) + np.array(c2, dtype=float) * t
    return Image.fromarray(arr.astype("uint8"), "RGB")


def title_card_image(title, subtitle="", kicker=""):
    img = _gradient((14, 20, 52), (52, 72, 170)).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.ellipse((W - 420, -180, W + 180, 420), fill=(255, 255, 255, 16))
    od.ellipse((-200, H - 260, 340, H + 240), fill=(255, 255, 255, 12))
    img = Image.alpha_composite(img, ov)
    d = ImageDraw.Draw(img)
    f = _fit(title, W - 220, 2, 84, 44)
    lines = _wrap(title, f, W - 220)
    lh = f.size + 12
    total = lh * len(lines)
    y = H // 2 - total // 2 - 40
    if kicker:
        d.text((W // 2, y - 52), kicker.upper(), font=_font(24, True), fill=(160, 185, 255), anchor="ma")
    for ln in lines:
        _shadow_text(d, (W // 2, y), ln, f)
        y += lh
    d.rounded_rectangle((W // 2 - 90, y + 14, W // 2 + 90, y + 20), radius=3, fill=(120, 160, 255))
    if subtitle:
        fs = _fit(subtitle, W - 260, 2, 34, 22, bold=False)
        yy = y + 44
        for ln in _wrap(subtitle, fs, W - 260):
            d.text((W // 2, yy), ln, font=fs, fill=(205, 215, 250), anchor="ma")
            yy += fs.size + 8
    d.text((W // 2, H - 52), "UniPromote AI", font=_font(20, True), fill=(150, 165, 215), anchor="ma")
    return np.array(img.convert("RGB"))


def label_image(text):
    f = _font(26, True)
    tw = int(f.getlength(text))
    w, h = tw + 74, 54
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=27, fill=(10, 14, 36, 185))
    d.ellipse((18, 19, 34, 35), fill=(120, 160, 255, 255))
    d.text((46, h // 2), text, font=f, fill=(255, 255, 255, 255), anchor="lm")
    return np.array(img)


def caption_image(text):
    f = _font(34, True)
    lines = _wrap(text, f, W - 200)
    lh = f.size + 10
    bh = lh * len(lines) + 36
    img = Image.new("RGBA", (W, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((60, 0, W - 60, bh - 1), radius=22, fill=(8, 10, 28, 190))
    y = 18
    for ln in lines:
        d.text((W // 2 + 2, y + 2), ln, font=f, fill=(0, 0, 0, 160), anchor="ma")
        d.text((W // 2, y), ln, font=f, fill=(255, 255, 255, 255), anchor="ma")
        y += lh
    return np.array(img)


def title_overlay_image(title, subtitle="", kicker=""):
    """Title text drawn on a translucent panel, placed on top of the first photo / clip of a section."""
    ft = _fit(title, 900, 2, 64, 40)
    tl = _wrap(title, ft, 900)
    fs = _font(30, False)
    fk = _font(24, True)
    lh = ft.size + 8
    ph = 40 + (34 if kicker else 0) + lh * len(tl) + (46 if subtitle else 0) + 30
    pw = 980
    img = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, pw - 1, ph - 1), radius=26, fill=(14, 14, 18, 175))
    y = 28
    if kicker:
        d.text((40, y), kicker.upper(), font=fk, fill=(232, 130, 130, 255))
        y += 34
    for ln in tl:
        d.text((40, y), ln, font=ft, fill=(255, 255, 255, 255))
        y += lh
    if subtitle:
        d.text((40, y + 6), subtitle, font=fs, fill=(220, 214, 214, 255))
    return np.array(img)


def split_caption_chunks(text, max_lines=2):
    f = _font(34, True)
    chunks, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if len(_wrap(trial, f, W - 200)) > max_lines and cur:
            chunks.append(cur)
            cur = word
        else:
            cur = trial
            if word[-1] in ".!?" and len(cur) > 45:
                chunks.append(cur)
                cur = ""
    if cur:
        chunks.append(cur)
    return chunks


# ------------------------------------------------------------------ image helpers
def _load_photo(path, longest=1920):
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    s = longest / max(img.size)
    if s < 1:
        img = img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS)
    return img


def _cover(img, w, h):
    return ImageOps.fit(img, (w, h), Image.LANCZOS)


# ------------------------------------------------------------------ clips
def _fade(clip, d=0.4):
    return clip.with_effects([vfx.FadeIn(d), vfx.FadeOut(d)])


def _title_clip(title, subtitle, duration, kicker=""):
    return _fade(ImageClip(title_card_image(title, subtitle, kicker)).with_duration(duration), 0.35)


def _photo_clip(path, duration, label, idx):
    img = _load_photo(path)
    aspect = img.width / img.height
    bg = _cover(img, W, H).filter(ImageFilter.GaussianBlur(26))
    bg = Image.eval(bg, lambda v: int(v * 0.55))
    layers = [ImageClip(np.array(bg)).with_duration(duration)]
    if aspect >= 1.3:          # landscape: fill frame
        fg = _cover(img, int(W * 1.12), int(H * 1.12))
        base = 1.0
    else:                      # portrait / square: whole photo visible over blurred background
        s = (H - 30) / img.height
        fg = img.resize((max(1, int(img.width * s)), H - 30), Image.LANCZOS)
        base = 1.0
    zoom_in = idx % 2 == 0
    amount = 0.07
    if zoom_in:
        fn = lambda t: base * (1 + amount * t / duration)
    else:
        fn = lambda t: base * (1 + amount * (1 - t / duration))
    layers.append(ImageClip(np.array(fg)).with_duration(duration).resized(fn).with_position("center"))
    if label:
        layers.append(ImageClip(label_image(label)).with_duration(duration).with_position((40, 34)))
    return _fade(CompositeVideoClip(layers, size=(W, H)).with_duration(duration), 0.4)


def _caption_clips(text, start, total):
    chunks = split_caption_chunks(text)
    if not chunks:
        return []
    weight = sum(len(c) for c in chunks)
    out, t = [], start
    for c in chunks:
        d = max(1.2, total * len(c) / weight)
        arr = caption_image(c)
        out.append(ImageClip(arr).with_start(t).with_duration(d).with_position((0, H - arr.shape[0] - 34)))
        t += d
    return out


# ------------------------------------------------------------------ music
def make_ambient_music(path: Path, seconds: float, sr=44100):
    """Soft generated background pad (no copyright issues). Used only if bg.mp3 is missing."""
    path.parent.mkdir(parents=True, exist_ok=True)
    n = int(seconds * sr)
    t = np.arange(n) / sr
    chords = [(261.63, 329.63, 392.00, 493.88), (220.00, 261.63, 329.63, 392.00),
              (174.61, 220.00, 261.63, 329.63), (196.00, 246.94, 293.66, 392.00)]
    seg = 8.0
    out = np.zeros(n)
    for i, chord in enumerate(chords * int(seconds // (seg * 4) + 2)):
        s, e = int(i * seg * sr), int(min((i + 1) * seg * sr, n))
        if s >= n:
            break
        tt = t[s:e] - t[s]
        env = np.minimum(1, tt / 2.0) * np.minimum(1, (seg - tt) / 2.0)
        for f in chord:
            out[s:e] += np.sin(2 * np.pi * f * tt) * 0.18 * env
            out[s:e] += np.sin(2 * np.pi * f * 2 * tt) * 0.05 * env
        # gentle pluck on every beat of the arpeggio
        step = 0.5
        for k in range(int(seg / step)):
            ts = k * step
            note = chord[k % len(chord)] * 2
            a, b = int(ts * sr), min(int((ts + 0.45) * sr), len(tt))
            if b > a:
                local = np.arange(b - a) / sr
                out[s + a:s + b] += np.sin(2 * np.pi * note * local) * 0.12 * np.exp(-local * 7)
    out *= 1 + 0.08 * np.sin(2 * np.pi * 0.2 * t)
    out = out / (np.max(np.abs(out)) + 1e-9) * 0.9
    fade = int(2.5 * sr)
    out[-fade:] *= np.linspace(1, 0, fade)
    data = (np.stack([out, out], axis=1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(data.tobytes())
    return path


# ------------------------------------------------------------------ main entry
def _plan_photos(segments, photos_by_section):
    """Every uploaded photo is used: sections with no photo borrow some; unmatched photos go to a gallery."""
    seg_secs = [s["section"] for s in segments]
    plan = {s: list(photos_by_section.get(s, [])) for s in seg_secs}
    extras = [p for sec, ps in photos_by_section.items() if sec not in seg_secs for p in ps]
    pool = [p for ps in photos_by_section.values() for p in ps]
    k = 0
    for s in seg_secs:
        if not plan[s] and extras:
            plan[s] = [extras.pop(0)]
        elif not plan[s] and pool:
            plan[s] = [pool[k % len(pool)]]
            k += 1
    return plan, extras


def _is_video(p):
    return str(p).lower().endswith((".mp4", ".mov", ".m4v", ".webm"))


def _video_clip(path, duration, label):
    clip = VideoFileClip(str(path), audio=False, target_resolution=(H, None))
    if (clip.duration or 0) >= duration:
        clip = clip.subclipped(0, duration)
    else:
        clip = clip.with_effects([vfx.Loop(duration=duration)])
    aspect = clip.w / clip.h
    scale = max(W / clip.w, H / clip.h) if aspect >= 1.3 else min(W / clip.w, H / clip.h)
    clip = clip.resized(scale).with_position("center")
    layers = [ColorClip((W, H), color=(14, 14, 18)).with_duration(duration), clip]
    if label:
        layers.append(ImageClip(label_image(label)).with_duration(duration).with_position((40, 34)))
    return _fade(CompositeVideoClip(layers, size=(W, H)).with_duration(duration), 0.4)


def _media_clip(path, duration, label, idx):
    if _is_video(path):
        return _video_clip(path, duration, label)
    return _photo_clip(path, duration, label, idx)


def _plan_durations(media, need):
    base = []
    for p in media:
        if _is_video(p):
            try:
                with VideoFileClip(str(p), audio=False) as c:
                    d = float(c.duration or 4.0)
            except Exception:
                d = 4.0
            base.append(min(max(d, 3.0), 7.0))
        else:
            base.append(MIN_PHOTO_DUR + 0.4)
    total = sum(base)
    if total < need:
        idx = [i for i, p in enumerate(media) if not _is_video(p)] or list(range(len(media)))
        extra = (need - total) / len(idx)
        for i in idx:
            base[i] += extra
    return base


def _section_clip(seg, media, work_dir, i, dept):
    audio = AudioFileClip(str(synthesize_speech(seg["text"], work_dir / f"seg_{i}.mp3")))
    sub = f"Department of {dept}" if dept else ""
    need = audio.duration + 0.8
    parts, used = [], []
    if media:
        durs = _plan_durations(media, need)
        for j, (p, d) in enumerate(zip(media, durs)):
            try:
                # first clip carries the big title, the others only a small section tag
                parts.append(_media_clip(p, d, seg["title"] if j > 0 else "", j))
                used.append(d)
            except Exception as e:
                print("Skipped media", p, "->", e)
    if parts:
        dur = sum(used)
        visual = concatenate_videoclips(parts, method="compose")
        layers = [visual]
        ov_d = min(3.0, used[0] - 0.3)
        arr = title_overlay_image(seg["title"], sub, f"Part {i + 1}")
        layers.append(ImageClip(arr).with_start(0.2).with_duration(ov_d)
                      .with_position((60, max(40, (H - arr.shape[0]) // 2 - 60)))
                      .with_effects([vfx.CrossFadeIn(0.4), vfx.CrossFadeOut(0.4)]))
    else:  # no usable photo/clip: classic title card
        dur = max(need, 5.0)
        visual = _title_clip(seg["title"], sub, dur, kicker=f"Part {i + 1}")
        layers = [visual]
    layers += _caption_clips(seg["text"], 0.3, min(audio.duration, dur - 0.5))
    return CompositeVideoClip(layers, size=(W, H)).with_duration(dur).with_audio(audio)


def build_video(segments, photos_by_section, work_dir: Path, out_path: Path, dept: str = "") -> Path:
    work_dir.mkdir(parents=True, exist_ok=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    plan, extras = _plan_photos(segments, photos_by_section)
    sections = [_section_clip(seg, plan[seg["section"]], work_dir, i, dept) for i, seg in enumerate(segments)]

    if extras:  # gallery for photos whose section is not part of the script
        g = {"title": "Campus Moments", "section": "__gallery__",
             "text": "A few more glimpses of life at the department."}
        sections.append(_section_clip(g, extras, work_dir, len(segments), dept))

    outro = _fade(ImageClip(title_card_image("Admissions Open",
                                             f"Join the Department of {dept}" if dept else "Apply today",
                                             "Your future starts here")).with_duration(4.0), 0.4)
    final = concatenate_videoclips(sections + [outro], method="compose")

    try:
        if MUSIC_PATH.exists():
            music = AudioFileClip(str(MUSIC_PATH)).with_effects([afx.AudioLoop(duration=final.duration)])
        else:
            music = AudioFileClip(str(make_ambient_music(work_dir / "ambient.wav", final.duration + 1)))
        music = music.with_duration(final.duration).with_volume_scaled(MUSIC_VOLUME)
        music = music.with_effects([afx.AudioFadeOut(2.5)])
        final = final.with_audio(CompositeAudioClip([final.audio, music]))
    except Exception as e:  # music is optional
        print("Music skipped:", e)

    final.write_videofile(str(out_path), fps=FPS, codec="libx264", audio_codec="aac", threads=4,
                          preset="veryfast", ffmpeg_params=["-pix_fmt", "yuv420p"])
    return out_path