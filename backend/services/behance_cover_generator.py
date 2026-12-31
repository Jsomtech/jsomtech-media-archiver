"""Production Pillow Cover Design Generator & 1400px Behance Showcase Plate Renderer.

Preserves original poster aspect ratios (zero stretching, zero logo/typography distortion)
while composing Retina 1616×1264 (2x Behance 808×632) covers and 1400px showcase plates.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from backend.app.security import safe_resolve_within, sanitize_filename_component
from backend.services.storage import ArchiveStorageService

# Official Behance 2x Retina Cover Dimensions (exact 808x632 aspect ratio)
COVER_RETINA_SIZE = (1616, 1264)
COVER_STANDARD_SIZE = (808, 632)
PLATE_WIDTH = 1400

JSOM_NAVY = (0, 34, 68)
JSOM_NAVY_MID = (26, 40, 83)
JSOM_MIDNIGHT = (6, 18, 36)
JSOM_LIME = (151, 248, 39)
WHITE = (255, 255, 255)
SLATE_LIGHT = (244, 246, 250)
SLATE_MUTED = (148, 163, 184)


def _hex_to_rgb(hex_color: str, fallback: Tuple[int, int, int] = JSOM_NAVY) -> Tuple[int, int, int]:
    clean = (hex_color or "").strip().lstrip("#")
    if len(clean) == 6:
        try:
            return (int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16))
        except ValueError:
            return fallback
    return fallback


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Resolve crisp Windows/Linux TrueType fonts with clean fallback."""
    candidates = (
        [
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for fp in candidates:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: Any, max_width: int, max_lines: int = 3) -> List[str]:
    words = (text or "").split()
    lines: List[str] = []
    cur = ""
    for w in words:
        test = f"{cur} {w}".strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
            if len(lines) >= max_lines - 1:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    return lines


def _make_gradient_bg(size: Tuple[int, int], top_rgb: Tuple[int, int, int], bot_rgb: Tuple[int, int, int]) -> Image.Image:
    w, h = size
    base = Image.new("RGB", (w, h), top_rgb)
    draw = ImageDraw.Draw(base)
    for y in range(h):
        t = y / max(h - 1, 1)
        r = int(top_rgb[0] + (bot_rgb[0] - top_rgb[0]) * t)
        g = int(top_rgb[1] + (bot_rgb[1] - top_rgb[1]) * t)
        b = int(top_rgb[2] + (bot_rgb[2] - top_rgb[2]) * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))
    return base


