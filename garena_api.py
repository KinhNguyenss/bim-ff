import asyncio
import datetime
import json
import re
from zoneinfo import ZoneInfo

from playwright.async_api import (
    async_playwright,
    TimeoutError as PlaywrightTimeoutError
)


PAGE_URL = "https://congdong.ff.garena.vn/tinh-diem"
USER_DATA_DIR = "./garena_browser_session"

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


# ============================================================
# ĐIỂM FREE FIRE ESPORTS
# ============================================================

ESPORTS_RANK_POINTS = {
    1: 12,
    2: 9,
    3: 8,
    4: 7,
    5: 6,
    6: 5,
    7: 4,
    8: 3,
    9: 2,
    10: 1,
    11: 0,
    12: 0,
}


# ============================================================
# KẾT QUẢ RỖNG
# ============================================================

def empty_result():
    return {
        "total_matches": 0,
        "results": [],
        "match_booyahs": [],
    }


# ============================================================
# PARSE THỜI GIAN
# ============================================================

def parse_flexible_time(time_str: str) -> datetime.datetime:

    cleaned = str(time_str).strip()

    if not cleaned:
        raise ValueError(
            "Thời gian không được để trống"
        )

    cleaned = cleaned.replace("T", " ")

    cleaned = re.sub(
        r"\s+",
        " ",
        cleaned
    )

    cleaned = cleaned.replace("-", "/")
    cleaned = cleaned.replace(".", "/")

    now = datetime.datetime.now(VN_TZ)

    # --------------------------------------------------------
    # HH:MM
    # --------------------------------------------------------

    m = re.fullmatch(
        r"(\d{1,2}):(\d{2})(?::(\d{2}))?",
        cleaned
    )

    if m:

        hour = int(m.group(1))
        minute = int(m.group(2))
        second = int(m.group(3) or 0)

        if not (0 <= hour <= 23):
            raise ValueError("Giờ phải từ 0 đến 23")

        if not (0 <= minute <= 59):
            raise ValueError("Phút phải từ 0 đến 59")

        return datetime.datetime(
            now.year,
            now.month,
            now.day,
            hour,
            minute,
            second,
            tzinfo=VN_TZ
        )

    # --------------------------------------------------------
    # FORMAT ĐẦY ĐỦ
    # --------------------------------------------------------

    formats = [

        "%Y/%m/%d %H:%M",
        "%Y/%m/%d %H:%M:%S",

        "%d/%m/%Y %H:%M",
        "%d/%m/%Y %H:%M:%S",

        "%m/%d/%Y %H:%M",
        "%m/%d/%Y %H:%M:%S",

        "%d/%m %H:%M",
        "%d/%m %H:%M:%S",

        "%m/%d %H:%M",
        "%m/%d %H:%M:%S",
    ]

    for fmt in formats:

        try:

            parsed = datetime.datetime.strptime(
                cleaned,
                fmt
            )

            if "%Y" not in fmt:

                parsed = parsed.replace(
                    year=now.year
                )

            return parsed.replace(
                tzinfo=VN_TZ
            )

        except ValueError:
            continue

    raise ValueError(
        f"Không nhận diện được thời gian: '{time_str}'"
    )


# ============================================================
# TÊN TEAM
# ============================================================

def clean_team_display_name(
    raw_name: str,
    fallback_idx: int
) -> str:

    if not raw_name:
        return f"Tuyển thủ {fallback_idx}"

    s = str(raw_name).strip()

    parts = re.split(
        r"\s*-\s*|\s*\|\s*",
        s
    )

    first_part = (
        parts[0].strip()
        if parts
        else s
    )

    first_part = re.sub(
        r"^(team|đội|doi)\s*[\-_:.]*\s*",
        "",
        first_part,
        flags=re.IGNORECASE
    ).strip()

    if not first_part:
        return f"Tuyển thủ {fallback_idx}"

    return first_part


