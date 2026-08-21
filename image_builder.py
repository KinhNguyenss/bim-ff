import io
import os
import re
import unicodedata
from PIL import Image, ImageDraw, ImageFont

TEMPLATE_PATH = "./templates/naruto_template.png"

def sanitize_text(text: str, default_idx: int = 1) -> str:
    """Loại bỏ triệt để 100% các ký tự tàng hình gây ô vuông và chuẩn hóa Free Fire Nickname"""
    if not text:
        return f"Tuyển thủ {default_idx}"

    s = str(text).strip()
    # 1. Bỏ tiền tố Team/Đội
    s = re.sub(r'^(team|đội|doi)\s*[\-_:.]*\s*', '', s, flags=re.IGNORECASE).strip()

    # 2. Thay thế icon quả táo Apple PUA
    s = s.replace('\uf8ff', '🍎').replace('', '🍎')

    # 3. Lọc sạch TOÀN BỘ khoảng cách tàng hình Free Fire gây lỗi ô vuông □
    s = s.replace('\u3164', ' ')  # Hangul Filler
    s = s.replace('\uffa0', ' ')  # Halfwidth Hangul Filler
    s = s.replace('\u2800', ' ')  # Braille Blank
    s = s.replace('\u200b', '')   # Zero-width space
    s = s.replace('\u200c', '')
    s = s.replace('\u200d', '')
    s = s.replace('\ufeff', '')
    s = s.replace('\u00a0', ' ')

    # 4. Chuẩn hóa nụ cười Free Fire ×͜× thành dạng liền nét chuẩn
    s = s.replace('\u035c', '‿').replace('\u035d', '‿')

    # 5. Xóa các ký tự mã vùng riêng (PUA) không hiển thị được
    cleaned = []
    for c in s:
        code = ord(c)
        if 0xE000 <= code <= 0xF8FE:
            continue
        cleaned.append(c)
    s = "".join(cleaned)

    # Rút gọn khoảng trắng thừa
    s = re.sub(r'\s+', ' ', s).strip()
    s = unicodedata.normalize('NFC', s)
    return s if s else f"Tuyển thủ {default_idx}"

def format_banner_time(raw_time: str) -> str:
    if not raw_time:
        return ""
    try:
        cleaned = raw_time.replace("-", "/").strip()
        parts = cleaned.split(" ")
        date_part = parts[0]
        time_part = parts[1][:5] if len(parts) > 1 else ""
        d_items = date_part.split("/")
        if len(d_items) == 3 and len(d_items[0]) == 4:
            return f"{d_items[2]}/{d_items[1]} {time_part}".strip()
        elif len(d_items) == 3 and len(d_items[2]) == 4:
            return f"{d_items[0]}/{d_items[1]} {time_part}".strip()
        return f"{date_part} {time_part}".strip()
    except Exception:
        return raw_time

def load_font_safe(path: str, size: int):
    if os.path.exists(path):
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass
    return None

def build_font_pack(size: int):
    default_font = ImageFont.load_default()
    
    main_font = (
        load_font_safe("C:/Windows/Fonts/arialbd.ttf", size) or 
        load_font_safe("C:/Windows/Fonts/segoeuib.ttf", size) or 
        default_font
    )
    javanese_font = (
        load_font_safe("C:/Windows/Fonts/javatext.ttf", size) or 
        load_font_safe("C:/Windows/Fonts/seguihis.ttf", size) or 
        main_font
    )
    tibetan_font = (
        load_font_safe("C:/Windows/Fonts/NirmalaB.ttf", size) or 
        load_font_safe("C:/Windows/Fonts/Nirmala.ttf", size) or 
        load_font_safe("C:/Windows/Fonts/seguihis.ttf", size) or 
        main_font
    )
    symbol_font = (
        load_font_safe("C:/Windows/Fonts/seguisym.ttf", size) or 
        load_font_safe("C:/Windows/Fonts/seguihis.ttf", size) or 
        main_font
    )
    cjk_font = (
        load_font_safe("C:/Windows/Fonts/msgothic.ttc", size) or 
        load_font_safe("C:/Windows/Fonts/msyh.ttc", size) or 
        load_font_safe("C:/Windows/Fonts/simsun.ttc", size) or 
        main_font
    )
    emoji_font = load_font_safe("C:/Windows/Fonts/seguiemj.ttf", size) or symbol_font

    return {
        "main": main_font,
        "javanese": javanese_font,
        "tibetan": tibetan_font,
        "symbol": symbol_font,
        "cjk": cjk_font,
        "emoji": emoji_font
    }

