"""
UBL Schedule Generator
Creates a balanced 162-game schedule for 30 teams using MLB-style series.

MLB-style distribution (per team):
  - 13 games vs each of 4 division rivals = 52  (series: 3+3+3+2+2)
  - 7 games vs each of 10 same-league/other-division = 70  (series: 3+2+2)
  - Interleague: 40 games vs 15 opponents = 40  (mix of 3-game and 2-game series)
  Total = 162 per team, all organized into 2-game and 3-game series.
"""
import random
from collections import defaultdict
from datetime import date, timedelta
from models import get_db, get_current_season


def _build_series_list(teams, divisions, leagues, team_ids):
    """
    Build a list of all series: (home_team, away_team, num_games).
    Guarantees exactly 162 games per team.
    """
    series_list = []

    def add_series_pair(t1, t2, series_sizes):
        """Split games into series and assign home/away with balance."""
        random.shuffle(series_sizes)
        total = sum(series_sizes)
        target_home = total // 2
        home_so_far = 0
        for size in series_sizes:
            if home_so_far + size <= target_home + 1:
                series_list.append((t1, t2, size))
                home_so_far += size
            else:
                series_list.append((t2, t1, size))

    # --- DIVISION: 13 games per rival = 52 total ---
    # 13 = 3+3+3+2+2 (five series per rival)
    processed = set()
    for tid in team_ids:
        t = teams[tid]
        div_mates = [x for x in divisions[t['div_id']] if x != tid]
        for opp in div_mates:
            pair = (min(tid, opp), max(tid, opp))
            if pair not in processed:
                processed.add(pair)
                add_series_pair(tid, opp, [3, 3, 3, 2, 2])

    # --- SAME LEAGUE, OTHER DIVISION: 7 games per opponent = 70 total ---
    # 7 = 3+2+2 (three series per opponent)
    processed = set()
    for tid in team_ids:
        t = teams[tid]
        div_mates_set = set(divisions[t['div_id']])
        league_mates = [x for x in leagues[t['league_id']] if x != tid and x not in div_mates_set]
        for opp in league_mates:
            pair = (min(tid, opp), max(tid, opp))
            if pair not in processed:
                processed.add(pair)
                add_series_pair(tid, opp, [3, 2, 2])

    # --- INTERLEAGUE: 40 games per team ---
    # Each team plays all 15 opponents in other league.
    # 10 opponents x 3 games + 5 opponents x 2 games = 40
    # Build 15x15 matrix: each entry is 2 or 3, rows/cols sum to 40.
    league_ids = sorted(leagues.keys())
    lg1_teams = sorted(leagues[league_ids[0]])
    lg2_teams = sorted(leagues[league_ids[1]])

    # Start with all 3s (row sum=45). Use 5 non-overlapping cyclic
    # permutations to reduce exactly 5 entries per row/col to 2 (sum=40).
    il_matrix = [[3] * 15 for _ in range(15)]
    offsets = random.sample(range(15), 5)
    for k in offsets:
        for i in range(15):
            j = (i + k) % 15
            il_matrix[i][j] = 2

    for i, t1 in enumerate(lg1_teams):
        for j, t2 in enumerate(lg2_teams):
            num_games = il_matrix[i][j]
            if random.random() < 0.5:
                series_list.append((t1, t2, num_games))
            else:
                series_list.append((t2, t1, num_games))

    return series_list


def _schedule_series_into_days(series_list, team_ids):
    """
    Schedule series into game days:
    - Games within a series are on consecutive days
    - No team plays more than once per game day
    - Off days occur naturally between series
    Returns dict: game_day -> list of (home, away)
    """
    random.shuffle(series_list)

    # Build rounds of non-conflicting series
    rounds = []
    remaining = list(series_list)

    while remaining:
        round_series = []
        round_teams = set()
        leftover = []

        for series in remaining:
            home, away, num_games = series
            if home not in round_teams and away not in round_teams:
                round_series.append(series)
                round_teams.add(home)
                round_teams.add(away)
            else:
                leftover.append(series)

        rounds.append(round_series)
        remaining = leftover

    # Flatten rounds into game days
    game_days = defaultdict(list)
    current_day = 1

    for rnd in rounds:
        if not rnd:
            continue
        max_len = max(ng for _, _, ng in rnd)

        for game_num in range(max_len):
            for home, away, num_games in rnd:
                if game_num < num_games:
                    game_days[current_day + game_num].append((home, away))

        current_day += max_len

    return game_days