def extract_best_team_name(
    team_obj: dict,
    slot_idx: int
) -> str:

    acc_names = (
        team_obj.get("accountNames")
        or team_obj.get("playerNames")
        or []
    )

    if isinstance(acc_names, list):

        for player_name in acc_names:

            name = str(player_name).strip()

            name = re.sub(
                r"^(team|đội|doi)\s*[\-_:.]*\s*",
                "",
                name,
                flags=re.IGNORECASE
            ).strip()

            if name and not re.fullmatch(
                r"\d+",
                name
            ):
                return name

    raw_name = str(
        team_obj.get("teamName") or ""
    ).strip()

    raw_name = re.sub(
        r"^(team|đội|doi)\s*[\-_:.]*\s*",
        "",
        raw_name,
        flags=re.IGNORECASE
    ).strip()

    if raw_name and not re.fullmatch(
        r"\d+",
        raw_name
    ):
        return raw_name

    return f"Tuyển thủ {slot_idx}"


# ============================================================
# CHUYỂN SANG INT
# ============================================================

def _as_int(value):

    if value is None:
        return None

    if isinstance(value, bool):
        return None

    if isinstance(value, int):
        return value

    if isinstance(value, float):
        return int(value)

    text = str(value).strip()

    text = text.replace(",", "")

    if re.fullmatch(
        r"-?\d+",
        text
    ):
        return int(text)

    return None


# ============================================================
# BOOYAH
# ============================================================

def is_team_booyah_winner(
    team_obj: dict
) -> bool:

    for key in (

        "booyah",
        "isBooyah",
        "is_booyah",
        "booyahCount",
        "win",
        "winner",
        "isWinner",

    ):

        value = team_obj.get(key)

        if isinstance(value, bool):

            if value:
                return True

        if _as_int(value) == 1:
            return True

        if str(value).strip().lower() in {

            "true",
            "yes",
            "winner",

        }:
            return True

    # Một số response dùng rank sinh tồn
    for key in (

        "deathRank",
        "survivalRank",

    ):

        if _as_int(
            team_obj.get(key)
        ) == 1:

            return True

    # Một số response dùng rank point
    if _as_int(
        team_obj.get("rankPts")
    ) == 12:

        return True

    if _as_int(
        team_obj.get("rankPoint")
    ) == 12:

        return True

    return False


# ============================================================
# HẠNG SINH TỒN
# ============================================================

def extract_actual_placement_rank(
    team_obj: dict,
    fallback_idx: int
) -> int:

    for key in (

        "deathRank",
        "survivalRank",
        "placement",
        "teamRank",
        "rank",
        "ranking",

    ):

        value = _as_int(
            team_obj.get(key)
        )

        if value is not None:

            if 1 <= value <= 12:
                return value

    # --------------------------------------------------------
    # Suy ngược từ tổng điểm
    # --------------------------------------------------------

    total_pts = None

    for key in (

        "score",
        "points",
        "total_pts",
        "totalPoints",
        "totalScore",

    ):

        total_pts = _as_int(
            team_obj.get(key)
        )

        if total_pts is not None:
            break

    kills = extract_actual_kills(
        team_obj
    )

    if total_pts is not None:

        rank_pts = total_pts - kills

        pts_to_rank = {

            12: 1,
            9: 2,
            8: 3,
            7: 4,
            6: 5,
            5: 6,
            4: 7,
            3: 8,
            2: 9,
            1: 10,
            0: 11,

        }

        if rank_pts in pts_to_rank:
            return pts_to_rank[rank_pts]

    if 1 <= fallback_idx <= 12:
        return fallback_idx

    return 12


# ============================================================
# KILL
# ============================================================

def extract_actual_kills(
    team_obj: dict
) -> int:

    for key in (

        "kill",
        "kills",
        "total_kills",
        "totalKills",
        "killCount",

    ):

        value = _as_int(
            team_obj.get(key)
        )

        if value is not None:

            if value >= 0:
                return value

    return 0


# ============================================================
# TÌM RANK / TEAM TRONG RESPONSE
# ============================================================