def has_glyph(font, char: str) -> bool:
    try:
        mask = font.getmask(char)
        return mask.size[0] > 0 and mask.size[1] > 0
    except Exception:
        return False

def pick_font_for_char(char: str, font_pack: dict):
    code = ord(char)

    if 0xA980 <= code <= 0xA9DF:
        return font_pack["javanese"]
    if 0x0F00 <= code <= 0x0FFF or (0x1B00 <= code <= 0x1B7F) or (0x1960 <= code <= 0x19FF):
        return font_pack["tibetan"]
    if (0x4E00 <= code <= 0x9FFF) or (0x2500 <= code <= 0x259F) or (0x3000 <= code <= 0x303F) or (0x5300 <= code <= 0x53FF):
        return font_pack["cjk"]
    if (0x0370 <= code <= 0x03FF) or (0x2000 <= code <= 0x2BFF):
        return font_pack["symbol"]
    if code >= 0x1F000:
        return font_pack["emoji"]

    if has_glyph(font_pack["main"], char):
        return font_pack["main"]
    for f in [font_pack["cjk"], font_pack["symbol"], font_pack["tibetan"], font_pack["javanese"]]:
        if has_glyph(f, char):
            return f

    return font_pack["main"]

def draw_text_clean(draw, xy, text, font_pack, fill="#FFFFFF", anchor="lm", max_width=None):
    if not text:
        return

    char_items = []
    total_w = 0

    for char in text:
        f = pick_font_for_char(char, font_pack)
        w = f.getlength(char)
        char_items.append((char, f, w))
        total_w += w

    if max_width and total_w > max_width:
        while len(char_items) > 1 and total_w > max_width:
            total_w -= char_items[-1][2]
            char_items.pop()

    x, y = xy
    if anchor == "mm":
        curr_x = x - total_w / 2
    elif anchor == "rm":
        curr_x = x - total_w
    else:
        curr_x = x

    # Vẽ chữ sắc nét, chuẩn từng ký tự
    for char, f, w in char_items:
        draw.text((curr_x, y), char, font=f, fill=fill, anchor="lm")
        curr_x += w

