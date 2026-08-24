import io
import os
import re
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


# ============================================================
# CẤU HÌNH
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

TEMPLATE_PATH = BASE_DIR / "templates" / "naruto_template.png"

FONT_DIR = BASE_DIR / "fonts"


# ============================================================
# FONT
# ============================================================

# Font bạn đang có trên máy
FONT_REGULAR = FONT_DIR / "NotoSansMono-Regular.ttf"
FONT_BOLD = FONT_DIR / "NotoSansMono-Bold.ttf"

# Font phụ nếu có
FONT_ROBOTO_BOLD = FONT_DIR / "Roboto-Bold.ttf"


def load_font(path, size):
    """
    Load font an toàn.
    Không dùng font Windows.
    """

    try:
        if path.exists():
            return ImageFont.truetype(
                str(path),
                int(size)
            )
    except Exception as e:
        print(f"⚠️ Không thể load font {path}: {e}")

    return None


def get_font(size, bold=False):
    """
    Lấy font trực tiếp từ thư mục fonts/
    """

    if bold:
        candidates = [
            FONT_BOLD,
            FONT_ROBOTO_BOLD,
            FONT_REGULAR,
        ]
    else:
        candidates = [
            FONT_REGULAR,
            FONT_BOLD,
        ]

    for path in candidates:

        font = load_font(
            path,
            size
        )

        if font is not None:
            return font

    # Tuyệt đối không crash bot nếu font bị thiếu
    print(
        "⚠️ Không tìm thấy font trong thư mục fonts/. "
        "Đang dùng font mặc định."
    )

    return ImageFont.load_default()


def check_fonts():
    """
    Kiểm tra font khi module được load.
    """

    print("========================================")
    print("🔤 KIỂM TRA FONT BẢNG XẾP HẠNG")
    print("========================================")
    print(f"📁 Font directory: {FONT_DIR}")

    print(
        f"Regular: "
        f"{'✅' if FONT_REGULAR.exists() else '❌'} "
        f"{FONT_REGULAR.name}"
    )

    print(
        f"Bold:    "
        f"{'✅' if FONT_BOLD.exists() else '❌'} "
        f"{FONT_BOLD.name}"
    )

    print(
        f"Roboto:  "
        f"{'✅' if FONT_ROBOTO_BOLD.exists() else '❌'} "
        f"{FONT_ROBOTO_BOLD.name}"
    )

    print("========================================")


check_fonts()


# ============================================================
# XỬ LÝ TEXT
# ============================================================

def sanitize_text(
    text: str,
    default_idx: int = 1
) -> str:
    """
    Làm sạch tên người chơi / tên đội.

    Giữ lại Unicode hợp lệ:
    - Tiếng Việt
    - Latin
    - Ký tự đặc biệt
    - Một số symbol
    - CJK
    - Emoji nếu font hỗ trợ
    """

    if text is None:
        return f"Tuyển thủ {default_idx}"

    try:
        s = str(text).strip()
    except Exception:
        return f"Tuyển thủ {default_idx}"

    if not s:
        return f"Tuyển thủ {default_idx}"

    # Loại prefix team/đội nếu API trả về
    s = re.sub(
        r"^(team|đội|doi)\s*[\-_:.]*\s*",
        "",
        s,
        flags=re.IGNORECASE
    ).strip()

    # ========================================================
    # Khoảng trắng đặc biệt
    # ========================================================

    # Hangul Filler
    s = s.replace("\u3164", " ")

    # Halfwidth Hangul Filler
    s = s.replace("\uffa0", " ")

    # Braille Blank
    s = s.replace("\u2800", " ")

    # Zero Width Space
    s = s.replace("\u200b", "")

    # Zero Width Non-Joiner
    s = s.replace("\u200c", "")

    # Zero Width Joiner
    # Giữ ZWJ có thể giúp emoji ghép nếu font hỗ trợ
    # nên KHÔNG xóa ở đây.

    # BOM
    s = s.replace("\ufeff", "")

    # Non-breaking space
    s = s.replace("\u00a0", " ")

    # Apple logo
    s = s.replace("\uf8ff", "🍎")
    s = s.replace("", "🍎")

    # Một số combining character Free Fire
    s = s.replace("\u035c", "‿")
    s = s.replace("\u035d", "‿")

    # ========================================================
    # Private Use Area
    # ========================================================

    cleaned = []

    for char in s:

        code = ord(char)

        # Private Use Area
        if 0xE000 <= code <= 0xF8FF:
            continue

        cleaned.append(char)

    s = "".join(cleaned)

    # ========================================================
    # Chuẩn hóa Unicode
    # ========================================================

    s = unicodedata.normalize(
        "NFC",
        s
    )

    # Gom nhiều khoảng trắng
    s = re.sub(
        r"\s+",
        " ",
        s
    ).strip()

    if not s:
        return f"Tuyển thủ {default_idx}"

    return s