def extract_ranks_deep(
    m_data
) -> list:

    if not m_data:
        return []

    if isinstance(m_data, list):

        return [
            x
            for x in m_data
            if isinstance(x, dict)
        ]

    if not isinstance(
        m_data,
        dict
    ):
        return []

    candidates = [

        m_data.get("ranks"),
        m_data.get("teams"),
        m_data.get("ranking"),
        m_data.get("rankings"),

    ]

    data = m_data.get("data")

    if isinstance(
        data,
        list
    ):

        candidates.append(data)

    if isinstance(
        data,
        dict
    ):

        candidates.extend([

            data.get("ranks"),
            data.get("teams"),
            data.get("ranking"),
            data.get("rankings"),

        ])

        match = data.get("match")

        if isinstance(
            match,
            dict
        ):

            candidates.extend([

                match.get("ranks"),
                match.get("teams"),
                match.get("ranking"),
                match.get("rankings"),

            ])

    match = m_data.get("match")

    if isinstance(
        match,
        dict
    ):

        candidates.extend([

            match.get("ranks"),
            match.get("teams"),
            match.get("ranking"),
            match.get("rankings"),

        ])

    for candidate in candidates:

        if isinstance(
            candidate,
            list
        ):

            if candidate:

                valid = [
                    x
                    for x in candidate
                    if isinstance(x, dict)
                ]

                if valid:
                    return valid

    return []


# ============================================================
# LẤY MATCH ID
# ============================================================

def _extract_match_ids(
    value
):

    found = []

    def add_id(value):

        if value is None:
            return

        if isinstance(
            value,
            (str, int)
        ):

            text = str(value).strip()

            if text and text not in found:
                found.append(text)

    def walk(
        obj,
        depth=0
    ):

        if depth > 8:
            return

        if isinstance(
            obj,
            list
        ):

            for item in obj:
                walk(
                    item,
                    depth + 1
                )

            return

        if not isinstance(
            obj,
            dict
        ):
            return

        # Match ID
        for key in (

            "matchId",
            "match_id",
            "id",

        ):

            if key in obj:

                value = obj[key]

                if isinstance(
                    value,
                    (str, int)
                ):

                    add_id(value)

        # Đệ quy
        for key in (

            "matches",
            "matchList",
            "matchIds",
            "match_ids",
            "data",
            "result",
            "results",

        ):

            if key in obj:

                walk(
                    obj[key],
                    depth + 1
                )

    walk(value)

    return found


# ============================================================
# FIND MATCH
# ============================================================

async def _find_match_ids(
    page,
    uid,
    start_ts,
    end_ts
):

    payload = {

        "accountId": uid,

        # Quan trọng:
        # -5 phút
        "startTime": start_ts - 300,

        # +5 phút
        "endTime": end_ts + 300,

    }

    result = await page.evaluate(

        """
        async ({ payload }) => {

            const token =
                localStorage.getItem('token') ||
                localStorage.getItem('access_token') ||
                sessionStorage.getItem('token') ||
                '';

            const headers = {

                'Content-Type':
                    'application/json',

                'Accept':
                    'application/json, text/plain, */*'

            };

            if (token) {

                headers['Authorization'] =
                    'Bearer ' +
                    token.replace(
                        /^["']|["']$/g,
                        ''
                    );

            }

            const response = await fetch(

                'https://congdong.ff.garena.vn/league-score-api/player/find-match',

                {

                    method: 'POST',

                    headers: headers,

                    credentials: 'include',

                    body: JSON.stringify(payload)

                }

            );

            return {

                ok: response.ok,

                status: response.status,

                contentType:
                    response.headers.get(
                        'content-type'
                    ) || '',

                text:
                    await response.text()

            };

        }
        """,

        {
            "payload": payload
        }

    )

    print(
        f"🔎 find-match HTTP "
        f"{result['status']}"
    )

    print(
        f"📦 Content-Type: "
        f"{result['contentType']}"
    )

    text = result.get(
        "text",
        ""
    )

    if result["status"] != 200:

        print(
            "❌ Garena find-match trả lỗi:"
        )

        print(
            text[:3000]
        )

        return []

    try:

        data = json.loads(
            text
        )

    except json.JSONDecodeError:

        print(
            "❌ find-match không trả JSON:"
        )

        print(
            text[:3000]
        )

        return []

    ids = _extract_match_ids(
        data
    )

    if not ids:

        print(
            "⚠️ API trả JSON nhưng "
            "không tìm thấy Match ID."
        )

        print(
            "📦 Response Garena:"
        )

        print(
            json.dumps(
                data,
                ensure_ascii=False,
                indent=2
            )[:5000]
        )

    return ids


# ============================================================
# LẤY CHI TIẾT MATCH
# ============================================================

