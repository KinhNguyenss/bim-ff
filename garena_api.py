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

def clean_team_display_name(raw_name: str, fallback_idx: int) -> str:
    if not raw_name:
        return f"Tuyển thủ {fallback_idx}"
    s = str(raw_name).strip()
    parts = re.split(r'\s*-\s*|\s*\|\s*', s)
    first_part = parts[0].strip() if parts else s
    first_part = re.sub(r'^(team|đội|doi)\s*[\-_:.]*\s*', '', first_part, flags=re.IGNORECASE).strip()
    return first_part if first_part else f"Tuyển thủ {fallback_idx}"

def extract_best_team_name(team_obj: dict, slot_idx: int) -> str:
    acc_names = team_obj.get("accountNames", []) or team_obj.get("playerNames", []) or []
    for p in acc_names:
        name = str(p).strip()
        name = re.sub(r'^(team|đội|doi)\s*[\-_:.]*\s*', '', name, flags=re.IGNORECASE).strip()
        if name and not re.match(r'^\d+$', name):
            return name

    raw_name = str(team_obj.get("teamName") or "").strip()
    raw_name = re.sub(r'^(team|đội|doi)\s*[\-_:.]*\s*', '', raw_name, flags=re.IGNORECASE).strip()
    if raw_name and not re.match(r'^\d+$', raw_name):
        return raw_name

    return f"Tuyển thủ {slot_idx}"

def is_team_booyah_winner(team_obj: dict) -> bool:
    """KIỂM TRA CỘT BOOYAH! = 1 CHÍNH XÁC (KHÔNG QUAN TÂM ĐIỂM SỐ HAY HẠ GỤC)"""
    for key in ["booyah", "isBooyah", "is_booyah", "booyahCount", "win"]:
        val = team_obj.get(key)
        if val is not None and str(val).strip() in ["1", "true", "True"]:
            return True

    # Nếu Garena trả về rank sinh tồn = 1 hoặc điểm hạng = 12
    if str(team_obj.get("deathRank", "")).strip() == "1" or str(team_obj.get("survivalRank", "")).strip() == "1":
        return True
    if str(team_obj.get("rankPts", "")).strip() == "12" or str(team_obj.get("rankPoint", "")).strip() == "12":
        return True

    return False

def extract_actual_placement_rank(team_obj: dict, fallback_idx: int) -> int:
    """Xác định hạng sinh tồn (1 -> 12) để cộng điểm hạng chuẩn (12, 9, 8, 7...)"""
    if is_team_booyah_winner(team_obj):
        return 1

    for key in ["deathRank", "survivalRank", "placement", "teamRank"]:
        v = team_obj.get(key)
        if v is not None and str(v).strip().isdigit():
            val = int(v)
            if 1 <= val <= 12:
                return val

    # Nếu Garena chỉ có rank điểm số, ta suy ngược điểm hạng nếu có
    total_pts = team_obj.get("score") or team_obj.get("points") or team_obj.get("total_pts")
    kills = team_obj.get("kill") or team_obj.get("kills") or 0
    if total_pts is not None and str(total_pts).isdigit() and str(kills).isdigit():
        calc_rank_pts = int(total_pts) - int(kills)
        pts_to_rank = {12: 1, 9: 2, 8: 3, 7: 4, 6: 5, 5: 6, 4: 7, 3: 8, 2: 9, 1: 10, 0: 11}
        if calc_rank_pts in pts_to_rank:
            return pts_to_rank[calc_rank_pts]

    for key in ["rank", "ranking"]:
        v = team_obj.get(key)
        if v is not None and str(v).strip().isdigit():
            val = int(v)
            if 1 <= val <= 12:
                return val

    return fallback_idx

def extract_actual_kills(team_obj: dict) -> int:
    for key in ["kill", "kills", "total_kills", "totalKills", "killCount"]:
        v = team_obj.get(key)
        if v is not None and str(v).strip().isdigit():
            return int(v)
    return 0

