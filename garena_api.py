import datetime
import json
import re
import asyncio
from playwright.async_api import async_playwright

PAGE_URL = "https://congdong.ff.garena.vn/tinh-diem"
USER_DATA_DIR = "./garena_browser_session"

# Bảng điểm chuẩn Free Fire Esports quốc tế
ESPORTS_RANK_POINTS = {
    1: 12, 2: 9, 3: 8, 4: 7, 5: 6,
    6: 5,  7: 4, 8: 3, 9: 2, 10: 1,
    11: 0, 12: 0
}

def parse_flexible_time(time_str: str) -> datetime.datetime:
    cleaned = str(time_str).strip()
    cleaned = re.sub(r'[\s\-_T]+(?=\d{1,2}:\d{2})', ' ', cleaned)
    cleaned = cleaned.replace('/', '-').replace('.', '-')

    now = datetime.datetime.now()
    current_year = now.year

    time_only = re.match(r'^(\d{1,2}):(\d{2})(?::(\d{2}))?$', cleaned)
    if time_only:
        h, m = int(time_only.group(1)), int(time_only.group(2))
        return datetime.datetime(now.year, now.month, now.day, h, m, 0)

    full_formats = [
        "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S",
        "%d-%m-%Y %H:%M", "%d-%m-%Y %H:%M:%S"
    ]
    for fmt in full_formats:
        try:
            return datetime.datetime.strptime(cleaned, fmt)
        except ValueError:
            pass

    short_formats = [
        "%d-%m %H:%M", "%d-%m %H:%M:%S",
        "%m-%d %H:%M", "%m-%d %H:%M:%S"
    ]
    for fmt in short_formats:
        try:
            parsed = datetime.datetime.strptime(cleaned, fmt)
            return parsed.replace(year=current_year)
        except ValueError:
            pass

    raise ValueError(f"Không nhận diện được thời gian: '{time_str}'")

def clean_team_display_name(raw_name: str, idx: int) -> str:
    if not raw_name:
        return f"Tuyển thủ {idx}"
    s = str(raw_name).strip()
    parts = re.split(r'\s*-\s*|\s*\|\s*', s)
    first_part = parts[0].strip() if parts else s
    first_part = re.sub(r'^(team|đội|doi)\s*[\-_:.]*\s*', '', first_part, flags=re.IGNORECASE).strip()
    return first_part if first_part else f"Tuyển thủ {idx}"