async def _fetch_match(
    page,
    match_id
):

    result = await page.evaluate(

        """
        async ({ matchId }) => {

            const token =
                localStorage.getItem('token') ||
                localStorage.getItem('access_token') ||
                sessionStorage.getItem('token') ||
                '';

            const headers = {

                'Content-Type':
                    'application/json',

                'Accept':
                    'application/json, text/plain, */*'

            };

            if (token) {

                headers['Authorization'] =
                    'Bearer ' +
                    token.replace(
                        /^["']|["']$/g,
                        ''
                    );

            }

            const response = await fetch(

                'https://congdong.ff.garena.vn/league-score-api/match',

                {

                    method: 'POST',

                    headers: headers,

                    credentials: 'include',

                    body: JSON.stringify({

                        id: String(matchId),

                        matchId: String(matchId)

                    })

                }

            );

            return {

                ok: response.ok,

                status: response.status,

                text:
                    await response.text()

            };

        }
        """,

        {
            "matchId": str(match_id)
        }

    )

    if not result["ok"]:

        print(
            f"⚠️ Match {match_id}: "
            f"HTTP {result['status']}"
        )

        print(
            result["text"][:1000]
        )

        return None

    try:

        return json.loads(
            result["text"]
        )

    except json.JSONDecodeError:

        print(
            f"⚠️ Match {match_id}: "
            f"response không phải JSON"
        )

        print(
            result["text"][:2000]
        )

        return None


# ============================================================
# HÀM CHÍNH
# ============================================================