# ============================================================
# FORMAT THỜI GIAN
# ============================================================

def format_banner_time(raw_time: str) -> str:

    if not raw_time:
        return ""

    try:

        cleaned = str(raw_time).strip()

        cleaned = cleaned.replace(
            "-",
            "/"
        )

        parts = cleaned.split()

        date_part = parts[0]

        time_part = (
            parts[1][:5]
            if len(parts) > 1
            else ""
        )

        d_items = date_part.split("/")

        # YYYY/MM/DD
        if (
            len(d_items) == 3
            and len(d_items[0]) == 4
        ):

            return (
                f"{d_items[2]}/"
                f"{d_items[1]} "
                f"{time_part}"
            ).strip()

        # DD/MM/YYYY
        elif (
            len(d_items) == 3
            and len(d_items[2]) == 4
        ):

            return (
                f"{d_items[0]}/"
                f"{d_items[1]} "
                f"{time_part}"
            ).strip()

        return (
            f"{date_part} "
            f"{time_part}"
        ).strip()

    except Exception:

        return str(raw_time)


# ============================================================
# KIỂM TRA KÝ TỰ
# ============================================================

def has_glyph(font, char: str) -> bool:

    if not char:
        return False

    try:

        # getbbox ổn định hơn việc chỉ kiểm tra getmask
        bbox = font.getbbox(char)

        if bbox is None:
            return False

        return (
            bbox[2] > bbox[0]
            or bbox[3] > bbox[1]
        )

    except Exception:

        return False


def pick_font_for_char(
    char: str,
    font_pack: dict
):
    """
    Chọn font phù hợp.

    Hiện tại NotoSansMono là font chính.
    Nếu ký tự không được hỗ trợ thì thử
    các font fallback có sẵn.
    """

    if not char:
        return font_pack["main"]

    # ========================================================
    # Font chính
    # ========================================================

    main_font = font_pack["main"]

    if has_glyph(
        main_font,
        char
    ):
        return main_font

    # ========================================================
    # Fallback
    # ========================================================

    for font_key in (
        "bold",
        "roboto",
        "symbol",
        "cjk",
        "emoji",
    ):

        font = font_pack.get(
            font_key
        )

        if font is None:
            continue

        if has_glyph(
            font,
            char
        ):
            return font

    # Không tìm được thì vẫn dùng main
    return main_font


# ============================================================
# FONT PACK
# ============================================================

def build_font_pack(size: int):

    regular = get_font(
        size,
        bold=False
    )

    bold = get_font(
        size,
        bold=True
    )

    roboto = load_font(
        FONT_ROBOTO_BOLD,
        size
    )

    # Hiện tại dùng cùng font làm fallback.
    # Nếu sau này thêm Noto CJK/Emoji vào fonts/
    # có thể mở rộng ở đây.
    return {
        "main": regular,
        "bold": bold,
        "roboto": roboto or bold,
        "symbol": bold,
        "cjk": regular,
        "emoji": regular,
    }


# ============================================================
# VẼ TEXT UNICODE
# ============================================================

def draw_text_clean(
    draw,
    xy,
    text,
    font_pack,
    fill="#FFFFFF",
    anchor="lm",
    max_width=None
):

    if text is None:
        return

    text = sanitize_text(
        text
    )

    if not text:
        return

    char_items = []

    total_w = 0

    # ========================================================
    # Tính chiều rộng từng ký tự
    # ========================================================

    for char in text:

        font = pick_font_for_char(
            char,
            font_pack
        )

        try:

            width = font.getlength(
                char
            )

        except Exception:

            width = 0

        char_items.append(
            (
                char,
                font,
                width
            )
        )

        total_w += width

    # ========================================================
    # Cắt text nếu quá rộng
    # ========================================================

    if (
        max_width
        and total_w > max_width
    ):

        # Cắt từ cuối.
        # Không cắt byte/Unicode sai.
        while (
            len(char_items) > 1
            and total_w > max_width
        ):

            total_w -= (
                char_items[-1][2]
            )

            char_items.pop()

    x, y = xy

    # ========================================================
    # Tính vị trí anchor
    # ========================================================

    if anchor == "mm":

        curr_x = (
            x - total_w / 2
        )

    elif anchor == "rm":

        curr_x = (
            x - total_w
        )

    else:

        curr_x = x

    # ========================================================
    # Vẽ từng ký tự
    # ========================================================

    for char, font, width in char_items:

        try:

            draw.text(
                (curr_x, y),
                char,
                font=font,
                fill=fill,
                anchor="lm"
            )

        except Exception as e:

            print(
                f"⚠️ Không vẽ được ký tự "
                f"{repr(char)}: {e}"
            )

        curr_x += width