def generate_schedule(season_id, season_year=2025):
    """Generate a full 162-game schedule for all 30 teams."""
    conn = get_db()

    season = conn.execute('SELECT year FROM seasons WHERE id = ?', (season_id,)).fetchone()
    if season:
        season_year = season['year']

    existing = conn.execute('SELECT COUNT(*) FROM schedule WHERE season_id=?', (season_id,)).fetchone()[0]
    if existing > 0:
        print(f"Schedule already exists ({existing} games). Skipping.")
        conn.close()
        return existing

    teams_data = conn.execute('''
        SELECT t.id, t.name, d.id as div_id, d.name as div_name,
               l.id as league_id, l.abbreviation as league_abbr
        FROM teams t
        JOIN divisions d ON t.division_id = d.id
        JOIN leagues l ON d.league_id = l.id
        ORDER BY t.id
    ''').fetchall()

    teams = {t['id']: dict(t) for t in teams_data}
    team_ids = list(teams.keys())

    divisions = defaultdict(list)
    leagues = defaultdict(list)
    for tid, t in teams.items():
        divisions[t['div_id']].append(tid)
        leagues[t['league_id']].append(tid)

    # Build series (guaranteed 162 per team)
    series_list = _build_series_list(teams, divisions, leagues, team_ids)

    # Verify game counts before scheduling
    games_per_team = defaultdict(int)
    for home, away, ng in series_list:
        games_per_team[home] += ng
        games_per_team[away] += ng

    for tid in team_ids:
        count = games_per_team[tid]
        if count != 162:
            print(f"WARNING: Team {tid} has {count} games (expected 162)")

    # Schedule series into game days
    game_days = _schedule_series_into_days(series_list, team_ids)

    total_days = max(game_days.keys()) if game_days else 0
    total_games = sum(len(games) for games in game_days.values())

    # --- Map game days to calendar dates ---
    from datetime import datetime as dt
    GAME_DAYS_PER_REAL_DAY = 15

    now = dt.now()
    if now.hour >= 20:
        opening_day = date.today() + timedelta(days=1)
    else:
        opening_day = date.today()

    day_to_date = {}
    day_to_base_time = {}
    for gd in range(1, total_days + 1):
        real_day_offset = (gd - 1) // GAME_DAYS_PER_REAL_DAY
        slot_in_day = (gd - 1) % GAME_DAYS_PER_REAL_DAY

        real_date = opening_day + timedelta(days=real_day_offset)
        day_to_date[gd] = real_date.isoformat()

        base_minutes = 480 + int(slot_in_day * (720 / GAME_DAYS_PER_REAL_DAY))
        base_hour = base_minutes // 60
        base_min = base_minutes % 60
        day_to_base_time[gd] = f"{base_hour:02d}:{base_min:02d}"

    for game_day, games in sorted(game_days.items()):
        gd_date = day_to_date.get(game_day, '')
        base_time = day_to_base_time.get(game_day, '19:05')

        for i, (home, away) in enumerate(games):
            bh, bm = int(base_time.split(':')[0]), int(base_time.split(':')[1])
            stagger = (i * 2) % 10
            actual_min = bm + stagger
            actual_hour = bh + actual_min // 60
            actual_min = actual_min % 60
            game_time = f"{actual_hour:02d}:{actual_min:02d}"

            conn.execute('''
                INSERT INTO schedule (season_id, game_day, home_team_id, away_team_id, game_time, game_date)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (season_id, game_day, home, away, game_time, gd_date))

    conn.execute('UPDATE seasons SET total_days = ?, phase = ? WHERE id = ?',
                 (total_days, 'regular_season', season_id))

    conn.commit()

    # Verify final counts
    final_counts = defaultdict(int)
    for game_day, games in game_days.items():
        for h, a in games:
            final_counts[h] += 1
            final_counts[a] += 1

    print(f"\nSchedule generated:")
    print(f"  Total games: {total_games}")
    print(f"  Game days: {total_days}")
    print(f"  Games per team: min={min(final_counts.values())}, max={max(final_counts.values())}, avg={sum(final_counts.values())/len(final_counts):.0f}")

    conn.close()
    return total_games


def get_days_games(conn, season_id, game_day):
    """Get all games scheduled for a specific day."""
    return conn.execute('''
        SELECT s.*, 
               ht.name as home_name, ht.abbreviation as home_abbr, ht.primary_color as home_color,
               at.name as away_name, at.abbreviation as away_abbr, at.primary_color as away_color,
               g.home_score, g.away_score, g.is_complete as game_complete, g.headline
        FROM schedule s
        JOIN teams ht ON s.home_team_id = ht.id
        JOIN teams at ON s.away_team_id = at.id
        LEFT JOIN games g ON s.game_id = g.id
        WHERE s.season_id = ? AND s.game_day = ?
        ORDER BY s.id
    ''', (season_id, game_day)).fetchall()


def get_next_unplayed_game(conn, season_id, game_day=None):
    """Get the next unplayed game, optionally for a specific day."""
    q = '''SELECT s.*, 
               ht.name as home_name, ht.abbreviation as home_abbr,
               at.name as away_name, at.abbreviation as away_abbr
           FROM schedule s
           JOIN teams ht ON s.home_team_id = ht.id
           JOIN teams at ON s.away_team_id = at.id
           WHERE s.season_id = ? AND s.is_played = 0'''
    params = [season_id]
    if game_day:
        q += ' AND s.game_day = ?'
        params.append(game_day)
    q += ' ORDER BY s.game_day, s.id LIMIT 1'
    return conn.execute(q, params).fetchone()


if __name__ == '__main__':
    from models import init_db
    conn = get_db()
    season = get_current_season(conn)
    conn.close()
    if season:
        generate_schedule(season['id'], season['year'])
