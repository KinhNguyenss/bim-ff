# Điểm hạng chuẩn giải đấu
RANK_POINTS = {1: 12, 2: 9, 3: 8, 4: 7, 5: 6, 6: 5, 7: 4, 8: 3, 9: 2, 10: 1, 11: 0, 12: 0}
KILL_POINT = 1

def calculate_scores(raw_data: list, penalties: dict = None) -> list:
    penalties = penalties or {}
    results = []

    for team in raw_data:
        name = team["team_name"]
        rank = team["rank"]
        kills = team["kills"]
        
        rank_pts = RANK_POINTS.get(rank, 0)
        kill_pts = kills * KILL_POINT
        pen = penalties.get(name, 0)
        total = max(0, rank_pts + kill_pts - pen)

        results.append({
            "team_name": name,
            "rank": rank,
            "kills": kills,
            "rank_pts": rank_pts,
            "kill_pts": kill_pts,
            "penalty": pen,
            "total_pts": total
        })

    # Sắp xếp theo: Tổng điểm giảm dần -> Điểm hạng -> Kills
    results.sort(key=lambda x: (x["total_pts"], x["rank_pts"], x["kills"]), reverse=True)
    return results