def _place_undistorted_poster_with_shadow(
    canvas: Image.Image,
    poster_path: Path,
    box: Tuple[int, int, int, int],
    *,
    corner_radius: int = 18,
    frame_border_rgb: Optional[Tuple[int, int, int]] = (255, 255, 255),
    shadow_alpha: int = 105,
) -> Optional[Tuple[int, int, int, int]]:
    """Contain-fit a poster inside `box` WITHOUT distorting or cropping logos/typography, with crisp shadow."""
    if not poster_path.exists():
        return None
    bx, by, bw, bh = box
    try:
        with Image.open(poster_path) as raw:
            poster = raw.convert("RGB")
            fitted = ImageOps.contain(poster, (bw, bh), method=Image.Resampling.LANCZOS)
    except Exception:
        return None

    fw, fh = fitted.size
    px = bx + (bw - fw) // 2
    py = by + (bh - fh) // 2

    # Soft studio drop shadow
    rgba_canvas = canvas.convert("RGBA")
    shadow_pad = 36
    shadow_layer = Image.new("RGBA", rgba_canvas.size, (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_layer)
    sdraw.rounded_rectangle(
        [px + 8, py + 16, px + fw + 8, py + fh + 16],
        radius=corner_radius,
        fill=(0, 10, 24, shadow_alpha),
    )
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=18))
    rgba_canvas = Image.alpha_composite(rgba_canvas, shadow_layer)

    # Rounded mask preserving 100% of poster interior
    mask = Image.new("L", (fw, fh), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle([0, 0, fw, fh], radius=corner_radius, fill=255)

    poster_rgba = fitted.convert("RGBA")
    rgba_canvas.paste(poster_rgba, (px, py), mask)

    if frame_border_rgb:
        fdraw = ImageDraw.Draw(rgba_canvas)
        fdraw.rounded_rectangle(
            [px, py, px + fw, py + fh],
            radius=corner_radius,
            outline=(*frame_border_rgb, 60),
            width=2,
        )

    canvas.paste(rgba_canvas.convert("RGB"))
    return (px, py, fw, fh)


class BehanceCoverGenerator:
    """Generates Behance covers (4 templates) and 1400px showcase plates without artwork distortion."""

    def __init__(self, storage: ArchiveStorageService) -> None:
        self.storage = storage

    def _resolve_backdrop(
        self, background_style: str, palette: List[str]
    ) -> Tuple[Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int], Tuple[int, int, int]]:
        """Return (top_rgb, bot_rgb, text_rgb, accent_rgb)."""
        if background_style == "clean_studio":
            return (SLATE_LIGHT, (226, 232, 240), JSOM_NAVY, JSOM_NAVY_MID)
        if background_style == "deep_midnight":
            return (JSOM_MIDNIGHT, JSOM_NAVY, WHITE, JSOM_LIME)
        if background_style == "palette_adaptive" and palette:
            p0 = _hex_to_rgb(palette[0], JSOM_NAVY)
            # Darken primary color gracefully for crisp legible editorial contrast
            top = (max(8, int(p0[0] * 0.45)), max(12, int(p0[1] * 0.45)), max(22, int(p0[2] * 0.55)))
            bot = (max(4, int(p0[0] * 0.22)), max(8, int(p0[1] * 0.22)), max(16, int(p0[2] * 0.30)))
            return (top, bot, WHITE, JSOM_LIME)
        return (JSOM_NAVY, JSOM_NAVY_MID, WHITE, JSOM_LIME)

    def generate_cover(
        self,
        *,
        project_slug: str,
        template: str,
        headline: str,
        subtitle: str,
        category: str,
        palette: List[str],
        poster_paths: List[Path],
        background_style: str = "jsomtech_navy",
        show_palette_bar: bool = True,
        show_brand_badge: bool = True,
    ) -> Tuple[Path, Path]:
        """Render 1616x1264 Retina cover + 808x632 standard Behance cover and save to Behance_Portfolio/Covers/."""
        self.storage.ensure_structure()
        top_rgb, bot_rgb, text_rgb, accent_rgb = self._resolve_backdrop(background_style, palette)
        canvas = _make_gradient_bg(COVER_RETINA_SIZE, top_rgb, bot_rgb)
        draw = ImageDraw.Draw(canvas)

        w, h = COVER_RETINA_SIZE
        # Subtle architectural grid hairlines
        grid_color = (255, 255, 255) if text_rgb == WHITE else JSOM_NAVY
        grid_overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(grid_overlay)
        for gx in range(120, w, 160):
            gdraw.line([(gx, 0), (gx, h)], fill=(*grid_color, 12), width=1)
        for gy in range(120, h, 160):
            gdraw.line([(0, gy), (w, gy)], fill=(*grid_color, 12), width=1)
        canvas = Image.alpha_composite(canvas.convert("RGBA"), grid_overlay).convert("RGB")
        draw = ImageDraw.Draw(canvas)

        # Top brand accent stripe
        draw.rectangle([0, 0, w, 10], fill=JSOM_LIME)

        font_badge = _load_font(22, bold=True)
        font_cat = _load_font(26, bold=True)
        font_title = _load_font(64, bold=True)
        font_title_sm = _load_font(48, bold=True)
        font_sub = _load_font(28, bold=False)
        font_meta = _load_font(22, bold=False)

        sub_color = SLATE_MUTED if text_rgb == WHITE else (71, 85, 105)

        if template == "landscape_cover":
            # Left editorial typography column + Right undistorted focal poster
            if show_brand_badge:
                draw.rounded_rectangle([84, 84, 344, 134], radius=25, fill=JSOM_LIME)
                draw.text((112, 95), "JSOMTECH STUDIO", font=font_badge, fill=JSOM_NAVY)

            draw.text((84, 178), category.upper(), font=font_cat, fill=accent_rgb)
            lines = _wrap_text(draw, headline, font_title, max_width=640, max_lines=3)
            ty = 230
            for ln in lines:
                draw.text((84, ty), ln, font=font_title, fill=text_rgb)
                ty += 78

            sub_lines = _wrap_text(draw, subtitle, font_sub, max_width=620, max_lines=3)
            sy = ty + 24
            for ln in sub_lines:
                draw.text((84, sy), ln, font=font_sub, fill=sub_color)
                sy += 40

            if show_palette_bar and palette:
                py = h - 155
                draw.text((84, py - 36), "EXTRACTED PALETTE", font=font_meta, fill=sub_color)
                for idx, hx in enumerate(palette[:5]):
                    sx = 84 + idx * 96
                    draw.rounded_rectangle([sx, py, sx + 78, py + 52], radius=12, fill=_hex_to_rgb(hx))
                    draw.rounded_rectangle([sx, py, sx + 78, py + 52], radius=12, outline=WHITE, width=2)

            if poster_paths:
                _place_undistorted_poster_with_shadow(
                    canvas, poster_paths[0], (770, 95, 760, 1074), corner_radius=24
                )

        elif template == "campaign_preview":
            # Editorial top header + 3-poster undistorted campaign showcase strip
            if show_brand_badge:
                draw.rounded_rectangle([84, 68, 344, 114], radius=22, fill=JSOM_LIME)
                draw.text((112, 78), "JSOMTECH STUDIO", font=font_badge, fill=JSOM_NAVY)
            draw.text((374, 78), f"•  {category.upper()}", font=font_cat, fill=accent_rgb)

            title_lines = _wrap_text(draw, headline, font_title_sm, max_width=w - 168, max_lines=2)
            ty = 140
            for ln in title_lines:
                draw.text((84, ty), ln, font=font_title_sm, fill=text_rgb)
                ty += 60
            draw.text((84, ty + 8), subtitle[:110], font=font_sub, fill=sub_color)

            showcase = poster_paths[:3]
            if len(showcase) == 1:
                _place_undistorted_poster_with_shadow(canvas, showcase[0], (260, 310, 1096, 860))
            elif len(showcase) == 2:
                _place_undistorted_poster_with_shadow(canvas, showcase[0], (84, 320, 700, 840))
                _place_undistorted_poster_with_shadow(canvas, showcase[1], (832, 320, 700, 840))
            elif len(showcase) >= 3:
                _place_undistorted_poster_with_shadow(canvas, showcase[0], (84, 360, 446, 760))
                _place_undistorted_poster_with_shadow(canvas, showcase[1], (560, 300, 496, 860))
                _place_undistorted_poster_with_shadow(canvas, showcase[2], (1086, 360, 446, 760))

        elif template == "brand_identity":
            # Left framed primary brand poster + Right identity spec card with palette swatches
            if poster_paths:
                _place_undistorted_poster_with_shadow(
                    canvas, poster_paths[0], (84, 96, 780, 1072), corner_radius=24
                )

            rx = 920
            if show_brand_badge:
                draw.rounded_rectangle([rx, 96, rx + 260, 146], radius=24, fill=JSOM_LIME)
                draw.text((rx + 28, 107), "BRAND IDENTITY", font=font_badge, fill=JSOM_NAVY)

            lines = _wrap_text(draw, headline, font_title_sm, max_width=610, max_lines=3)
            ty = 190
            for ln in lines:
                draw.text((rx, ty), ln, font=font_title_sm, fill=text_rgb)
                ty += 62

            sub_lines = _wrap_text(draw, subtitle, font_sub, max_width=600, max_lines=3)
            sy = ty + 20
            for ln in sub_lines:
                draw.text((rx, sy), ln, font=font_sub, fill=sub_color)
                sy += 38

            # Color specification cards
            if show_palette_bar and palette:
                cy = max(sy + 44, 560)
                draw.text((rx, cy), "COLOR SYSTEM", font=font_meta, fill=accent_rgb)
                cy += 42
                for hx in palette[:5]:
                    draw.rounded_rectangle([rx, cy, rx + 580, cy + 78], radius=16, fill=_hex_to_rgb(hx))
                    draw.rounded_rectangle([rx, cy, rx + 580, cy + 78], radius=16, outline=WHITE, width=2)
                    # Legible label pill
                    draw.rounded_rectangle([rx + 18, cy + 20, rx + 168, cy + 58], radius=10, fill=JSOM_NAVY)
                    draw.text((rx + 34, cy + 27), hx.upper(), font=font_meta, fill=WHITE)
                    cy += 96

        else:
            # multi_poster_composition: 2x2 studio composition with crisp top editorial bar
            if show_brand_badge:
                draw.rounded_rectangle([84, 56, 344, 102], radius=22, fill=JSOM_LIME)
                draw.text((112, 66), "JSOMTECH STUDIO", font=font_badge, fill=JSOM_NAVY)
            draw.text((374, 62), headline[:54], font=_load_font(34, bold=True), fill=text_rgb)
            draw.text((374, 108), f"{category}  •  {subtitle[:72]}", font=font_meta, fill=sub_color)

            slots = [
                (84, 174, 700, 494),
                (832, 174, 700, 494),
                (84, 706, 700, 494),
                (832, 706, 700, 494),
            ]
            featured = poster_paths[:4]
            if len(featured) == 1:
                _place_undistorted_poster_with_shadow(canvas, featured[0], (220, 190, 1176, 980))
            elif len(featured) == 2:
                _place_undistorted_poster_with_shadow(canvas, featured[0], (84, 210, 700, 940))
                _place_undistorted_poster_with_shadow(canvas, featured[1], (832, 210, 700, 940))
            else:
                for pth, box in zip(featured, slots):
                    _place_undistorted_poster_with_shadow(canvas, pth, box, corner_radius=16)

        safe_slug = sanitize_filename_component(project_slug, max_length=60)
        retina_path = safe_resolve_within(
            self.storage.behance_covers_dir, f"{safe_slug}_cover_1616x1264.jpg"
        )
        std_path = safe_resolve_within(
            self.storage.behance_covers_dir, f"{safe_slug}_cover_808x632.jpg"
        )

        canvas.save(retina_path, format="JPEG", quality=95, subsampling=0)
        std_img = canvas.resize(COVER_STANDARD_SIZE, Image.Resampling.LANCZOS)
        std_img.save(std_path, format="JPEG", quality=95, subsampling=0)
        return retina_path, std_path

    def render_showcase_plate(
        self,
        *,
        project_slug: str,
        section_id: str,
        heading: str,
        layout: str,
        narrative: str,
        palette: List[str],
        poster_paths: List[Path],
    ) -> Optional[Path]:
        """Render a 1400px-wide Behance showcase plate for export packages (never distorts posters)."""
        self.storage.ensure_structure()
        safe_slug = sanitize_filename_component(project_slug, max_length=48)
        safe_sec = sanitize_filename_component(section_id, max_length=24)
        out_path = safe_resolve_within(
            self.storage.behance_layouts_dir, f"{safe_slug}_{safe_sec}_1400w.jpg"
        )

        font_head = _load_font(42, bold=True)
        font_body = _load_font(24, bold=False)
        font_chip = _load_font(22, bold=True)

        if layout == "palette_plate":
            canvas = _make_gradient_bg((PLATE_WIDTH, 680), JSOM_NAVY, JSOM_NAVY_MID)
            draw = ImageDraw.Draw(canvas)
            draw.rectangle([0, 0, PLATE_WIDTH, 8], fill=JSOM_LIME)
            draw.text((80, 68), heading, font=font_head, fill=WHITE)
            y = 136
            for ln in _wrap_text(draw, narrative, font_body, PLATE_WIDTH - 160, 3):
                draw.text((80, y), ln, font=font_body, fill=SLATE_MUTED)
                y += 34

            swatches = palette[:5] or ["#002244", "#1A2853", "#97F827"]
            gap = 28
            sw_w = (PLATE_WIDTH - 160 - gap * (len(swatches) - 1)) // len(swatches)
            for idx, hx in enumerate(swatches):
                sx = 80 + idx * (sw_w + gap)
                sy = 270
                draw.rounded_rectangle([sx, sy, sx + sw_w, sy + 290], radius=22, fill=_hex_to_rgb(hx))
                draw.rounded_rectangle([sx, sy, sx + sw_w, sy + 290], radius=22, outline=WHITE, width=2)
                draw.rounded_rectangle([sx + 18, sy + 220, sx + sw_w - 18, sy + 270], radius=12, fill=JSOM_NAVY)
                draw.text((sx + 36, sy + 232), hx.upper(), font=font_chip, fill=WHITE)

            canvas.save(out_path, format="JPEG", quality=94, subsampling=0)
            return out_path

        if not poster_paths:
            return None

        if layout == "device_mockup":
            canvas = _make_gradient_bg((PLATE_WIDTH, 1180), SLATE_LIGHT, (226, 232, 240))
            draw = ImageDraw.Draw(canvas)
            draw.text((80, 64), heading, font=font_head, fill=JSOM_NAVY)
            y = 128
            for ln in _wrap_text(draw, narrative, font_body, PLATE_WIDTH - 160, 2):
                draw.text((80, y), ln, font=font_body, fill=(71, 85, 105))
                y += 34

            # Sleek smartphone bezel framing the undistorted poster
            fx, fy, fw, fh = 420, 230, 560, 880
            draw.rounded_rectangle([fx - 18, fy - 18, fx + fw + 18, fy + fh + 18], radius=54, fill=JSOM_NAVY)
            draw.rounded_rectangle([fx, fy, fx + fw, fy + fh], radius=40, fill=WHITE)
            draw.rounded_rectangle([fx + 210, fy + 16, fx + 350, fy + 32], radius=8, fill=JSOM_NAVY)
            _place_undistorted_poster_with_shadow(
                canvas, poster_paths[0], (fx + 26, fy + 64, fw - 52, fh - 120), corner_radius=18, shadow_alpha=45
            )
            canvas.save(out_path, format="JPEG", quality=94, subsampling=0)
            return out_path

        if layout == "billboard_mockup":
            canvas = _make_gradient_bg((PLATE_WIDTH, 980), JSOM_MIDNIGHT, JSOM_NAVY)
            draw = ImageDraw.Draw(canvas)
            draw.text((80, 60), heading, font=font_head, fill=WHITE)
            y = 124
            for ln in _wrap_text(draw, narrative, font_body, PLATE_WIDTH - 160, 2):
                draw.text((80, y), ln, font=font_body, fill=SLATE_MUTED)
                y += 34

            # Architectural outdoor frame
            draw.rounded_rectangle([96, 224, PLATE_WIDTH - 96, 868], radius=24, fill=(15, 23, 42), outline=JSOM_LIME, width=3)
            _place_undistorted_poster_with_shadow(
                canvas, poster_paths[0], (124, 250, PLATE_WIDTH - 248, 592), corner_radius=14
            )
            # Support pedestal
            draw.rectangle([PLATE_WIDTH // 2 - 42, 868, PLATE_WIDTH // 2 + 42, 980], fill=(30, 41, 59))
            canvas.save(out_path, format="JPEG", quality=94, subsampling=0)
            return out_path

        if layout in {"two_up_grid", "before_after"} and len(poster_paths) >= 2:
            canvas = _make_gradient_bg((PLATE_WIDTH, 1020), SLATE_LIGHT, (236, 240, 247))
            draw = ImageDraw.Draw(canvas)
            draw.text((80, 56), heading, font=font_head, fill=JSOM_NAVY)
            y = 118
            for ln in _wrap_text(draw, narrative, font_body, PLATE_WIDTH - 160, 2):
                draw.text((80, y), ln, font=font_body, fill=(71, 85, 105))
                y += 34
            _place_undistorted_poster_with_shadow(canvas, poster_paths[0], (80, 220, 600, 720))
            _place_undistorted_poster_with_shadow(canvas, poster_paths[1], (720, 220, 600, 720))
            if layout == "before_after":
                draw.rounded_rectangle([80, 954, 240, 994], radius=12, fill=JSOM_NAVY)
                draw.text((104, 962), "VARIATION A", font=font_chip, fill=JSOM_LIME)
                draw.rounded_rectangle([720, 954, 880, 994], radius=12, fill=JSOM_NAVY)
                draw.text((744, 962), "VARIATION B", font=font_chip, fill=JSOM_LIME)
            canvas.save(out_path, format="JPEG", quality=94, subsampling=0)
            return out_path

        if layout == "three_up_grid" and len(poster_paths) >= 3:
            canvas = _make_gradient_bg((PLATE_WIDTH, 860), SLATE_LIGHT, (236, 240, 247))
            draw = ImageDraw.Draw(canvas)
            draw.text((80, 52), heading, font=font_head, fill=JSOM_NAVY)
            _place_undistorted_poster_with_shadow(canvas, poster_paths[0], (80, 150, 390, 640))
            _place_undistorted_poster_with_shadow(canvas, poster_paths[1], (505, 150, 390, 640))
            _place_undistorted_poster_with_shadow(canvas, poster_paths[2], (930, 150, 390, 640))
            canvas.save(out_path, format="JPEG", quality=94, subsampling=0)
            return out_path

        # Full-width single showcase plate
        canvas = _make_gradient_bg((PLATE_WIDTH, 1180), JSOM_NAVY, JSOM_NAVY_MID)
        draw = ImageDraw.Draw(canvas)
        draw.text((80, 56), heading, font=font_head, fill=WHITE)
        y = 118
        for ln in _wrap_text(draw, narrative, font_body, PLATE_WIDTH - 160, 2):
            draw.text((80, y), ln, font=font_body, fill=SLATE_MUTED)
            y += 34
        _place_undistorted_poster_with_shadow(canvas, poster_paths[0], (100, 210, 1200, 910))
        canvas.save(out_path, format="JPEG", quality=94, subsampling=0)
        return out_path

    def render_seamless_case_study(
        self,
        *,
        project_uid: str,
        title: str,
        category: str,
        brand_or_client: str,
        visual_theme: str,
        introduction: str,
        overview: str,
        creative_objectives: str,
        design_concept: str,
        visual_direction: str,
        conclusion: str,
        tags: List[str],
        plate_paths: List[Path],
    ) -> Path:
        """Stitch an agency-grade single seamless 1400px Behance Case Study image (under 9.5MB sRGB)."""
        self.storage.ensure_structure()
        font_badge = _load_font(22, bold=True)
        font_hero = _load_font(54, bold=True)
        font_sub = _load_font(26, bold=False)
        font_h3 = _load_font(24, bold=True)
        font_body = _load_font(22, bold=False)
        font_tag = _load_font(20, bold=True)

        # 1. Hero Header Block (1400 x 520)
        hero = _make_gradient_bg((PLATE_WIDTH, 520), JSOM_NAVY, JSOM_NAVY_MID)
        hdraw = ImageDraw.Draw(hero)
        hdraw.rectangle([0, 0, PLATE_WIDTH, 10], fill=JSOM_LIME)
        hdraw.rounded_rectangle([80, 56, 360, 102], radius=22, fill=JSOM_LIME)
        hdraw.text((108, 66), "JSOMTECH PORTFOLIO", font=font_badge, fill=JSOM_NAVY)
        hdraw.text((390, 66), f"{brand_or_client.upper()}  •  {category.upper()}", font=font_badge, fill=JSOM_LIME)

        ty = 136
        for ln in _wrap_text(hdraw, title, font_hero, PLATE_WIDTH - 160, 2):
            hdraw.text((80, ty), ln, font=font_hero, fill=WHITE)
            ty += 68

        iy = ty + 18
        for ln in _wrap_text(hdraw, introduction, font_sub, PLATE_WIDTH - 160, 4):
            hdraw.text((80, iy), ln, font=font_sub, fill=(226, 232, 240))
            iy += 36

        hdraw.text((80, 464), visual_theme[:110], font=font_body, fill=SLATE_MUTED)

        # 2. Narrative Editorial 2-Column Block (1400 x 560)
        editorial = Image.new("RGB", (PLATE_WIDTH, 560), WHITE)
        edraw = ImageDraw.Draw(editorial)
        edraw.rectangle([0, 0, PLATE_WIDTH, 2], fill=(226, 232, 240))
        col_w = 590
        blocks = [
            (80, 48, "PROJECT OVERVIEW", overview),
            (730, 48, "CREATIVE OBJECTIVES", creative_objectives),
            (80, 300, "DESIGN CONCEPT", design_concept),
            (730, 300, "VISUAL DIRECTION", visual_direction),
        ]
        for bx, by, heading_txt, body_txt in blocks:
            edraw.rectangle([bx, by, bx + 44, by + 5], fill=JSOM_LIME)
            edraw.text((bx, by + 16), heading_txt, font=font_h3, fill=JSOM_NAVY)
            cy = by + 54
            clean_body = " ".join((body_txt or "").replace("\n", " ").split())
            for ln in _wrap_text(edraw, clean_body, font_body, col_w, 5):
                edraw.text((bx, cy), ln, font=font_body, fill=(51, 65, 85))
                cy += 31

        # 3. Load Rendered 1400px Plates
        loaded_plates: List[Image.Image] = []
        for pth in plate_paths:
            if not pth.exists():
                continue
            try:
                with Image.open(pth) as im:
                    rgb = im.convert("RGB")
                    if rgb.width != PLATE_WIDTH:
                        nh = max(1, int(round(rgb.height * (PLATE_WIDTH / float(rgb.width)))))
                        rgb = rgb.resize((PLATE_WIDTH, nh), Image.Resampling.LANCZOS)
                    loaded_plates.append(rgb.copy())
            except Exception:
                continue

        # 4. Conclusion & Tag Footer Block (1400 x 360)
        footer = _make_gradient_bg((PLATE_WIDTH, 360), JSOM_NAVY, JSOM_MIDNIGHT)
        fdraw = ImageDraw.Draw(footer)
        fdraw.rectangle([0, 0, PLATE_WIDTH, 6], fill=JSOM_LIME)
        fdraw.text((80, 48), "CONCLUSION & CREDITS", font=font_h3, fill=JSOM_LIME)
        fy = 92
        for ln in _wrap_text(fdraw, conclusion, font_sub, PLATE_WIDTH - 160, 3):
            fdraw.text((80, fy), ln, font=font_sub, fill=WHITE)
            fy += 36

        # Tag chips
        tx = 80
        ty_tag = 224
        for tag in tags[:7]:
            chip_txt = f"#{tag}"
            tb = fdraw.textbbox((0, 0), chip_txt, font=font_tag)
            cw = (tb[2] - tb[0]) + 32
            if tx + cw > PLATE_WIDTH - 80:
                break
            fdraw.rounded_rectangle([tx, ty_tag, tx + cw, ty_tag + 40], radius=20, fill=JSOM_NAVY_MID, outline=(255, 255, 255), width=1)
            fdraw.text((tx + 16, ty_tag + 8), chip_txt, font=font_tag, fill=JSOM_LIME)
            tx += cw + 12

        fdraw.text(
            (80, 298),
            "JSOMTECH – Digital Solutions & Technology Innovation  •  jsomtech.com  •  facebook.com/Jsomtech",
            font=font_body,
            fill=SLATE_MUTED,
        )

        # Stitch vertically into one seamless high-resolution agency presentation board
        segments = [hero, editorial, *loaded_plates, footer]
        total_h = sum(seg.height for seg in segments)
        stitched = Image.new("RGB", (PLATE_WIDTH, total_h), WHITE)
        y_cursor = 0
        for seg in segments:
            stitched.paste(seg, (0, y_cursor))
            y_cursor += seg.height

        safe_uid = sanitize_filename_component(project_uid, max_length=24)
        out_path = safe_resolve_within(
            self.storage.behance_layouts_dir, f"{safe_uid}_case_study_1400w.jpg"
        )

        # Keep crisp sRGB JPEG safely under Behance's 10MB recommended single-file size
        quality = 90
        while quality >= 72:
            stitched.save(out_path, format="JPEG", quality=quality, optimize=True, progressive=True)
            if out_path.stat().st_size <= 9_400_000:
                break
            quality -= 6

        return out_path