async def get_room_results_async(player_uid: str, start_time_str: str, end_time_str: str) -> dict:
    clean_uid = re.sub(r'\D', '', str(player_uid))
    if not clean_uid:
        return {"total_matches": 0, "results": [], "match_booyahs": []}

    try:
        start_dt = parse_flexible_time(start_time_str)
        end_dt = parse_flexible_time(end_time_str)
        if start_dt > end_dt:
            start_dt, end_dt = end_dt, start_dt
    except Exception as e:
        print(f"❌ [Lỗi Thời Gian]: {e}")
        return {"total_matches": 0, "results": [], "match_booyahs": []}

    start_ts = int(start_dt.timestamp())
    end_ts = int(end_dt.timestamp())
    str_start = start_dt.strftime("%Y-%m-%d %H:%M")
    str_end = end_dt.strftime("%Y-%m-%d %H:%M")

    print(f"🔄 Đang tra cứu UID {clean_uid} ({str_start} ➔ {str_end})...")

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            headless=True,
            args=["--disable-blink-features=AutomationControlled"]
        )
        page = await context.new_page()

        try:
            await page.goto(PAGE_URL, timeout=30000, wait_until="domcontentloaded")
            await asyncio.sleep(1)

            fetch_js = f"""
            async () => {{
                const token = localStorage.getItem('token') || localStorage.getItem('access_token') || sessionStorage.getItem('token') || '';
                const headers = {{
                    'Content-Type': 'application/json',
                    'Accept': 'application/json, text/plain, */*'
                }};
                if (token) headers['Authorization'] = 'Bearer ' + token.replace(/^["']|["']$/g, '');

                const findRes = await fetch('https://congdong.ff.garena.vn/league-score-api/player/find-match', {{
                    method: 'POST',
                    headers: headers,
                    body: JSON.stringify({{
                        accountId: '{clean_uid}',
                        startTime: {start_ts - 300},
                        endTime: {end_ts + 300}
                    }})
                }});
                const findData = await findRes.json();
                return findData.matches || (findData.id ? [findData] : []);
            }}
            """
            matches_raw = await page.evaluate(fetch_js)
        except Exception as e:
            print(f"⚠️ Lỗi kết nối Garena: {e}")
            matches_raw = []

        # Lọc trùng lặp trận đấu
        unique_matches = []
        seen_ids = set()
        for m in (matches_raw or []):
            mid = str(m.get("id") or m.get("matchId") or "").strip()
            if mid and mid not in seen_ids:
                seen_ids.add(mid)
                unique_matches.append(m)

        unique_matches.sort(key=lambda m: int(m.get("startTime", 0)))
        total_match_count = len(unique_matches)
        print(f"📊 Tìm thấy chính xác {total_match_count} trận đấu.")

        if total_match_count == 0:
            await context.close()
            return {"total_matches": 0, "results": [], "match_booyahs": []}

        teams_db = []
        match_booyahs = []

        for m in unique_matches:
            mid = m.get("id") or m.get("matchId")
            fetch_match_js = f"""
            async () => {{
                const token = localStorage.getItem('token') || localStorage.getItem('access_token') || '';
                const headers = {{ 'Content-Type': 'application/json' }};
                if (token) headers['Authorization'] = 'Bearer ' + token.replace(/^["']|["']$/g, '');

                const res = await fetch('https://congdong.ff.garena.vn/league-score-api/match', {{
                    method: 'POST',
                    headers: headers,
                    body: JSON.stringify({{ id: '{mid}', matchId: '{mid}' }})
                }});
                return await res.json();
            }}
            """
            m_data = await page.evaluate(fetch_match_js)
            if not m_data:
                continue

            ranks = (
                m_data.get("match", {}).get("ranks", [])
                or m_data.get("ranks", [])
                or m_data.get("teams", [])
                or []
            )
            ranks.sort(key=lambda x: int(x.get("rank", 99)))

            match_winner_name = ""

            for idx, r in enumerate(ranks, 1):
                rank_num = int(r.get("rank", idx))
                kills = int(r.get("kill", 0) or r.get("kills", 0) or r.get("total_kills", 0))
                rank_pts = ESPORTS_RANK_POINTS.get(rank_num, 0)

                acc_ids = set([str(x).strip() for x in (r.get("playerAccountIds", []) or []) if str(x).strip()])
                acc_names = [str(x).strip() for x in (r.get("accountNames", []) or r.get("playerNames", []) or []) if str(x).strip()]
                
                raw_name = str(r.get("teamName") or "").strip()
                if not raw_name or re.match(r'^\d+$', raw_name):
                    raw_name = acc_names[0] if acc_names else f"Tuyển thủ {idx}"
                clean_name_str = clean_team_display_name(raw_name, idx)

                # So khớp đội chính xác
                matched = None
                for t in teams_db:
                    if acc_ids and t["uids"] and len(acc_ids.intersection(t["uids"])) >= 2:
                        matched = t
                        break
                    if clean_name_str.lower() == t["team_name"].lower() and not re.match(r'^tuyển thủ \d+$', clean_name_str, flags=re.IGNORECASE):
                        matched = t
                        break

                if not matched:
                    matched = {
                        "team_name": clean_name_str,
                        "uids": acc_ids,
                        "kills": 0,
                        "rank_pts": 0,
                        "total_pts": 0,
                        "booyah": 0
                    }
                    teams_db.append(matched)
                else:
                    if acc_ids:
                        matched["uids"].update(acc_ids)

                matched["kills"] += kills
                matched["rank_pts"] += rank_pts
                matched["total_pts"] += (rank_pts + kills)

                # Ghi nhận đội Top 1 của Game này
                if rank_num == 1 and not match_winner_name:
                    match_winner_name = matched["team_name"]

            if match_winner_name:
                match_booyahs.append(match_winner_name)

        await context.close()

        # 🌟 KHÓA CHẶT BOOYAH BẤT BIẾN: Chỉ cộng Booyah theo danh sách thắng thực tế của từng Map
        for t in teams_db:
            t["booyah"] = sum(1 for w in match_booyahs if w.lower() == t["team_name"].lower())

        teams_db.sort(key=lambda x: (x["total_pts"], x["kills"], x["booyah"]), reverse=True)

        return {
            "total_matches": total_match_count,
            "results": teams_db,
            "match_booyahs": match_booyahs
        }