# ============================================================
# TẠO FONT CHO TỪNG KHU VỰC
# ============================================================

def create_fonts():

    # Banner thời gian
    fonts_banner = build_font_pack(
        42
    )

    # Top 1
    fonts_top1_name = build_font_pack(
        42
    )

    fonts_top1_stats = build_font_pack(
        48
    )

    # Tên đội trong bảng
    fonts_team_name = build_font_pack(
        34
    )

    # Kill / Booyah / điểm
    fonts_table_num = build_font_pack(
        36
    )

    # Tên đội thắng từng map
    fonts_map_winner = build_font_pack(
        28
    )

    return (
        fonts_banner,
        fonts_top1_name,
        fonts_top1_stats,
        fonts_team_name,
        fonts_table_num,
        fonts_map_winner,
    )


# ============================================================
# DRAW LEADERBOARD
# ============================================================

def draw_leaderboard(
    results: list,
    time_str: str = "",
    match_booyahs: list = None
) -> io.BytesIO:

    # ========================================================
    # TEMPLATE
    # ========================================================

    if not TEMPLATE_PATH.exists():

        raise FileNotFoundError(
            f"❌ Không tìm thấy template:\n"
            f"{TEMPLATE_PATH}"
        )

    base_img = Image.open(
        TEMPLATE_PATH
    ).convert("RGBA")

    TARGET_WIDTH = 1600
    TARGET_HEIGHT = 2000

    img = base_img.resize(
        (
            TARGET_WIDTH,
            TARGET_HEIGHT
        ),
        Image.Resampling.LANCZOS
    )

    draw = ImageDraw.Draw(
        img
    )

    W, H = img.size

    # ========================================================
    # FONT
    # ========================================================

    (
        fonts_banner,
        fonts_top1_name,
        fonts_top1_stats,
        fonts_team_name,
        fonts_table_num,
        fonts_map_winner,
    ) = create_fonts()

    # ========================================================
    # 1. BANNER THỜI GIAN
    # ========================================================

    banner_text = format_banner_time(
        time_str
    )

    if banner_text:

        draw_text_clean(
            draw,
            (
                int(W * 0.435),
                int(H * 0.158)
            ),
            banner_text,
            fonts_banner,
            fill="#FFFFFF",
            anchor="mm",
            max_width=int(W * 0.40)
        )

    # ========================================================
    # 2. TOP 1
    # ========================================================

    if results:

        top1 = results[0]

        top1_name = sanitize_text(
            top1.get(
                "team_name",
                ""
            ),
            1
        )

        top1_y = int(
            H * 0.407
        )

        draw_text_clean(
            draw,
            (
                int(W * 0.130),
                top1_y
            ),
            top1_name,
            fonts_top1_name,
            fill="#FFFFFF",
            anchor="lm",
            max_width=int(
                W * 0.170
            )
        )

        draw_text_clean(
            draw,
            (
                int(W * 0.328),
                top1_y
            ),
            str(
                top1.get(
                    "kills",
                    0
                )
            ),
            fonts_top1_stats,
            fill="#FFFFFF",
            anchor="mm"
        )

        draw_text_clean(
            draw,
            (
                int(W * 0.395),
                top1_y
            ),
            f"{top1.get('booyah', 0):02d}",
            fonts_top1_stats,
            fill="#FFFFFF",
            anchor="mm"
        )

        draw_text_clean(
            draw,
            (
                int(W * 0.455),
                top1_y
            ),
            str(
                top1.get(
                    "total_pts",
                    0
                )
            ),
            fonts_top1_stats,
            fill="#FFFF00",
            anchor="mm"
        )

    # ========================================================
    # 3. BẢNG TRÁI - TOP 2 -> TOP 6
    # ========================================================

    left_y_start = int(
        H * 0.478
    )

    left_row_gap = int(
        H * 0.0400
    )

    for i in range(
        1,
        min(
            6,
            len(results)
        )
    ):

        team = results[i]

        curr_y = int(
            left_y_start
            + (i - 1)
            * left_row_gap
        )

        t_name = sanitize_text(
            team.get(
                "team_name",
                ""
            ),
            i + 1
        )

        draw_text_clean(
            draw,
            (
                int(W * 0.142),
                curr_y
            ),
            t_name,
            fonts_team_name,
            fill="#FFFFFF",
            anchor="lm",
            max_width=int(
                W * 0.165
            )
        )

        draw_text_clean(
            draw,
            (
                int(W * 0.328),
                curr_y
            ),
            str(
                team.get(
                    "kills",
                    0
                )
            ),
            fonts_table_num,
            fill="#FFFFFF",
            anchor="mm"
        )

        draw_text_clean(
            draw,
            (
                int(W * 0.395),
                curr_y
            ),
            f"{team.get('booyah', 0):02d}",
            fonts_table_num,
            fill="#FFFFFF",
            anchor="mm"
        )

        draw_text_clean(
            draw,
            (
                int(W * 0.455),
                curr_y
            ),
            str(
                team.get(
                    "total_pts",
                    0
                )
            ),
            fonts_table_num,
            fill="#FFEA00",
            anchor="mm"
        )

    # ========================================================
    # 4. BẢNG PHẢI - TOP 7 -> TOP 12
    # ========================================================

    right_y_start = int(
        H * 0.442
    )

    right_row_gap = int(
        H * 0.0390
    )

    for i in range(
        6,
        min(
            12,
            len(results)
        )
    ):

        team = results[i]

        curr_y = int(
            right_y_start
            + (i - 6)
            * right_row_gap
        )

        t_name = sanitize_text(
            team.get(
                "team_name",
                ""
            ),
            i + 1
        )

        draw_text_clean(
            draw,
            (
                int(W * 0.618),
                curr_y
            ),
            t_name,
            fonts_team_name,
            fill="#FFFFFF",
            anchor="lm",
            max_width=int(
                W * 0.155
            )
        )

        draw_text_clean(
            draw,
            (
                int(W * 0.795),
                curr_y
            ),
            str(
                team.get(
                    "kills",
                    0
                )
            ),
            fonts_table_num,
            fill="#FFFFFF",
            anchor="mm"
        )

        draw_text_clean(
            draw,
            (
                int(W * 0.860),
                curr_y
            ),
            f"{team.get('booyah', 0):02d}",
            fonts_table_num,
            fill="#FFFFFF",
            anchor="mm"
        )

        draw_text_clean(
            draw,
            (
                int(W * 0.930),
                curr_y
            ),
            str(
                team.get(
                    "total_pts",
                    0
                )
            ),
            fonts_table_num,
            fill="#FFEA00",
            anchor="mm"
        )

    # ========================================================
    # 5. TÊN ĐỘI BOOYAH TỪNG MAP
    # ========================================================

    map_x_centers = [
        int(W * 0.165),
        int(W * 0.340),
        int(W * 0.512),
        int(W * 0.685),
        int(W * 0.860),
    ]

    map_y = int(
        H * 0.830
    )

    # ========================================================
    # NỀN TÊN BOOYAH
    # ========================================================

    badge_overlay = Image.new(
        "RGBA",
        img.size,
        (255, 255, 255, 0)
    )

    overlay_draw = ImageDraw.Draw(
        badge_overlay
    )

    if match_booyahs:

        for idx, winner_name in enumerate(
            match_booyahs[:5]
        ):

            if (
                idx < len(map_x_centers)
                and winner_name
            ):

                cx = map_x_centers[idx]

                box_w = int(
                    W * 0.075
                )

                box_h = int(
                    H * 0.013
                )

                overlay_draw.rounded_rectangle(
                    [
                        cx - box_w,
                        map_y - box_h,
                        cx + box_w,
                        map_y + box_h,
                    ],
                    radius=int(
                        H * 0.005
                    ),
                    fill=(
                        0,
                        0,
                        0,
                        195
                    ),
                    outline=(
                        255,
                        255,
                        255,
                        60
                    ),
                    width=1
                )

        img = Image.alpha_composite(
            img,
            badge_overlay
        )

        draw = ImageDraw.Draw(
            img
        )

        # ====================================================
        # TÊN ĐỘI BOOYAH
        # ====================================================

        for idx, winner_name in enumerate(
            match_booyahs[:5]
        ):

            if (
                idx < len(map_x_centers)
                and winner_name
            ):

                c_name = sanitize_text(
                    winner_name,
                    idx + 1
                )

                draw_text_clean(
                    draw,
                    (
                        map_x_centers[idx],
                        map_y
                    ),
                    c_name,
                    fonts_map_winner,
                    fill="#FFFFFF",
                    anchor="mm",
                    max_width=int(
                        W * 0.140
                    )
                )

    # ========================================================
    # XUẤT PNG
    # ========================================================

    buf = io.BytesIO()

    img.save(
        buf,
        format="PNG",
        compress_level=1
    )

    buf.seek(0)

    return buf