def draw_leaderboard(results: list, time_str: str = "", match_booyahs: list = None) -> io.BytesIO:
    base_img = Image.open(TEMPLATE_PATH).convert("RGBA")
    TARGET_WIDTH = 1600
    TARGET_HEIGHT = 2000
    img = base_img.resize((TARGET_WIDTH, TARGET_HEIGHT), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(img)
    W, H = img.size

    fonts_banner      = build_font_pack(int(H * 0.050))
    fonts_top1_name   = build_font_pack(int(H * 0.021))
    fonts_top1_stats  = build_font_pack(int(H * 0.024))
    fonts_team_name   = build_font_pack(int(H * 0.0160))
    fonts_table_num   = build_font_pack(int(H * 0.0175))
    fonts_map_winner  = build_font_pack(int(H * 0.0135))

    # --- 1. BANNER THỜI GIAN ---
    banner_text = format_banner_time(time_str)
    if banner_text:
        draw_text_clean(
            draw,
            (int(W * 0.435), int(H * 0.158)),
            banner_text,
            fonts_banner,
            fill="#FFFFFF",
            anchor="mm"
        )

    # --- 2. KHUNG TOP 1 (CHAMPION) ---
    if len(results) > 0:
        top1 = results[0]
        top1_name = sanitize_text(top1.get('team_name', ''), 1)
        top1_y = int(H * 0.407)

        draw_text_clean(draw, (int(W * 0.130), top1_y), top1_name, fonts_top1_name, fill="#FFFFFF", anchor="lm", max_width=int(W * 0.170))
        draw_text_clean(draw, (int(W * 0.328), top1_y), str(top1.get('kills', 0)), fonts_top1_stats, fill="#FFFFFF", anchor="mm")
        draw_text_clean(draw, (int(W * 0.395), top1_y), f"{top1.get('booyah', 0):02d}", fonts_top1_stats, fill="#FFFFFF", anchor="mm")
        draw_text_clean(draw, (int(W * 0.455), top1_y), str(top1.get('total_pts', 0)), fonts_top1_stats, fill="#FFFF00", anchor="mm")

    # --- 3. BẢNG TRÁI (TOP 2 ➔ TOP 6) ---
    left_y_start = int(H * 0.478)
    left_row_gap = int(H * 0.0400)

    for i in range(1, min(6, len(results))):
        team = results[i]
        curr_y = int(left_y_start + (i - 1) * left_row_gap)
        t_name = sanitize_text(team.get('team_name', ''), i + 1)

        draw_text_clean(draw, (int(W * 0.142), curr_y), t_name, fonts_team_name, fill="#FFFFFF", anchor="lm", max_width=int(W * 0.165))
        draw_text_clean(draw, (int(W * 0.328), curr_y), str(team.get('kills', 0)), fonts_table_num, fill="#FFFFFF", anchor="mm")
        draw_text_clean(draw, (int(W * 0.395), curr_y), f"{team.get('booyah', 0):02d}", fonts_table_num, fill="#FFFFFF", anchor="mm")
        draw_text_clean(draw, (int(W * 0.455), curr_y), str(team.get('total_pts', 0)), fonts_table_num, fill="#FFEA00", anchor="mm")

    # --- 4. BẢNG PHẢI (TOP 7 ➔ TOP 12) ---
    right_y_start = int(H * 0.442)
    right_row_gap = int(H * 0.0390)

    for i in range(6, min(12, len(results))):
        team = results[i]
        curr_y = int(right_y_start + (i - 6) * right_row_gap)
        t_name = sanitize_text(team.get('team_name', ''), i + 1)

        draw_text_clean(draw, (int(W * 0.618), curr_y), t_name, fonts_team_name, fill="#FFFFFF", anchor="lm", max_width=int(W * 0.155))
        draw_text_clean(draw, (int(W * 0.795), curr_y), str(team.get('kills', 0)), fonts_table_num, fill="#FFFFFF", anchor="mm")
        draw_text_clean(draw, (int(W * 0.860), curr_y), f"{team.get('booyah', 0):02d}", fonts_table_num, fill="#FFFFFF", anchor="mm")
        draw_text_clean(draw, (int(W * 0.930), curr_y), str(team.get('total_pts', 0)), fonts_table_num, fill="#FFEA00", anchor="mm")

    # --- 5. TÊN ĐỘI BOOYAH TỪNG MAP DƯỚI CÙNG ---
    map_x_centers = [
        int(W * 0.165), int(W * 0.340), int(W * 0.512),
        int(W * 0.685), int(W * 0.860)
    ]
    map_y = int(H * 0.830)

    badge_overlay = Image.new("RGBA", img.size, (255, 255, 255, 0))
    overlay_draw = ImageDraw.Draw(badge_overlay)

    if match_booyahs:
        for idx, winner_name in enumerate(match_booyahs[:5]):
            if idx < len(map_x_centers) and winner_name:
                cx = map_x_centers[idx]
                box_w = int(W * 0.075)
                box_h = int(H * 0.013)

                overlay_draw.rounded_rectangle(
                    [cx - box_w, map_y - box_h, cx + box_w, map_y + box_h],
                    radius=int(H * 0.005),
                    fill=(0, 0, 0, 195),
                    outline=(255, 255, 255, 60),
                    width=1
                )

        img = Image.alpha_composite(img, badge_overlay)
        draw = ImageDraw.Draw(img)

        for idx, winner_name in enumerate(match_booyahs[:5]):
            if idx < len(map_x_centers) and winner_name:
                c_name = sanitize_text(winner_name, idx + 1)
                draw_text_clean(
                    draw,
                    (map_x_centers[idx], map_y),
                    c_name,
                    fonts_map_winner,
                    fill="#FFFFFF",
                    anchor="mm",
                    max_width=int(W * 0.140)
                )

    buf = io.BytesIO()
    img.save(buf, format="PNG", compress_level=1)
    buf.seek(0)
    return buf