def extract_ranks_deep(m_data: dict) -> list:
    if not m_data or not isinstance(m_data, dict):
        return []
    candidates = [
        m_data.get("data", {}).get("match", {}).get("ranks") if isinstance(m_data.get("data"), dict) else None,
        m_data.get("data", {}).get("ranks") if isinstance(m_data.get("data"), dict) else None,
        m_data.get("data", {}).get("teams") if isinstance(m_data.get("data"), dict) else None,
        m_data.get("match", {}).get("ranks") if isinstance(m_data.get("match"), dict) else None,
        m_data.get("ranks"),
        m_data.get("teams"),
        m_data.get("data") if isinstance(m_data.get("data"), list) else None
    ]
    for c in candidates:
        if c and isinstance(c, list) and len(c) > 0:
            return c
    return []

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

    garena_start_str = start_dt.strftime("%d/%m/%Y %H:%M")
    garena_end_str = end_dt.strftime("%d/%m/%Y %H:%M")
    start_ts = int(start_dt.timestamp())
    end_ts = int(end_dt.timestamp())

    print(f"🔄 Đang tra cứu UID: {clean_uid} ({garena_start_str} ➔ {garena_end_str})...")

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=USER_DATA_DIR,
            headless=True,
            args=["--disable-blink-features=AutomationControlled"]
        )
        page = await context.new_page()

        match_ids = []
        try:
            await page.goto(PAGE_URL, timeout=35000, wait_until="domcontentloaded")
            await asyncio.sleep(1)

            scrape_ids_js = f"""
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
                const matches = findData.matches || (findData.id ? [findData] : []);
                return matches.map(m => m.id || m.matchId).filter(Boolean);
            }}
            """
            match_ids = await page.evaluate(scrape_ids_js)

        except Exception as e:
            print(f"⚠️ Lỗi tìm trận: {e}")
            match_ids = []

        unique_match_ids = []
        for mid in match_ids:
            s_mid = str(mid).strip()
            if s_mid and s_mid not in unique_match_ids:
                unique_match_ids.append(s_mid)

        total_match_count = len(unique_match_ids)
        print(f"📊 Tìm thấy {total_match_count} trận đấu hợp lệ.")

        if total_match_count == 0:
            await context.close()
            return {"total_matches": 0, "results": [], "match_booyahs": []}

        teams_db = []
        match_booyahs = []

        for game_idx, mid in enumerate(unique_match_ids, 1):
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
            ranks = extract_ranks_deep(m_data)

            if not ranks:
                continue

            # TÌM CHÍNH XÁC ĐỘI ĐẠT BOOYAH = 1 CỦA GAME ĐẤU
            game_winner_entry = next((r for r in ranks if is_team_booyah_winner(r)), None)
            game_booyah_team_name = ""

            for idx, r in enumerate(ranks, 1):
                actual_rank = extract_actual_placement_rank(r, idx)
                kills = extract_actual_kills(r)
                rank_pts = ESPORTS_RANK_POINTS.get(actual_rank, 0)

                acc_ids = set([str(x).strip() for x in (r.get("playerAccountIds", []) or []) if str(x).strip()])
                team_display_name = extract_best_team_name(r, idx)

                # Gom nhóm đội qua các trận
                matched = None
                for t in teams_db:
                    if acc_ids and t["uids"] and len(acc_ids.intersection(t["uids"])) >= 1:
                        matched = t
                        break
                    if team_display_name.lower() == t["team_name"].lower():
                        matched = t
                        break

                if not matched:
                    matched = {
                        "team_name": team_display_name,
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
                    if re.match(r'^tuyển thủ \d+$', matched["team_name"], flags=re.IGNORECASE) and not re.match(r'^tuyển thủ \d+$', team_display_name, flags=re.IGNORECASE):
                        matched["team_name"] = team_display_name

                matched["kills"] += kills
                matched["rank_pts"] += rank_pts
                matched["total_pts"] += (rank_pts + kills)

                # Nếu đội này chính là đội có BOOYAH = 1
                if game_winner_entry and (r is game_winner_entry) and not game_booyah_team_name:
                    game_booyah_team_name = matched["team_name"]

            # Lưu chính xác đội thắng vào danh sách Map
            if game_booyah_team_name:
                match_booyahs.append(game_booyah_team_name)
            elif game_winner_entry:
                match_booyahs.append(extract_best_team_name(game_winner_entry, 1))
            else:
                match_booyahs.append(extract_best_team_name(ranks[0], 1))

        await context.close()

        # 🌟 KHÓA CHẶT BOOYAH: Mỗi đội chỉ nhận Booyah đúng bằng số lần thắng trận thực tế
        for t in teams_db:
            t["booyah"] = sum(1 for w in match_booyahs if w.lower() == t["team_name"].lower())

        teams_db.sort(key=lambda x: (x["total_pts"], x["kills"], x["booyah"]), reverse=True)

        return {
            "total_matches": total_match_count,
            "results": teams_db,
            "match_booyahs": match_booyahs
        }