async def get_room_results_async(
    player_uid: str,
    start_time_str: str,
    end_time_str: str
) -> dict:

    # --------------------------------------------------------
    # Làm sạch UID
    # --------------------------------------------------------

    clean_uid = re.sub(
        r"\D",
        "",
        str(player_uid)
    )

    if not clean_uid:

        print(
            "❌ UID không hợp lệ."
        )

        return empty_result()

    # --------------------------------------------------------
    # Parse thời gian
    # --------------------------------------------------------

    try:

        start_dt = parse_flexible_time(
            start_time_str
        )

        end_dt = parse_flexible_time(
            end_time_str
        )

        if start_dt > end_dt:

            start_dt, end_dt = (
                end_dt,
                start_dt
            )

    except Exception as e:

        print(
            f"❌ [Lỗi Thời Gian]: {e}"
        )

        return empty_result()

    # --------------------------------------------------------
    # Unix timestamp
    # --------------------------------------------------------

    start_ts = int(
        start_dt.timestamp()
    )

    end_ts = int(
        end_dt.timestamp()
    )

    print()
    print(
        "=========================================="
    )

    print(
        f"🔍 UID: {clean_uid}"
    )

    print(
        f"🇻🇳 Bắt đầu: "
        f"{start_dt.strftime('%d/%m/%Y %H:%M:%S')}"
    )

    print(
        f"🇻🇳 Kết thúc: "
        f"{end_dt.strftime('%d/%m/%Y %H:%M:%S')}"
    )

    print(
        f"🕐 Timestamp: "
        f"{start_ts} -> {end_ts}"
    )

    print(
        "🔎 Quét thêm: -5 phút / +5 phút"
    )

    print(
        "=========================================="
    )

    # --------------------------------------------------------
    # Playwright
    # --------------------------------------------------------

    async with async_playwright() as p:

        context = None

        try:

            print(
                "🚀 Khởi động Chromium..."
            )

            context = await p.chromium.launch_persistent_context(
                user_data_dir=USER_DATA_DIR,
                headless=False,
                args=[
                    "--disable-blink-features=AutomationControlled"
                ]
            )

            # ------------------------------------------------
            # Lấy page
            # ------------------------------------------------

            if context.pages:

                page = context.pages[0]

            else:

                page = await context.new_page()

            # ------------------------------------------------
            # Mở trang Garena
            # ------------------------------------------------

            print(
                "🌐 Mở trang Garena..."
            )

            await page.goto(
                PAGE_URL,
                timeout=90000,
                wait_until="domcontentloaded"
            )

            await page.wait_for_timeout(2000)

            # ------------------------------------------------
            # Cho người dùng đăng nhập
            # ------------------------------------------------

            print()
            print(
                "=========================================="
            )

            print(
                "🔐 KIỂM TRA ĐĂNG NHẬP GARENA"
            )

            print(
                "=========================================="
            )

            print(
                "👉 Chromium đang được giữ mở."
            )

            print(
                "👉 Nếu Garena yêu cầu đăng nhập,"
            )

            print(
                "   hãy đăng nhập trên cửa sổ Chromium."
            )

            print(
                "👉 Đăng nhập xong thì quay lại Terminal."
            )

            print(
                "👉 Nhấn ENTER để tiếp tục."
            )

            print(
                "=========================================="
            )

            await asyncio.to_thread(
                input
            )

            # ------------------------------------------------
            # Kiểm tra cookie
            # ------------------------------------------------

            cookies = await context.cookies()

            print(
                f"🍪 Cookies hiện tại: "
                f"{len(cookies)}"
            )

            # ------------------------------------------------
            # Kiểm tra token
            # ------------------------------------------------

            token_info = await page.evaluate(
                """
                () => {

                    const local = {};

                    for (
                        let i = 0;
                        i < localStorage.length;
                        i++
                    ) {

                        const key =
                            localStorage.key(i);

                        local[key] =
                            localStorage.getItem(key);
                    }

                    const session = {};

                    for (
                        let i = 0;
                        i < sessionStorage.length;
                        i++
                    ) {

                        const key =
                            sessionStorage.key(i);

                        session[key] =
                            sessionStorage.getItem(key);
                    }

                    return {
                        local,
                        session
                    };
                }
                """
            )

            possible_tokens = []

            for storage_name in (
                "local",
                "session"
            ):

                storage = token_info.get(
                    storage_name,
                    {}
                )

                for key, value in storage.items():

                    key_lower = str(
                        key
                    ).lower()

                    if any(
                        word in key_lower
                        for word in (
                            "token",
                            "auth",
                            "access",
                            "jwt"
                        )
                    ):

                        possible_tokens.append(
                            key
                        )

            if possible_tokens:

                print(
                    "🔐 Có dữ liệu xác thực:"
                )

                print(
                    possible_tokens
                )

            else:

                print(
                    "🔐 Không tìm thấy token "
                    "trong localStorage/sessionStorage."
                )

            # ------------------------------------------------
            # TÌM MATCH
            # ------------------------------------------------

            print()

            print(
                "🔎 Đang gọi find-match..."
            )

            match_ids = await _find_match_ids(
                page,
                clean_uid,
                start_ts,
                end_ts
            )

            # ------------------------------------------------
            # Loại ID trùng
            # ------------------------------------------------

            unique_match_ids = []

            for mid in match_ids:

                mid = str(
                    mid
                ).strip()

                if (
                    mid
                    and
                    mid not in unique_match_ids
                ):

                    unique_match_ids.append(
                        mid
                    )

            print()

            print(
                f"🎮 Tìm thấy "
                f"{len(unique_match_ids)} trận:"
            )

            print(
                unique_match_ids
            )

            # ------------------------------------------------
            # TÌM MATCH
            # ------------------------------------------------

            print(
                "🔎 Đang gọi find-match..."
            )

            match_ids = await _find_match_ids(

                page,

                clean_uid,

                start_ts,

                end_ts

            )

            # ------------------------------------------------
            # Loại ID trùng
            # ------------------------------------------------

            unique_match_ids = []

            for mid in match_ids:

                mid = str(
                    mid
                ).strip()

                if mid and mid not in unique_match_ids:

                    unique_match_ids.append(
                        mid
                    )

            print()

            print(
                f"🎮 Tìm thấy "
                f"{len(unique_match_ids)} trận:"
            )

            print(
                unique_match_ids
            )

            # ------------------------------------------------
            # Không có trận
            # ------------------------------------------------

            if not unique_match_ids:

                print()
                print(
                    "❌ KHÔNG TÌM THẤY MATCH."
                )

                print(
                    "Có thể do:"
                )

                print(
                    "1. UID không có trong trận."
                )

                print(
                    "2. Thời gian không đúng."
                )

                print(
                    "3. Garena không trả trận."
                )

                print(
                    "4. Token/cookie không hợp lệ."
                )

                print()

                return empty_result()

            # ------------------------------------------------
            # DATABASE TEAM
            # ------------------------------------------------

            teams_db = {}

            match_booyahs = []

            processed_matches = 0

            # ------------------------------------------------
            # XỬ LÝ TỪNG TRẬN
            # ------------------------------------------------

            for game_idx, match_id in enumerate(

                unique_match_ids,
                1

            ):

                print()
                print(
                    f"🎮 "
                    f"[{game_idx}/"
                    f"{len(unique_match_ids)}]"
                    f" Match {match_id}"
                )

                # --------------------------------------------
                # Lấy detail
                # --------------------------------------------

                m_data = await _fetch_match(

                    page,

                    match_id

                )

                if not m_data:

                    print(
                        "⚠️ Không lấy được "
                        "dữ liệu trận."
                    )

                    continue

                # --------------------------------------------
                # Lấy ranks
                # --------------------------------------------

                ranks = extract_ranks_deep(
                    m_data
                )

                if not ranks:

                    print(
                        "⚠️ Không tìm thấy "
                        "ranks/teams."
                    )

                    print(
                        "📦 Response:"
                    )

                    print(
                        json.dumps(
                            m_data,
                            ensure_ascii=False,
                            indent=2
                        )[:5000]
                    )

                    continue

                processed_matches += 1

                print(
                    f"✅ Có {len(ranks)} team"
                )

                # --------------------------------------------
                # Tìm Booyah
                # --------------------------------------------

                winner = next(

                    (
                        r
                        for r in ranks
                        if is_team_booyah_winner(r)
                    ),

                    None

                )

                winner_name = ""

                # --------------------------------------------
                # Xử lý team
                # --------------------------------------------

                for idx, rank_data in enumerate(

                    ranks,
                    1

                ):

                    if not isinstance(
                        rank_data,
                        dict
                    ):
                        continue

                    # ----------------------------------------
                    # Hạng
                    # ----------------------------------------

                    actual_rank = (
                        extract_actual_placement_rank(

                            rank_data,

                            idx

                        )
                    )

                    # ----------------------------------------
                    # Kill
                    # ----------------------------------------

                    kills = (
                        extract_actual_kills(
                            rank_data
                        )
                    )

                    # ----------------------------------------
                    # Điểm hạng
                    # ----------------------------------------

                    rank_pts = (
                        ESPORTS_RANK_POINTS.get(
                            actual_rank,
                            0
                        )
                    )

                    # ----------------------------------------
                    # UID thành viên
                    # ----------------------------------------

                    raw_ids = (

                        rank_data.get(
                            "playerAccountIds"
                        )

                        or rank_data.get(
                            "accountIds"
                        )

                        or rank_data.get(
                            "playerIds"
                        )

                        or []

                    )

                    if not isinstance(
                        raw_ids,
                        list
                    ):

                        raw_ids = [
                            raw_ids
                        ]

                    acc_ids = {

                        str(x).strip()

                        for x in raw_ids

                        if str(x).strip()

                    }

                    # ----------------------------------------
                    # Tên team
                    # ----------------------------------------

                    team_name = (
                        extract_best_team_name(

                            rank_data,

                            idx

                        )
                    )

                    # ----------------------------------------
                    # Tìm team đã tồn tại
                    # ----------------------------------------

                    team_key = None

                    for key, team in teams_db.items():

                        if acc_ids and team["uids"]:

                            if acc_ids.intersection(
                                team["uids"]
                            ):

                                team_key = key

                                break

                    # Nếu không theo UID
                    if team_key is None:

                        normalized_name = (
                            team_name.casefold()
                        )

                        for key, team in teams_db.items():

                            if (
                                normalized_name
                                ==
                                team[
                                    "team_name"
                                ].casefold()
                            ):

                                team_key = key

                                break

                    # ----------------------------------------
                    # Team mới
                    # ----------------------------------------

                    if team_key is None:

                        if acc_ids:

                            team_key = (
                                "uids:"
                                +
                                ",".join(
                                    sorted(
                                        acc_ids
                                    )
                                )
                            )

                        else:

                            team_key = (
                                "name:"
                                +
                                team_name.casefold()
                            )

                        teams_db[team_key] = {

                            "team_name":
                                team_name,

                            "uids":
                                set(
                                    acc_ids
                                ),

                            "kills":
                                0,

                            "rank_pts":
                                0,

                            "total_pts":
                                0,

                            "booyah":
                                0,

                        }

                    team = teams_db[
                        team_key
                    ]

                    # ----------------------------------------
                    # Cập nhật UID
                    # ----------------------------------------

                    if acc_ids:

                        team[
                            "uids"
                        ].update(
                            acc_ids
                        )

                    # ----------------------------------------
                    # Cập nhật tên
                    # ----------------------------------------

                    if (

                        team[
                            "team_name"
                        ].startswith(
                            "Tuyển thủ "
                        )

                        and

                        not team_name.startswith(
                            "Tuyển thủ "
                        )

                    ):

                        team[
                            "team_name"
                        ] = team_name

                    # ----------------------------------------
                    # Cộng điểm
                    # ----------------------------------------

                    team[
                        "kills"
                    ] += kills

                    team[
                        "rank_pts"
                    ] += rank_pts

                    team[
                        "total_pts"
                    ] += (
                        rank_pts
                        +
                        kills
                    )

                    # ----------------------------------------
                    # Xác định Booyah
                    # ----------------------------------------

                    if (
                        winner is rank_data
                    ):

                        winner_name = (
                            team[
                                "team_name"
                            ]
                        )

                # --------------------------------------------
                # Lưu Booyah
                # --------------------------------------------

                if winner_name:

                    match_booyahs.append(
                        winner_name
                    )

                    print(
                        f"🏆 BOOYAH: "
                        f"{winner_name}"
                    )

                elif winner:

                    fallback_winner = (
                        extract_best_team_name(
                            winner,
                            1
                        )
                    )

                    match_booyahs.append(
                        fallback_winner
                    )

                    print(
                        f"🏆 BOOYAH: "
                        f"{fallback_winner}"
                    )

                else:

                    print(
                        "⚠️ Không xác định "
                        "được Booyah."
                    )

            # ------------------------------------------------
            # Tính Booyah tổng
            # ------------------------------------------------

            teams = list(
                teams_db.values()
            )

            for team in teams:

                team["booyah"] = sum(

                    1

                    for winner_name
                    in match_booyahs

                    if (
                        winner_name.casefold()
                        ==
                        team[
                            "team_name"
                        ].casefold()
                    )

                )

                # Set không gửi được qua JSON
                team["uids"] = list(
                    sorted(
                        team["uids"]
                    )
                )

            # ------------------------------------------------
            # Sắp xếp BXH
            # ------------------------------------------------

            teams.sort(

                key=lambda x: (

                    x["total_pts"],

                    x["kills"],

                    x["booyah"],

                ),

                reverse=True

            )

            # ------------------------------------------------
            # Log cuối
            # ------------------------------------------------

            print()
            print(
                "=========================================="
            )

            print(
                f"✅ Hoàn tất!"
            )

            print(
                f"🎮 Trận tìm thấy: "
                f"{len(unique_match_ids)}"
            )

            print(
                f"🎮 Trận có dữ liệu: "
                f"{processed_matches}"
            )

            print(
                f"👥 Số team: "
                f"{len(teams)}"
            )

            print(
                f"🏆 Booyah: "
                f"{match_booyahs}"
            )

            print(
                "=========================================="
            )

            # ------------------------------------------------
            # Nếu có ID nhưng detail lỗi
            # ------------------------------------------------

            if (
                unique_match_ids
                and processed_matches == 0
            ):

                print(
                    "❌ Có Match ID nhưng "
                    "không lấy được detail."
                )

                return empty_result()

            return {

                "total_matches":
                    processed_matches,

                "results":
                    teams,

                "match_booyahs":
                    match_booyahs,

            }

        # ====================================================
        # LỖI PLAYWRIGHT
        # ====================================================

        except PlaywrightTimeoutError as e:

            print()
            print(
                "❌ PLAYWRIGHT TIMEOUT"
            )

            print(
                str(e)
            )

            return empty_result()

        # ====================================================
        # LỖI CHUNG
        # ====================================================

        except Exception as e:

            print()
            print(
                "❌ GARENA API ERROR"
            )

            print(
                f"Loại lỗi: "
                f"{type(e).__name__}"
            )

            print(
                f"Chi tiết: "
                f"{e}"
            )

            return empty_result()

        # ====================================================
        # ĐÓNG BROWSER
        # ====================================================

        finally:

            if context is not None:

                try:

                    await context.close()

                    print(
                        "🔒 Đã đóng Chromium."
                    )

                except Exception as e:

                    print(
                        f"⚠️ Không thể đóng "
                        f"Chromium: {e}"
                    )
