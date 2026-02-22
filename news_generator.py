"""
UBL News Generator — Headline Expansion Pack v2
Rich, varied headlines for every phase of the season:
- Game results (blowouts, shutouts, walk-offs, pitcher duels, comebacks)
- Individual performances (multi-HR, big RBI games, dominant pitching)
- Milestones (HR, hits, RBI, K, wins, saves, AVG thresholds)
- Team streaks (win/loss) and hot/cold individual streaks
- Power rankings, award races, pennant races
- Trade reactions and analysis
- Minor league / dev pool reports (stat-based)
- Contract extension negotiations (stat-influenced)
- Offseason headlines (retirements, promotions, cuts, free agency recaps)
- Surprise teams, slumps, rivalries
"""
import random
from finance import format_money


# =========================================================================
# DAILY NEWS (called after each sim day)
# =========================================================================

def generate_daily_news(conn, season_id, game_day):
    """Generate all news stories for the day."""
    stories = []

    # Track already-headlined milestones to avoid repeats
    existing = set()
    rows = conn.execute(
        'SELECT related_player_id FROM news WHERE season_id=? AND category="milestone" AND related_player_id IS NOT NULL',
        (season_id,)
    ).fetchall()
    for r in rows:
        existing.add(r['related_player_id'])

    # 1. Noteworthy game results
    stories.extend(_game_result_headlines(conn, season_id, game_day))

    # 2. Individual game performances (big nights)
    stories.extend(_individual_game_performances(conn, season_id, game_day))

    # 3. Season milestones
    for fn in [_check_hr_milestones, _check_batting_milestones,
               _check_pitching_milestones, _check_sb_milestones, _check_save_milestones]:
        for story in fn(conn, season_id, game_day):
            if story.get('player_id') not in existing:
                stories.append(story)
                existing.add(story.get('player_id'))

    # 4. Team streaks (every 3 days)
    if game_day % 3 == 0:
        stories.extend(_check_team_streaks(conn, season_id, game_day))

    # 5. Hot/cold individual players (every 7 days)
    if game_day % 7 == 0 and game_day > 7:
        stories.extend(_hot_cold_players(conn, season_id, game_day))

    # 6. Power rankings (every 15 days)
    if game_day % 15 == 0 and game_day > 0:
        stories.extend(_power_rankings(conn, season_id, game_day))

    # 7. Surprise/disappointing teams (every 25 days)
    if game_day % 25 == 0 and game_day >= 25:
        stories.extend(_surprise_teams(conn, season_id, game_day))

    # 8. Award race updates (every 20 days)
    if game_day % 20 == 0 and game_day > 20:
        stories.extend(_award_race(conn, season_id, game_day))

    # 9. Minor league reports (every 10 days)
    if game_day % 10 == 0 and game_day > 0:
        stories.extend(_minor_league_reports(conn, season_id, game_day))

    # 10. Mid-season extension buzz (days 60-120)
    if 60 <= game_day <= 120 and game_day % 12 == 0:
        stories.extend(_extension_buzz(conn, season_id, game_day))

    # 11. Pennant race (day 120+)
    if game_day >= 120 and game_day % 5 == 0:
        stories.extend(_pennant_race(conn, season_id, game_day))

    # 12. Weekly wrapup (every 7 days)
    if game_day % 7 == 0 and game_day > 0:
        stories.extend(_weekly_wrapup(conn, season_id, game_day))

    # 13. Personal life headlines (every 5 days — birthdays, marriages, charity, etc.)
    if game_day % 5 == 0:
        try:
            stories.extend(_personal_life_headlines(conn, season_id, game_day))
        except Exception:
            pass  # Don't let personal news crash the sim

    # 14. Clubhouse chemistry stories (every 14 days)
    if game_day % 14 == 0 and game_day > 14:
        try:
            stories.extend(_clubhouse_chemistry_headlines(conn, season_id, game_day))
        except Exception:
            pass

    # 15. Personality-driven drama (every 11 days)
    if game_day % 11 == 0 and game_day > 11:
        try:
            stories.extend(_personality_drama_headlines(conn, season_id, game_day))
        except Exception:
            pass

    # 16. Player milestones (career years played, games played)
    if game_day % 20 == 0 and game_day > 0:
        try:
            stories.extend(_career_longevity_headlines(conn, season_id, game_day))
        except Exception:
            pass

    # Insert all
    for story in stories:
        conn.execute('''
            INSERT INTO news (season_id, game_day, headline, body, category,
                             related_team_id, related_player_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (season_id, game_day, story['headline'], story.get('body'),
              story['category'], story.get('team_id'), story.get('player_id')))

    conn.commit()
    return stories


# =========================================================================
# GAME RESULT HEADLINES
# =========================================================================

def _game_result_headlines(conn, season_id, game_day):
    stories = []
    games = conn.execute('''
        SELECT g.*, ht.name as home_name, at.name as away_name,
               ht.abbreviation as home_abbr, at.abbreviation as away_abbr,
               ht.id as htid, at.id as atid
        FROM games g
        JOIN teams ht ON g.home_team_id = ht.id
        JOIN teams at ON g.away_team_id = at.id
        WHERE g.season_id = ? AND g.game_day = ? AND g.is_complete = 1
    ''', (season_id, game_day)).fetchall()

    for g in games:
        diff = abs(g['home_score'] - g['away_score'])
        hw = g['home_score'] > g['away_score']
        winner = g['home_name'] if hw else g['away_name']
        loser = g['home_name'] if not hw else g['away_name']
        ws = max(g['home_score'], g['away_score'])
        ls = min(g['home_score'], g['away_score'])
        wid = g['htid'] if hw else g['atid']

        # Shutout
        if ls == 0:
            t = random.choice([
                f"{winner} Blank {loser} {ws}-0 in Dominant Shutout",
                f"Pitching Masterclass: {winner} Shut Out {loser} {ws}-0",
                f"Goose Egg: {loser} Can't Score as {winner} Win {ws}-0",
                f"Complete Blanking: {winner} Roll Past {loser} {ws}-0",
            ])
            stories.append({'headline': t, 'category': 'game', 'team_id': wid})

        # Blowout (10+)
        elif diff >= 10:
            t = random.choice([
                f"{winner} Demolish {loser} {ws}-{ls} in Laugher",
                f"ROUT: {winner} Pound {loser} {ws}-{ls}",
                f"{loser} Embarrassed in {ws}-{ls} Blowout Loss to {winner}",
                f"Mercy Rule? {winner} Blast {loser} {ws}-{ls}",
                f"{diff}-Run Destruction: {winner} Obliterate {loser} {ws}-{ls}",
            ])
            stories.append({'headline': t, 'category': 'game', 'team_id': wid})

        # High-scoring (20+ combined)
        elif ws + ls >= 20:
            t = random.choice([
                f"Offensive Explosion: {winner} Edge {loser} {ws}-{ls}",
                f"Fireworks! {winner} Outlast {loser} {ws}-{ls} in Slugfest",
                f"{ws + ls} Runs Combined as {winner} Top {loser} {ws}-{ls}",
                f"Bullpen Blowup: {winner} Survive {ws}-{ls} Shootout Over {loser}",
                f"Pitchers Beware: {winner} Win Wild {ws}-{ls} Affair Against {loser}",
            ])
            stories.append({'headline': t, 'category': 'game', 'team_id': wid})

        # Walk-off (close home win)
        elif diff == 1 and hw and random.random() < 0.3:
            t = random.choice([
                f"Walk-Off! {winner} Stun {loser} {ws}-{ls}",
                f"{winner} Win It in the Bottom of the 9th, {ws}-{ls}",
                f"Dramatic Finish: {winner} Edge {loser} on Walk-Off, {ws}-{ls}",
                f"Hero! {winner} Walk Off Against {loser}, {ws}-{ls}",
            ])
            stories.append({'headline': t, 'category': 'game', 'team_id': wid})

        # Pitcher's duel
        elif ws <= 2 and ls <= 1 and random.random() < 0.25:
            t = random.choice([
                f"Pitcher's Duel: {winner} Squeeze Past {loser} {ws}-{ls}",
                f"Low-Scoring Classic: {winner} Nip {loser} {ws}-{ls}",
                f"Tight One: {winner} Edge {loser} {ws}-{ls} in Defensive Battle",
            ])
            stories.append({'headline': t, 'category': 'game', 'team_id': wid})

        # Comeback (lost by 1 but down big early - simulate with random)
        elif diff <= 2 and ws >= 6 and random.random() < 0.15:
            t = random.choice([
                f"Comeback Kids: {winner} Rally Late to Beat {loser} {ws}-{ls}",
                f"Never Say Die: {winner} Storm Back to Top {loser} {ws}-{ls}",
                f"{winner} Erase Deficit, Stun {loser} {ws}-{ls}",
            ])
            stories.append({'headline': t, 'category': 'game', 'team_id': wid})

    if len(stories) > 4:
        stories = random.sample(stories, 4)
    return stories


# =========================================================================
# INDIVIDUAL GAME PERFORMANCES
# =========================================================================

def _individual_game_performances(conn, season_id, game_day):
    """Highlight standout individual games from today."""
    stories = []

    # Big batting games from game_batting
    big_bats = conn.execute('''
        SELECT gb.*, p.first_name, p.last_name, p.id as player_id,
               t.name as team_name, t.id as team_id
        FROM game_batting gb
        JOIN players p ON gb.player_id = p.id
        JOIN teams t ON gb.team_id = t.id
        JOIN games g ON gb.game_id = g.id
        WHERE g.season_id = ? AND g.game_day = ?
        AND (gb.home_runs >= 2 OR gb.rbi >= 5 OR (gb.hits >= 4 AND gb.at_bats <= 5))
    ''', (season_id, game_day)).fetchall()

    for b in big_bats:
        name = f"{b['first_name'][0]}. {b['last_name']}"
        if b['home_runs'] >= 3:
            t = random.choice([
                f"THREE HOMERS! {b['first_name']} {b['last_name']} Goes Deep 3 Times for {b['team_name']}",
                f"Hat Trick of Dingers: {b['first_name']} {b['last_name']} Hits 3 HR for {b['team_name']}",
            ])
            stories.append({'headline': t, 'category': 'performance',
                           'player_id': b['player_id'], 'team_id': b['team_id']})
        elif b['home_runs'] >= 2:
            t = random.choice([
                f"{name} Belts 2 Homers, Drives In {b['rbi']} as {b['team_name']} Win",
                f"Multi-HR Night: {b['first_name']} {b['last_name']} Goes Yard Twice for {b['team_name']}",
                f"{b['first_name']} {b['last_name']} Crushes 2 Bombs in {b['team_name']} Victory",
            ])
            stories.append({'headline': t, 'category': 'performance',
                           'player_id': b['player_id'], 'team_id': b['team_id']})
        elif b['rbi'] >= 5:
            t = random.choice([
                f"{b['first_name']} {b['last_name']} Drives In {b['rbi']} as {b['team_name']} Cruise",
                f"{b['rbi']}-RBI Night for {b['first_name']} {b['last_name']} Powers {b['team_name']}",
            ])
            stories.append({'headline': t, 'category': 'performance',
                           'player_id': b['player_id'], 'team_id': b['team_id']})
        elif b['hits'] >= 4:
            t = random.choice([
                f"{b['first_name']} {b['last_name']} Goes {b['hits']}-for-{b['at_bats']} in {b['team_name']} Win",
                f"Perfect Night: {name} Collects {b['hits']} Hits for {b['team_name']}",
            ])
            stories.append({'headline': t, 'category': 'performance',
                           'player_id': b['player_id'], 'team_id': b['team_id']})

    # Dominant pitching
    big_pitching = conn.execute('''
        SELECT gp.*, p.first_name, p.last_name, p.id as player_id,
               t.name as team_name, t.id as team_id
        FROM game_pitching gp
        JOIN players p ON gp.player_id = p.id
        JOIN teams t ON gp.team_id = t.id
        JOIN games g ON gp.game_id = g.id
        WHERE g.season_id = ? AND g.game_day = ?
        AND (gp.strikeouts >= 10 OR (gp.innings_pitched_outs >= 27 AND gp.earned_runs <= 1))
    ''', (season_id, game_day)).fetchall()

    for pt in big_pitching:
        name = f"{pt['first_name']} {pt['last_name']}"
        ip = pt['innings_pitched_outs'] // 3
        if pt['innings_pitched_outs'] >= 27 and pt['earned_runs'] == 0:
            t = random.choice([
                f"GEM: {name} Tosses Complete Game Shutout for {pt['team_name']}",
                f"{name} Dominates with {pt['strikeouts']}K Complete Game Shutout",
                f"Untouchable: {name} Blanks Opponents Over {ip} Innings",
            ])
            stories.append({'headline': t, 'category': 'performance',
                           'player_id': pt['player_id'], 'team_id': pt['team_id']})
        elif pt['strikeouts'] >= 12:
            t = random.choice([
                f"{name} Fans {pt['strikeouts']} as {pt['team_name']} Win",
                f"DOMINANT: {name} Strikes Out {pt['strikeouts']} in Masterful Outing",
                f"{pt['strikeouts']} Punchouts! {name} Overwhelms Opposing Lineup",
            ])
            stories.append({'headline': t, 'category': 'performance',
                           'player_id': pt['player_id'], 'team_id': pt['team_id']})
        elif pt['strikeouts'] >= 10:
            t = f"{name} Racks Up {pt['strikeouts']} Strikeouts for {pt['team_name']}"
            stories.append({'headline': t, 'category': 'performance',
                           'player_id': pt['player_id'], 'team_id': pt['team_id']})

    if len(stories) > 3:
        stories = random.sample(stories, 3)
    return stories


# =========================================================================
# PLAYER MILESTONES
# =========================================================================

def _check_hr_milestones(conn, season_id, game_day):
    stories = []
    for ms in [60, 50, 40, 30, 20]:
        players = conn.execute('''
            SELECT b.home_runs, p.first_name, p.last_name, t.name as team_name,
                   p.id as player_id, t.id as team_id
            FROM batting_stats b JOIN players p ON b.player_id = p.id JOIN teams t ON b.team_id = t.id
            WHERE b.season_id = ? AND b.home_runs = ?
        ''', (season_id, ms)).fetchall()
        for pl in players:
            name = f"{pl['first_name']} {pl['last_name']}"
            tmpl = {
                60: [f"LEGENDARY: {name} Clubs {ms}th Homer — History in the Making!",
                     f"60! {name} Enters Uncharted Territory for {pl['team_name']}"],
                50: [f"HISTORIC: {name} Blasts 50th Homer!", f"{name} Joins Elite 50-HR Club"],
                40: [f"{name} Crushes Number 40!", f"40 Bombs! {name} Keeps Mashing for {pl['team_name']}"],
                30: [f"{name} Launches 30th Homer", f"{name} Reaches 30-HR Plateau for {pl['team_name']}"],
                20: [f"{name} Connects for 20th Dinger", f"{name} Hits the 20-HR Mark"],
            }
            stories.append({'headline': random.choice(tmpl[ms]), 'category': 'milestone',
                           'player_id': pl['player_id'], 'team_id': pl['team_id']})
    return stories


def _check_batting_milestones(conn, season_id, game_day):
    stories = []
    # .400 watch
    hitters = conn.execute('''
        SELECT b.hits, b.at_bats, p.first_name, p.last_name, p.id as player_id,
               t.name as team_name, t.id as team_id
        FROM batting_stats b JOIN players p ON b.player_id = p.id JOIN teams t ON b.team_id = t.id
        WHERE b.season_id = ? AND b.plate_appearances >= 200
        AND CAST(b.hits AS FLOAT) / CASE WHEN b.at_bats > 0 THEN b.at_bats ELSE 1 END >= 0.380
    ''', (season_id,)).fetchall()
    for h in hitters:
        avg = h['hits'] / max(1, h['at_bats'])
        if avg >= 0.400:
            name = f"{h['first_name']} {h['last_name']}"
            stories.append({
                'headline': f".400 WATCH: {name} Still Hitting .{int(avg*1000):03d} for {h['team_name']}!",
                'category': 'milestone', 'player_id': h['player_id'], 'team_id': h['team_id']})
        elif avg >= 0.380 and game_day >= 80:
            name = f"{h['first_name']} {h['last_name']}"
            stories.append({
                'headline': f"Batting Title Race: {name} Hitting .{int(avg*1000):03d}",
                'category': 'milestone', 'player_id': h['player_id'], 'team_id': h['team_id']})

    # RBI milestones
    for ms in [150, 125, 100, 75]:
        rows = conn.execute('''
            SELECT b.rbi, p.first_name, p.last_name, p.id as player_id, t.id as team_id, t.name as team_name
            FROM batting_stats b JOIN players p ON b.player_id = p.id JOIN teams t ON b.team_id = t.id
            WHERE b.season_id = ? AND b.rbi = ?
        ''', (season_id, ms)).fetchall()
        for r in rows:
            name = f"{r['first_name']} {r['last_name']}"
            tmpl = {
                150: f"INCREDIBLE: {name} Reaches {ms} RBI for {r['team_name']}!",
                125: f"{name} Drives In {ms}th Run — Monster Season!",
                100: f"{name} Joins the Century Club with 100 RBI for {r['team_name']}",
                75: f"{name} Drives In 75th Run of the Season",
            }
            stories.append({'headline': tmpl[ms], 'category': 'milestone',
                           'player_id': r['player_id'], 'team_id': r['team_id']})

    # 200 hits
    rows = conn.execute('''
        SELECT b.hits, p.first_name, p.last_name, p.id as player_id, t.id as team_id
        FROM batting_stats b JOIN players p ON b.player_id = p.id JOIN teams t ON b.team_id = t.id
        WHERE b.season_id = ? AND b.hits = 200
    ''', (season_id,)).fetchall()
    for r in rows:
        name = f"{r['first_name']} {r['last_name']}"
        stories.append({'headline': f"{name} Collects 200th Hit of the Season!",
                       'category': 'milestone', 'player_id': r['player_id'], 'team_id': r['team_id']})
    return stories


def _check_pitching_milestones(conn, season_id, game_day):
    stories = []
    for ms in [300, 250, 200, 150]:
        pitchers = conn.execute('''
            SELECT ps.strikeouts, p.first_name, p.last_name, p.id as player_id, t.id as team_id
            FROM pitching_stats ps JOIN players p ON ps.player_id = p.id JOIN teams t ON ps.team_id = t.id
            WHERE ps.season_id = ? AND ps.strikeouts = ?
        ''', (season_id, ms)).fetchall()
        for pt in pitchers:
            name = f"{pt['first_name']} {pt['last_name']}"
            tmpl = {300: f"DOMINANT: {name} Strikes Out 300th Batter!",
                    250: f"{name} Punches Out Number 250!", 200: f"{name} Reaches 200 K Milestone!",
                    150: f"{name} Records 150th Strikeout of the Season"}
            stories.append({'headline': tmpl[ms], 'category': 'milestone',
                           'player_id': pt['player_id'], 'team_id': pt['team_id']})

    for ms in [20, 15, 10]:
        winners = conn.execute('''
            SELECT ps.wins, p.first_name, p.last_name, p.id as player_id, t.id as team_id, t.name as team_name
            FROM pitching_stats ps JOIN players p ON ps.player_id = p.id JOIN teams t ON ps.team_id = t.id
            WHERE ps.season_id = ? AND ps.wins = ?
        ''', (season_id, ms)).fetchall()
        for w in winners:
            name = f"{w['first_name']} {w['last_name']}"
            tmpl = {20: f"{name} Earns 20th Win — Ace Status for {w['team_name']}!",
                    15: f"{name} Picks Up Win #{ms} for {w['team_name']}",
                    10: f"{name} Reaches Double-Digit Wins"}
            stories.append({'headline': tmpl[ms], 'category': 'milestone',
                           'player_id': w['player_id'], 'team_id': w['team_id']})

    # Low ERA check (sub-2.00 at 80+ IP)
    aces = conn.execute('''
        SELECT ps.earned_runs, ps.innings_pitched_outs, p.first_name, p.last_name,
               p.id as player_id, t.id as team_id, t.name as team_name
        FROM pitching_stats ps JOIN players p ON ps.player_id = p.id JOIN teams t ON ps.team_id = t.id
        WHERE ps.season_id = ? AND ps.innings_pitched_outs >= 240
        AND (ps.earned_runs * 27.0 / ps.innings_pitched_outs) < 2.00
    ''', (season_id,)).fetchall()
    for a in aces:
        era = a['earned_runs'] * 27.0 / a['innings_pitched_outs']
        name = f"{a['first_name']} {a['last_name']}"
        stories.append({'headline': f"Sub-2.00 ERA Watch: {name} at {era:.2f} for {a['team_name']}",
                       'category': 'milestone', 'player_id': a['player_id'], 'team_id': a['team_id']})
    return stories


def _check_sb_milestones(conn, season_id, game_day):
    stories = []
    for ms in [50, 40, 30]:
        rows = conn.execute('''
            SELECT b.stolen_bases, p.first_name, p.last_name, p.id as player_id, t.id as team_id
            FROM batting_stats b JOIN players p ON b.player_id = p.id JOIN teams t ON b.team_id = t.id
            WHERE b.season_id = ? AND b.stolen_bases = ?
        ''', (season_id, ms)).fetchall()
        for r in rows:
            name = f"{r['first_name']} {r['last_name']}"
            tmpl = {50: f"Wheels! {name} Swipes {ms}th Bag!",
                    40: f"{name} Steals {ms}th Base!",
                    30: f"Speedster {name} Reaches {ms} Stolen Bases"}
            stories.append({'headline': tmpl[ms], 'category': 'milestone',
                           'player_id': r['player_id'], 'team_id': r['team_id']})
    return stories


def _check_save_milestones(conn, season_id, game_day):
    stories = []
    for ms in [40, 30, 20]:
        rows = conn.execute('''
            SELECT ps.saves, p.first_name, p.last_name, p.id as player_id, t.id as team_id
            FROM pitching_stats ps JOIN players p ON ps.player_id = p.id JOIN teams t ON ps.team_id = t.id
            WHERE ps.season_id = ? AND ps.saves = ?
        ''', (season_id, ms)).fetchall()
        for r in rows:
            name = f"{r['first_name']} {r['last_name']}"
            tmpl = {40: f"Lockdown: {name} Records {ms}th Save!",
                    30: f"{name} Slams Door for Save #{ms}",
                    20: f"Reliable {name} Notches {ms}th Save"}
            stories.append({'headline': tmpl[ms], 'category': 'milestone',
                           'player_id': r['player_id'], 'team_id': r['team_id']})
    return stories


# =========================================================================
# HOT / COLD INDIVIDUAL PLAYERS
# =========================================================================

def _hot_cold_players(conn, season_id, game_day):
    """Find players on hot or cold streaks based on recent stats."""
    stories = []

    # Hottest batters (high OPS/AVG over season with many PA)
    hot_bat = conn.execute('''
        SELECT p.first_name, p.last_name, p.id as player_id, t.name as team_name, t.id as team_id,
               b.home_runs, b.hits, b.at_bats, b.rbi
        FROM batting_stats b JOIN players p ON b.player_id = p.id JOIN teams t ON b.team_id = t.id
        WHERE b.season_id = ? AND b.plate_appearances >= 50
        ORDER BY CAST(b.hits AS FLOAT) / CASE WHEN b.at_bats > 0 THEN b.at_bats ELSE 1 END DESC
        LIMIT 1
    ''', (season_id,)).fetchone()
    if hot_bat and hot_bat['at_bats'] > 0:
        avg = hot_bat['hits'] / hot_bat['at_bats']
        if avg >= 0.320:
            name = f"{hot_bat['first_name']} {hot_bat['last_name']}"
            t = random.choice([
                f"On Fire: {name} Hitting .{int(avg*1000):03d} with {hot_bat['home_runs']} HR for {hot_bat['team_name']}",
                f"{name} Can't Be Stopped — .{int(avg*1000):03d} AVG, {hot_bat['rbi']} RBI for {hot_bat['team_name']}",
            ])
            stories.append({'headline': t, 'category': 'hot_cold',
                           'player_id': hot_bat['player_id'], 'team_id': hot_bat['team_id']})

    # Coldest high-OVR player (good player with bad stats)
    cold = conn.execute('''
        SELECT p.first_name, p.last_name, p.overall, p.id as player_id,
               t.name as team_name, t.id as team_id,
               b.hits, b.at_bats, b.home_runs
        FROM batting_stats b JOIN players p ON b.player_id = p.id JOIN teams t ON b.team_id = t.id
        WHERE b.season_id = ? AND b.plate_appearances >= 50 AND p.overall >= 70
        AND CAST(b.hits AS FLOAT) / CASE WHEN b.at_bats > 0 THEN b.at_bats ELSE 1 END < 0.220
    ''', (season_id,)).fetchall()
    if cold:
        p = random.choice(cold)
        avg = p['hits'] / max(1, p['at_bats'])
        name = f"{p['first_name']} {p['last_name']}"
        t = random.choice([
            f"What's Wrong with {name}? {p['overall']} OVR Star Hitting Just .{int(avg*1000):03d}",
            f"Slumping {name} Can't Find His Swing — .{int(avg*1000):03d} AVG for {p['team_name']}",
            f"{p['team_name']}'s {name} Struggles Continue — .{int(avg*1000):03d} Through {game_day} Games",
        ])
        stories.append({'headline': t, 'category': 'hot_cold',
                       'player_id': p['player_id'], 'team_id': p['team_id']})

    return stories[:2]


# =========================================================================
# TEAM STREAKS
# =========================================================================

def _check_team_streaks(conn, season_id, game_day):
    stories = []
    teams = conn.execute('SELECT id, name FROM teams').fetchall()
    for team in teams:
        recent = conn.execute('''
            SELECT g.home_score, g.away_score, g.home_team_id
            FROM games g WHERE g.season_id = ? AND g.is_complete = 1
                AND (g.home_team_id = ? OR g.away_team_id = ?)
            ORDER BY g.id DESC LIMIT 12
        ''', (season_id, team['id'], team['id'])).fetchall()
        if len(recent) < 5:
            continue
        streak, streak_type = 0, None
        for g in recent:
            won = (g['home_team_id'] == team['id'] and g['home_score'] > g['away_score']) or \
                  (g['home_team_id'] != team['id'] and g['away_score'] > g['home_score'])
            if streak == 0:
                streak_type = 'win' if won else 'loss'; streak = 1
            elif (streak_type == 'win' and won) or (streak_type == 'loss' and not won):
                streak += 1
            else:
                break
        if streak_type == 'win' and streak >= 6:
            t = random.choice([
                f"{team['name']} Extend Win Streak to {streak} Games!",
                f"Red Hot {team['name']} Make It {streak} Straight!",
                f"Unstoppable: {team['name']} Reel Off {streak} Consecutive Wins",
                f"Can Anyone Stop the {team['name']}? {streak} Wins and Counting",
                f"Rolling: {team['name']} Have Won {streak} in a Row",
            ])
            stories.append({'headline': t, 'category': 'streak', 'team_id': team['id']})
        elif streak_type == 'loss' and streak >= 6:
            t = random.choice([
                f"{team['name']} Skid Reaches {streak} Losses",
                f"Struggling {team['name']} Drop {streak}th Straight",
                f"Dark Times: {team['name']} Freefall Hits {streak} Games",
                f"When Will It End? {team['name']} Lose {streak} in a Row",
                f"Panic Mode: {team['name']} Can't Buy a Win, Lose {streak} Straight",
            ])
            stories.append({'headline': t, 'category': 'streak', 'team_id': team['id']})
    return stories


# =========================================================================
# RANKINGS, SURPRISES, AWARD RACES, PENNANT
# =========================================================================

def _power_rankings(conn, season_id, game_day):
    top5 = conn.execute('''
        SELECT t.name, s.wins, s.losses FROM standings s
        JOIN teams t ON s.team_id = t.id WHERE s.season_id = ?
        ORDER BY s.wins DESC, s.losses ASC LIMIT 5
    ''', (season_id,)).fetchall()
    if not top5:
        return []
    rankings = ', '.join(f"#{i+1} {t['name']} ({t['wins']}-{t['losses']})" for i, t in enumerate(top5))
    t = random.choice([
        f"Power Rankings Day {game_day}: {top5[0]['name']} Lead the Pack",
        f"UBL Power Rankings: {top5[0]['name']} Still on Top After {game_day} Games",
        f"Day {game_day} Rankings: {top5[0]['name']} Hold Steady at #1",
    ])
    return [{'headline': t, 'body': rankings, 'category': 'rankings'}]


def _surprise_teams(conn, season_id, game_day):
    """Teams doing much better or worse than expected (based on roster OVR)."""
    stories = []
    teams = conn.execute('''
        SELECT t.id, t.name, s.wins, s.losses,
               (SELECT AVG(p.overall) FROM players p WHERE p.team_id = t.id
                AND p.is_active = 1 AND p.roster_status = 'active') as avg_ovr
        FROM standings s JOIN teams t ON s.team_id = t.id
        WHERE s.season_id = ? AND (s.wins + s.losses) >= 20
        ORDER BY s.wins DESC
    ''', (season_id,)).fetchall()

    for team in teams:
        total = team['wins'] + team['losses']
        if total == 0:
            continue
        pct = team['wins'] / total
        avg_ovr = team['avg_ovr'] or 60
        # Overachieving: low talent, high wins
        if avg_ovr < 60 and pct >= 0.550:
            t = random.choice([
                f"Cinderella Story: {team['name']} ({team['wins']}-{team['losses']}) Defying Expectations",
                f"Nobody Saw This Coming: {team['name']} Emerge as Surprise Contenders",
                f"Small Budget, Big Heart: {team['name']} Keep Winning at {team['wins']}-{team['losses']}",
            ])
            stories.append({'headline': t, 'category': 'surprise', 'team_id': team['id']})
        # Underachieving: high talent, losing
        elif avg_ovr >= 68 and pct < 0.430:
            t = random.choice([
                f"What's Wrong with {team['name']}? Talented Roster Stuck at {team['wins']}-{team['losses']}",
                f"Underachieving {team['name']} Can't Figure It Out ({team['wins']}-{team['losses']})",
                f"Expectations vs Reality: {team['name']} Disappointing at {team['wins']}-{team['losses']}",
            ])
            stories.append({'headline': t, 'category': 'surprise', 'team_id': team['id']})

    return stories[:2]


def _award_race(conn, season_id, game_day):
    stories = []
    mvp = conn.execute('''
        SELECT p.first_name, p.last_name, p.id as player_id, t.name as team_name,
               b.home_runs, b.rbi, b.hits, b.at_bats
        FROM batting_stats b JOIN players p ON b.player_id = p.id JOIN teams t ON b.team_id = t.id
        WHERE b.season_id = ? AND b.at_bats >= 100
        ORDER BY (b.home_runs * 3 + b.rbi * 2 + b.hits * 1.5) DESC LIMIT 3
    ''', (season_id,)).fetchall()
    if mvp:
        contenders = []
        for m in mvp:
            avg = m['hits'] / max(1, m['at_bats'])
            contenders.append(f"{m['first_name']} {m['last_name']} (.{int(avg*1000):03d}/{m['home_runs']}HR/{m['rbi']}RBI)")
        stories.append({
            'headline': f"MVP Race Heats Up: {contenders[0].split('(')[0].strip()} Leads the Pack",
            'body': ' | '.join(contenders),
            'category': 'awards', 'player_id': mvp[0]['player_id']})

    cy = conn.execute('''
        SELECT p.first_name, p.last_name, p.id as player_id,
               ps.wins, ps.losses, ps.strikeouts, ps.earned_runs, ps.innings_pitched_outs
        FROM pitching_stats ps JOIN players p ON ps.player_id = p.id
        WHERE ps.season_id = ? AND ps.innings_pitched_outs >= 100
        ORDER BY (ps.wins * 5 + ps.strikeouts * 0.5 - ps.earned_runs * 2) DESC LIMIT 1
    ''', (season_id,)).fetchone()
    if cy:
        era = (cy['earned_runs'] * 27.0 / cy['innings_pitched_outs']) if cy['innings_pitched_outs'] > 0 else 0
        name = f"{cy['first_name']} {cy['last_name']}"
        stories.append({
            'headline': f"Cy Young Watch: {name} — {cy['wins']}-{cy['losses']}, {era:.2f} ERA, {cy['strikeouts']} K",
            'category': 'awards', 'player_id': cy['player_id']})
    return stories


def _pennant_race(conn, season_id, game_day):
    stories = []
    divisions = conn.execute('SELECT DISTINCT d.id, d.name FROM divisions d').fetchall()
    for div in divisions:
        top2 = conn.execute('''
            SELECT t.name, s.wins, s.losses FROM standings s
            JOIN teams t ON s.team_id = t.id
            WHERE s.season_id = ? AND t.division_id = ?
            ORDER BY s.wins DESC LIMIT 2
        ''', (season_id, div['id'])).fetchall()
        if len(top2) == 2:
            gap = top2[0]['wins'] - top2[1]['wins']
            if gap <= 3:
                t = random.choice([
                    f"Pennant Race! {top2[0]['name']} Lead {top2[1]['name']} by {gap} Game{'s' if gap != 1 else ''} in {div['name']}",
                    f"Down to the Wire in {div['name']}: {top2[0]['name']} vs {top2[1]['name']} — {gap} Game{'s' if gap != 1 else ''} Apart",
                ])
                stories.append({'headline': t, 'category': 'pennant'})
    return stories


def _weekly_wrapup(conn, season_id, game_day):
    """Quick weekly recap of league-wide action."""
    stories = []
    # Best record this week
    best = conn.execute('''
        SELECT t.name, s.wins, s.losses FROM standings s
        JOIN teams t ON s.team_id = t.id WHERE s.season_id = ?
        ORDER BY s.wins DESC LIMIT 1
    ''', (season_id,)).fetchone()
    worst = conn.execute('''
        SELECT t.name, s.wins, s.losses FROM standings s
        JOIN teams t ON s.team_id = t.id WHERE s.season_id = ?
        ORDER BY s.wins ASC LIMIT 1
    ''', (season_id,)).fetchone()
    if best and worst:
        stories.append({
            'headline': f"Week {game_day // 7} Wrap: {best['name']} Lead UBL at {best['wins']}-{best['losses']}, {worst['name']} Trail at {worst['wins']}-{worst['losses']}",
            'category': 'wrapup'})
    return stories


# =========================================================================
# MINOR LEAGUE / DEV POOL REPORTS
# =========================================================================

_BAT_VERBS_HOT = [
    "is tearing up Triple-A pitching", "continues to dominate in the minors",
    "has been on a hitting tear in development camp", "is showing big league ready bat speed",
    "is turning heads with consistent production", "has been unstoppable at the plate in Triple-A",
    "is mashing at every level of the minors", "leads all minor leaguers in hitting",
]
_PIT_VERBS_HOT = [
    "is dominating minor league hitters", "continues to mow down batters in Triple-A",
    "has been unhittable in the minors", "is showing electric stuff in camp",
    "has scouts buzzing with his arm", "is painting corners in simulated outings",
    "is looking ready for a call-up", "has overpowered every lineup he's faced",
]
_STRUGGLE_VERBS = [
    "has been struggling to find his swing", "is working through mechanical issues",
    "has hit a rough patch in development", "hasn't found his rhythm yet",
    "is still adjusting to pro competition", "took a step back this week in camp",
]

def _minor_league_reports(conn, season_id, game_day):
    """Dev pool headlines based on player attributes and growth potential."""
    stories = []
    minors = conn.execute('''
        SELECT p.*, t.name as team_name FROM players p
        JOIN teams t ON p.team_id = t.id
        WHERE p.roster_status = 'minors' AND p.is_active = 1 AND p.is_retired = 0
        ORDER BY p.potential DESC
    ''').fetchall()
    if not minors:
        return stories

    for p in minors[:10]:
        is_pitcher = p['position'] in ('SP', 'RP', 'CL')
        name = f"{p['first_name']} {p['last_name']}"
        gap = p['potential'] - p['overall']

        # Near-ready: call-up buzz
        if p['overall'] >= 58 and gap <= 10:
            t = random.choice([
                f"Call-Up Watch: {p['team_name']}'s {name} ({p['position']}) Looks Ready at {p['overall']} OVR",
                f"When Will {p['team_name']} Promote {name}? {p['position']} at {p['overall']} OVR, POT {p['potential']}",
                f"{name} Knocking on the Door — {p['team_name']} Prospect Nearly Big League Ready",
            ])
            stories.append({'headline': t, 'category': 'minors',
                           'team_id': p['team_id'], 'player_id': p['id']})

        # Blue-chip prospect (high potential, regardless of current)
        elif p['potential'] >= 80:
            # Attribute-based headlines
            if is_pitcher:
                if p['velocity'] >= 70:
                    t = f"{p['team_name']}'s {name} Touching Triple Digits in Minor League Outings — POT {p['potential']}"
                elif p['control'] >= 70:
                    t = f"Precision Machine: {name} Painting Corners in {p['team_name']}'s System — POT {p['potential']}"
                else:
                    t = f"{p['team_name']}'s Top Arm {name} ({p['position']}) {random.choice(_PIT_VERBS_HOT)} — POT {p['potential']}"
            else:
                if p['power'] >= 70:
                    t = f"Power Surge: {name} Launching Balls Out of Minor League Parks for {p['team_name']} — POT {p['potential']}"
                elif p['speed'] >= 70:
                    t = f"Blazing Fast: {name} Terrorizing Basepaths in {p['team_name']}'s System — POT {p['potential']}"
                elif p['contact'] >= 70:
                    t = f"Sweet Swing: {name} Making Consistent Contact in Minors for {p['team_name']} — POT {p['potential']}"
                else:
                    t = f"{p['team_name']}'s {name} ({p['position']}) {random.choice(_BAT_VERBS_HOT)} — POT {p['potential']}"
            stories.append({'headline': t, 'category': 'minors',
                           'team_id': p['team_id'], 'player_id': p['id']})

        # Growing prospect (big gap between OVR and POT)
        elif gap >= 20 and p['potential'] >= 70:
            t = random.choice([
                f"Raw but Talented: {name} ({p['position']}) Has Huge Ceiling at POT {p['potential']} in {p['team_name']}'s System",
                f"Development Watch: {p['team_name']}'s {name} Still Growing — OVR {p['overall']}, POT {p['potential']}",
                f"Patience Required: {name} Flashes Brilliance but OVR {p['overall']} Says He Needs More Time",
            ])
            stories.append({'headline': t, 'category': 'minors',
                           'team_id': p['team_id'], 'player_id': p['id']})

        # Struggling prospect
        elif p['overall'] < 45 and gap > 15 and random.random() < 0.3:
            t = f"{name} ({p['position']}) {random.choice(_STRUGGLE_VERBS)} in {p['team_name']}'s system"
            stories.append({'headline': t, 'category': 'minors',
                           'team_id': p['team_id'], 'player_id': p['id']})

    if len(stories) > 4:
        stories = random.sample(stories, 4)
    return stories


# =========================================================================
# MID-SEASON EXTENSION BUZZ
# =========================================================================

def _extension_buzz(conn, season_id, game_day):
    """Generate rumors about upcoming contract extensions during the season."""
    stories = []
    season = conn.execute('SELECT year FROM seasons WHERE id = ?', (season_id,)).fetchone()
    year = season['year']

    eligible = conn.execute('''
        SELECT p.first_name, p.last_name, p.overall, p.contract_years, p.loyalty,
               p.team_tenure, p.contract_salary, p.id as player_id,
               t.name as team_name, t.id as team_id, t.budget, t.payroll
        FROM players p JOIN teams t ON p.team_id = t.id
        WHERE p.contract_years <= 1 AND p.is_active = 1 AND p.is_retired = 0
        AND p.is_free_agent = 0 AND p.roster_status = 'active' AND p.overall >= 60
    ''').fetchall()

    for p in random.sample(eligible, min(3, len(eligible))):
        name = f"{p['first_name']} {p['last_name']}"
        loyalty = p['loyalty'] or 0
        cap = (p['budget'] or 85000000) - (p['payroll'] or 0)

        if loyalty >= 60:
            t = random.choice([
                f"Extension Talks: Loyal {name} ({p['overall']} OVR) Expected to Re-Sign with {p['team_name']}",
                f"{name} and {p['team_name']} in 'Productive' Extension Discussions — Loyalty at {loyalty}",
            ])
        elif p['overall'] >= 80 and cap > 10_000_000:
            t = random.choice([
                f"Big Money Talks: {p['team_name']} Looking to Lock Up Star {name} ({p['overall']} OVR)",
                f"Extension Watch: Can {p['team_name']} Afford to Keep {name}? Cap Space: {format_money(cap)}",
            ])
        elif p['overall'] >= 70 and cap < 5_000_000:
            t = random.choice([
                f"Budget Crunch: {p['team_name']} May Lose {name} ({p['overall']} OVR) — Only {format_money(cap)} in Cap Space",
                f"Tough Choice: {p['team_name']} Short on Cash to Extend {name}",
            ])
        else:
            t = f"{name} ({p['overall']} OVR, {p['contract_years']}yr left) and {p['team_name']} Discussing Future"

        stories.append({'headline': t, 'category': 'extension_buzz',
                       'team_id': p['team_id'], 'player_id': p['player_id']})

    return stories[:2]


# =========================================================================
# CONTRACT EXTENSION SYSTEM (offseason)
# =========================================================================

def negotiate_extensions(conn, season_id):
    """Players with 1 year left may sign extensions before free agency.
    Decision influenced by stats, loyalty, budget, personality."""
    season = conn.execute('SELECT year FROM seasons WHERE id = ?', (season_id,)).fetchone()
    year = season['year']
    extensions = []
    stories = []

    eligible = conn.execute('''
        SELECT p.*, t.name as team_name, t.budget, t.payroll
        FROM players p JOIN teams t ON p.team_id = t.id
        WHERE p.contract_years <= 1 AND p.is_active = 1 AND p.is_retired = 0
        AND p.is_free_agent = 0 AND p.roster_status = 'active' AND p.overall >= 50
    ''').fetchall()

    for p in eligible:
        name = f"{p['first_name']} {p['last_name']}"
        age = year - p['birth_year']
        loyalty = p['loyalty'] or 0
        tenure = p['team_tenure'] or 0
        cap_space = (p['budget'] or 85000000) - (p['payroll'] or 0)

        demand_salary = _calc_ext_salary(conn, p, season_id, age)
        demand_years = _calc_ext_years(p['overall'], age)

        # Budget check
        if demand_salary > cap_space * 0.4:
            if demand_salary > cap_space * 0.7:
                if random.random() < 0.3:
                    stories.append({
                        'headline': f"{p['team_name']} Unable to Afford Extension for {name} — Headed to Free Agency",
                        'category': 'extension', 'team_id': p['team_id'], 'player_id': p['id']})
                continue
            demand_salary = int(cap_space * 0.35)

        accept = _ext_accept_chance(p, loyalty, tenure, age, demand_salary)

        if random.random() < accept:
            conn.execute('UPDATE players SET contract_years = ?, contract_salary = ? WHERE id = ?',
                        (demand_years, demand_salary, p['id']))
            sal = format_money(demand_salary)
            extensions.append({'player_id': p['id'], 'name': name, 'team': p['team_name'],
                              'years': demand_years, 'salary': demand_salary})

            t = random.choice([
                f"{name} Signs {demand_years}-Year, {sal} Extension with {p['team_name']}!",
                f"EXTENSION: {name} Stays with {p['team_name']} — {demand_years}yr/{sal}",
                f"{p['team_name']} Lock Up {name} to {demand_years}-Year Deal Worth {sal}",
                f"Loyalty Rewarded: {name} Extends with {p['team_name']} ({demand_years}yr/{sal})",
                f"Done Deal: {name} Commits to {p['team_name']} — {demand_years} Years, {sal}",
            ])
            stories.append({'headline': t, 'category': 'extension',
                           'team_id': p['team_id'], 'player_id': p['id']})

            conn.execute('''INSERT INTO transactions (season_id, type, player_id, to_team_id, details)
                VALUES (?, 'extension', ?, ?, ?)''',
                (season_id, p['id'], p['team_id'], f"{demand_years}yr/{sal} extension"))
        else:
            if random.random() < 0.35:
                t = random.choice([
                    f"{name} Declines Extension Offer from {p['team_name']} — Will Test Free Agency",
                    f"No Deal: {name} and {p['team_name']} Can't Agree on Terms",
                    f"{name} Wants to Explore Options, Rejects {p['team_name']} Extension",
                    f"{p['team_name']}'s {name} Bets on Himself, Declines Extension",
                ])
                stories.append({'headline': t, 'category': 'extension',
                               'team_id': p['team_id'], 'player_id': p['id']})

    for story in stories:
        conn.execute('''INSERT INTO news (season_id, game_day, headline, category,
            related_team_id, related_player_id) VALUES (?, 0, ?, ?, ?, ?)''',
            (season_id, story['headline'], story['category'],
             story.get('team_id'), story.get('player_id')))
    conn.commit()
    return extensions, stories


def _calc_ext_salary(conn, player, season_id, age):
    from offseason import calculate_salary
    base = calculate_salary(player['overall'], age)
    is_pitcher = player['position'] in ('SP', 'RP', 'CL')

    if is_pitcher:
        stats = conn.execute('''SELECT wins, strikeouts, saves, earned_runs, innings_pitched_outs
            FROM pitching_stats WHERE season_id = ? AND player_id = ? AND games > 0
        ''', (season_id, player['id'])).fetchone()
        if stats and stats['innings_pitched_outs'] > 0:
            era = (stats['earned_runs'] * 27.0) / stats['innings_pitched_outs']
            if era < 2.50: base = int(base * 1.5)
            elif era < 3.00: base = int(base * 1.3)
            elif era < 3.50: base = int(base * 1.15)
            if stats['wins'] >= 15: base = int(base * 1.2)
            if stats['strikeouts'] >= 200: base = int(base * 1.15)
            if stats['saves'] >= 30: base = int(base * 1.3)
    else:
        stats = conn.execute('''SELECT hits, at_bats, home_runs, rbi, stolen_bases
            FROM batting_stats WHERE season_id = ? AND player_id = ? AND games > 0
        ''', (season_id, player['id'])).fetchone()
        if stats and stats['at_bats'] > 0:
            avg = stats['hits'] / stats['at_bats']
            if avg >= .320: base = int(base * 1.5)
            elif avg >= .300: base = int(base * 1.3)
            elif avg >= .280: base = int(base * 1.15)
            if stats['home_runs'] >= 30: base = int(base * 1.3)
            elif stats['home_runs'] >= 20: base = int(base * 1.15)
            if stats['rbi'] >= 100: base = int(base * 1.2)
    return base


def _calc_ext_years(overall, age):
    if age >= 35: return 1
    elif age >= 32: return random.choice([1, 2])
    elif overall >= 85: return random.choice([4, 5, 6])
    elif overall >= 75: return random.choice([3, 4])
    elif overall >= 65: return random.choice([2, 3])
    else: return random.choice([1, 2])


def _ext_accept_chance(player, loyalty, tenure, age, salary):
    chance = 0.40
    if loyalty >= 80: chance += 0.35
    elif loyalty >= 60: chance += 0.25
    elif loyalty >= 40: chance += 0.15
    elif loyalty >= 20: chance += 0.08
    if tenure >= 6: chance += 0.15
    elif tenure >= 3: chance += 0.08
    if age >= 33: chance += 0.15
    elif age >= 30: chance += 0.08
    if age <= 27 and player['overall'] >= 80: chance -= 0.20
    try:
        personality = player['personality']
    except (KeyError, IndexError):
        personality = 'normal'
    if personality == 'gritty': chance += 0.15
    elif personality == 'flashy': chance -= 0.15
    elif personality == 'leader': chance += 0.10
    elif personality == 'cerebral': chance += 0.05
    return max(0.05, min(0.95, chance))


# =========================================================================
# OFFSEASON HEADLINES
# =========================================================================

def generate_retirement_headlines(conn, season_id, retirements):
    for p in retirements:
        pd = dict(p)
        name = f"{pd['first_name']} {pd['last_name']}"
        tenure = pd.get('team_tenure') or 0
        ovr = pd.get('overall') or 50
        personality = pd.get('personality', 'normal') or 'normal'
        team_name = ''
        if pd.get('team_id'):
            team = conn.execute('SELECT name FROM teams WHERE id = ?', (pd['team_id'],)).fetchone()
            team_name = team['name'] if team else ''
        
        # Calculate career length
        season_row = conn.execute('SELECT year FROM seasons WHERE id = ?', (season_id,)).fetchone()
        season_year = season_row['year'] if season_row else 2025
        career_years = season_year - pd.get('debut_season', season_year)
        age = season_year - pd['birth_year']
        
        # 20+ year career — truly legendary
        if career_years >= 20:
            t = random.choice([
                f"LEGEND RETIRES: {name} Calls It a Career After {career_years} Incredible Seasons",
                f"End of a Dynasty: {name} Retires After {career_years} Years of Excellence",
                f"Hall of Fame Awaits: {name} Hangs Up the Cleats After {career_years}-Year Career",
                f"Thank You, {name}: A {career_years}-Year Career That Defined an Era",
                f"Farewell to a Legend: {name}'s {career_years}-Year Journey Comes to a Close at Age {age}",
                f"Standing Ovation: {name} Retires — {career_years} Seasons, Countless Memories",
            ])
        # 15-19 year career — hall of fame caliber
        elif career_years >= 15:
            t = random.choice([
                f"Remarkable Run: {name} Retires After {career_years} Seasons in the UBL",
                f"Future Hall of Famer? {name} Retires After {career_years} Stellar Years",
                f"Iron Man {name} Finally Hangs Them Up — {career_years} Seasons, Age {age}",
                f"What a Career: {name} Calls It Quits After {career_years} Years",
                f"{name} Bows Out at {age} — {career_years} Years of Greatness",
            ])
        # Franchise player (long tenure with one team)
        elif tenure >= 10 and team_name:
            t = random.choice([
                f"End of an Era: {name} Retires After {tenure} Legendary Years with {team_name}",
                f"Franchise Icon {name} Hangs Up the Cleats — {tenure} Years with {team_name}",
                f"Thank You Legend: {name} Calls It a Career After {tenure} Seasons in {team_name}",
                f"Mr. {team_name.split()[-1]}: {name} Retires After {tenure} Devoted Seasons",
            ])
        elif tenure >= 4 and team_name:
            t = random.choice([
                f"{name} Announces Retirement After {tenure} Seasons with {team_name}",
                f"Thank You, {name}: {team_name} Veteran Retires After {career_years}-Year Career",
                f"{team_name}'s {name} Hangs 'Em Up After {tenure} Faithful Seasons",
            ])
        # Personality-specific
        elif personality == 'leader' and ovr >= 65:
            t = random.choice([
                f"Clubhouse Legend {name} Retires — Teammates Call Him 'The Best Captain'",
                f"Leader to the End: {name} Retires, Leaves Behind Lasting Legacy",
            ])
        elif personality == 'hothead':
            t = random.choice([
                f"Fiery {name} Finally Cools Off — Announces Retirement",
                f"End of the Road for {name} — Passion, Fire, and a Career Well Lived",
            ])
        # Default
        else:
            t = random.choice([
                f"{name} Retires from Professional Baseball After {career_years} Years",
                f"{name} Calls It a Career at Age {age}",
                f"Farewell: {name} Announces Retirement After {career_years} Seasons",
                f"{name}, {age}, Hangs Up the Cleats",
            ])
        conn.execute('''INSERT INTO news (season_id, game_day, headline, category,
            related_team_id, related_player_id) VALUES (?, 0, ?, 'retirement', ?, ?)''',
            (season_id, t, pd.get('team_id'), pd['id']))
    conn.commit()


def generate_promotion_headlines(conn, season_id, promoted):
    for p in promoted:
        pd = dict(p)
        name = f"{pd['first_name']} {pd['last_name']}"
        team = conn.execute('SELECT name FROM teams WHERE id = ?', (pd['team_id'],)).fetchone()
        tn = team['name'] if team else 'Unknown'
        t = random.choice([
            f"{tn} Promote Top Prospect {name} ({pd['position']}) to Active Roster!",
            f"The Wait Is Over: {name} ({pd['position']}) Called Up by {tn}",
            f"{name} Gets the Call! {tn} Promote {pd['position']} from Development Pool",
            f"Big League Bound: {name} Earns Promotion to {tn}'s 25-Man Roster",
        ])
        conn.execute('''INSERT INTO news (season_id, game_day, headline, category,
            related_team_id, related_player_id) VALUES (?, 0, ?, 'promotion', ?, ?)''',
            (season_id, t, pd['team_id'], pd['id']))
    conn.commit()


def generate_cut_headlines(conn, season_id, released):
    for p in released:
        tenure = p.get('tenure', 0) or 0
        loyalty = p.get('loyalty', 0) or 0
        if tenure >= 5:
            t = random.choice([
                f"Tough Decision: {p['team']} Release Longtime Veteran {p['player']} ({tenure} Years)",
                f"End of an Era in {p['team']}: {p['player']} Designated for Release After {tenure} Seasons",
                f"Emotional Goodbye: {p['team']} Part Ways with {tenure}-Year Vet {p['player']}",
            ])
        elif loyalty >= 40:
            t = random.choice([
                f"Fan Favorite {p['player']} Cut by {p['team']} Despite Loyal Service",
                f"{p['team']} Release {p['player']} in Difficult Roster Decision",
            ])
        else:
            t = random.choice([
                f"{p['team']} Release {p['player']} in Roster Move",
                f"{p['player']} Designated for Assignment by {p['team']}",
                f"Roster Trim: {p['team']} Cut {p['player']}",
            ])
        conn.execute('''INSERT INTO news (season_id, game_day, headline, category)
            VALUES (?, 0, ?, 'roster')''', (season_id, t))
    conn.commit()


def generate_offseason_recap(conn, season_id, summary):
    """Generate a summary headline for the entire offseason."""
    ext_count = len(summary.get('extensions', []))
    sign_count = len(summary.get('signings', []))
    ret_count = len(summary.get('retirements', []))
    cut_count = len(summary.get('released', []))

    parts = []
    if ext_count > 0: parts.append(f"{ext_count} extensions signed")
    if sign_count > 0: parts.append(f"{sign_count} free agents signed")
    if ret_count > 0: parts.append(f"{ret_count} retirements")
    if cut_count > 0: parts.append(f"{cut_count} roster cuts")

    if parts:
        conn.execute('''INSERT INTO news (season_id, game_day, headline, category)
            VALUES (?, 0, ?, 'offseason')''',
            (season_id, f"Offseason Recap: {', '.join(parts)}"))

    # Biggest signing
    signings = summary.get('signings', [])
    if signings:
        top = max(signings, key=lambda s: s.get('salary', 0))
        sal = format_money(top['salary'])
        conn.execute('''INSERT INTO news (season_id, game_day, headline, category, related_team_id)
            VALUES (?, 0, ?, 'offseason', ?)''',
            (season_id,
             f"Biggest Signing: {top['player_name']} Signs {top['years']}yr/{sal} Deal with {top['team_name']}",
             top['team_id']))

    # Biggest extension
    exts = summary.get('extensions', [])
    if exts:
        top_ext = max(exts, key=lambda e: e.get('salary', 0))
        sal = format_money(top_ext['salary'])
        conn.execute('''INSERT INTO news (season_id, game_day, headline, category)
            VALUES (?, 0, ?, 'offseason')''',
            (season_id, f"Top Extension: {top_ext['name']} Locked Up for {top_ext['years']}yr/{sal} by {top_ext['team']}"))

    conn.commit()


# Keep legacy function name
def generate_end_of_season_awards(conn, season_id):
    pass


# =========================================================================
# PERSONAL LIFE HEADLINES (birthdays, marriages, charity, hobbies)
# =========================================================================

# Pre-built personal event pools — these give the sim real texture
_SPOUSE_FIRST_NAMES = [
    'Emma', 'Olivia', 'Sophia', 'Isabella', 'Mia', 'Charlotte', 'Amelia', 'Harper',
    'Evelyn', 'Abigail', 'Ella', 'Scarlett', 'Grace', 'Victoria', 'Riley', 'Aria',
    'Luna', 'Chloe', 'Penelope', 'Layla', 'Zoey', 'Nora', 'Lily', 'Eleanor',
    'Hannah', 'Lillian', 'Addison', 'Aubrey', 'Ellie', 'Stella', 'Natalie', 'Leah',
]

_CHARITY_CAUSES = [
    'children\'s hospital', 'literacy programs', 'youth baseball leagues',
    'hunger relief', 'veterans\' support', 'cancer research', 'disaster relief',
    'inner-city sports programs', 'education scholarships', 'environmental conservation',
    'mental health awareness', 'homelessness prevention', 'animal shelters',
    'clean water initiatives', 'STEM education for underserved communities',
]

_HOBBIES = [
    'fishing', 'golf', 'cooking', 'gaming', 'painting', 'photography',
    'guitar', 'chess', 'woodworking', 'surfing', 'hiking', 'car restoration',
    'wine collecting', 'drone racing', 'poker', 'fantasy football',
    'martial arts training', 'DJing', 'skateboarding', 'film production',
]

_BUSINESS_VENTURES = [
    'restaurant', 'clothing line', 'sports bar', 'sneaker brand',
    'fitness app', 'podcast', 'coffee roastery', 'barbershop chain',
    'tequila brand', 'music label', 'car wash franchise', 'food truck',
    'real estate portfolio', 'hot sauce company', 'NFT collection',
    'batting cage facility', 'youth academy',
]

_PET_TYPES = [
    'golden retriever', 'French bulldog', 'German shepherd', 'labrador',
    'cat', 'parrot', 'bearded dragon', 'husky', 'rescue dog', 'corgi',
    'pitbull', 'Great Dane', 'miniature horse', 'two kittens', 'tortoise',
]

_PET_NAMES = [
    'Ace', 'Slugger', 'Homer', 'Diesel', 'Tank', 'Biscuit', 'Mochi',
    'Duke', 'Bear', 'Noodle', 'Zeus', 'Bambi', 'Rocket', 'Coco', 'Blue',
    'Maverick', 'Pepper', 'Bruno', 'Teddy', 'Oreo',
]


def _personal_life_headlines(conn, season_id, game_day):
    """Generate personal life stories — marriages, birthdays, charity, hobbies, etc."""
    stories = []
    
    season = conn.execute('SELECT year FROM seasons WHERE id = ?', (season_id,)).fetchone()
    year = season['year'] if season else 2025
    
    # Get random active players (not everyone gets headlines every period)
    players = conn.execute('''
        SELECT p.*, t.name as team_name, t.abbreviation as team_abbr
        FROM players p
        JOIN teams t ON p.team_id = t.id
        WHERE p.is_active = 1 AND p.is_retired = 0
        ORDER BY RANDOM() LIMIT 8
    ''').fetchall()
    
    for p in players:
        name = f"{p['first_name']} {p['last_name']}"
        team = p['team_name']
        age = year - p['birth_year']
        personality = p.get('personality', 'normal') or 'normal'
        
        # Each player has a small chance of each event type
        event_roll = random.random()
        
        if event_roll < 0.10:
            # BIRTHDAY (simulate it landing during the season)
            # Only if age is a notable number or they're a star
            if age in (21, 25, 30, 35, 40) or p['overall'] >= 70 or random.random() < 0.3:
                templates = [
                    f"Happy Birthday! {team}'s {name} Turns {age} Today",
                    f"{name} Celebrates {age}th Birthday — Teammates Surprise Him in Clubhouse",
                    f"Milestone: {name} Turns {age}, Teammates Gift Custom Bat",
                ]
                if age == 21:
                    templates.append(f"{name} Turns 21 — '{team} Clubhouse Got Me a Cake' He Says")
                elif age == 30:
                    templates.append(f"The Big 3-0: {name} Enters New Decade Still Going Strong")
                elif age == 35:
                    templates.append(f"35 and Thriving: {name} Shows No Signs of Slowing Down")
                elif age == 40:
                    templates.append(f"Legendary: {name} Turns 40, Still Competing at Highest Level")
                stories.append({
                    'headline': random.choice(templates),
                    'category': 'personal', 'team_id': p['team_id'], 'player_id': p['id'],
                })
        
        elif event_roll < 0.16:
            # MARRIAGE / ENGAGEMENT
            if 24 <= age <= 38 and random.random() < 0.5:
                spouse = random.choice(_SPOUSE_FIRST_NAMES)
                templates = [
                    f"Congrats! {name} Announces Engagement to Longtime Partner {spouse}",
                    f"Off the Market: {team}'s {name} Ties the Knot with {spouse}",
                    f"Wedding Bells: {name} Marries {spouse} in Offseason-Style Ceremony",
                    f"{name} Engaged — Teammates Joke 'We Better Be Invited'",
                    f"Love & Baseball: {name} and {spouse} Announce Their Engagement",
                ]
                stories.append({
                    'headline': random.choice(templates),
                    'category': 'personal', 'team_id': p['team_id'], 'player_id': p['id'],
                })
        
        elif event_roll < 0.22:
            # NEW BABY
            if 23 <= age <= 40 and random.random() < 0.4:
                baby_type = random.choice(['boy', 'girl', 'twins'])
                templates = [
                    f"It's a {baby_type.title() if baby_type != 'twins' else 'Double Play'}! {name} Welcomes New Addition to Family",
                    f"Dad Duty: {name} Skips Optional Workout After Birth of {baby_type}",
                    f"Congratulations to {name} and Family on Arrival of Baby {baby_type.title()}!",
                    f"{team}'s {name} All Smiles After Becoming a Father — 'Best Day of My Life'",
                ]
                if baby_type == 'twins':
                    templates.append(f"Double Play! {name} Welcomes Twins — 'Two Rookies at Home'")
                stories.append({
                    'headline': random.choice(templates),
                    'category': 'personal', 'team_id': p['team_id'], 'player_id': p['id'],
                })
        
        elif event_roll < 0.30:
            # CHARITY / COMMUNITY
            cause = random.choice(_CHARITY_CAUSES)
            amount = random.choice(['$50K', '$100K', '$250K', '$500K', '$1M'])
            templates = [
                f"Giving Back: {name} Donates {amount} to {cause}",
                f"{name} Hosts Charity Event for {cause}, Raises {amount}",
                f"Community Hero: {team}'s {name} Launches Foundation for {cause}",
                f"{name} Visits Local {cause.split()[-1]} — 'This Is Bigger Than Baseball'",
                f"Off the Field: {name} Dedicates Offday to {cause} Fundraiser",
            ]
            if personality == 'leader':
                templates.append(f"Captain {name} Leads {team} Community Day for {cause}")
            stories.append({
                'headline': random.choice(templates),
                'category': 'personal', 'team_id': p['team_id'], 'player_id': p['id'],
            })
        
        elif event_roll < 0.36:
            # HOBBIES / OFF-FIELD INTERESTS
            hobby = random.choice(_HOBBIES)
            templates = [
                f"Off the Clock: {name} Reveals Passion for {hobby.title()}",
                f"Did You Know? {team}'s {name} Is an Avid {hobby.title()} Enthusiast",
                f"{name}'s Secret Talent: The {team} Star Is Surprisingly Good at {hobby.title()}",
                f"Teammates Shocked to Learn {name} Spends Offdays {hobby.title() if hobby[-3:] == 'ing' else 'Doing ' + hobby.title()}",
            ]
            stories.append({
                'headline': random.choice(templates),
                'category': 'personal', 'team_id': p['team_id'], 'player_id': p['id'],
            })
        
        elif event_roll < 0.40:
            # BUSINESS VENTURES
            biz = random.choice(_BUSINESS_VENTURES)
            templates = [
                f"Entrepreneur: {name} Launches {biz.title()} Side Business",
                f"Off-Field Hustle: {team}'s {name} Opens {biz.title()} in {team.split()[-1]} Area",
                f"{name} Announces Plans for {biz.title()} — 'Life After Baseball Starts Now'",
                f"Business Minded: {name} Partners on New {biz.title()} Venture",
            ]
            stories.append({
                'headline': random.choice(templates),
                'category': 'personal', 'team_id': p['team_id'], 'player_id': p['id'],
            })
        
        elif event_roll < 0.43:
            # NEW PET
            pet = random.choice(_PET_TYPES)
            pet_name = random.choice(_PET_NAMES)
            templates = [
                f"New Teammate: {name} Adopts a {pet.title()} Named '{pet_name}'",
                f"{team}'s {name} Introduces New {pet.title()} '{pet_name}' on Social Media",
                f"Clubhouse Buzz: {name}'s New {pet.title()} '{pet_name}' Steals the Show",
            ]
            stories.append({
                'headline': random.choice(templates),
                'category': 'personal', 'team_id': p['team_id'], 'player_id': p['id'],
            })
    
    # Limit to 2 personal stories per cycle to not flood the feed
    if len(stories) > 2:
        stories = random.sample(stories, 2)
    
    return stories


# =========================================================================
# CLUBHOUSE CHEMISTRY HEADLINES
# =========================================================================

def _clubhouse_chemistry_headlines(conn, season_id, game_day):
    """Generate clubhouse chemistry stories based on team personality mix."""
    stories = []
    
    teams = conn.execute('''
        SELECT t.id, t.name, t.abbreviation
        FROM teams t
        ORDER BY RANDOM() LIMIT 6
    ''').fetchall()
    
    for team in teams:
        roster = conn.execute('''
            SELECT * FROM players WHERE team_id = ? AND is_active = 1 AND is_retired = 0
        ''', (team['id'],)).fetchall()
        
        if not roster:
            continue
        
        # Count personalities
        pers_counts = {}
        leaders = []
        hotheads = []
        for p in roster:
            pers = p.get('personality', 'normal') or 'normal'
            pers_counts[pers] = pers_counts.get(pers, 0) + 1
            if pers == 'leader':
                leaders.append(p)
            elif pers == 'hothead':
                hotheads.append(p)
        
        leader_count = len(leaders)
        hothead_count = len(hotheads)
        gritty_count = pers_counts.get('gritty', 0)
        cerebral_count = pers_counts.get('cerebral', 0)
        flashy_count = pers_counts.get('flashy', 0)
        team_name = team['name']
        
        # Check standings for context
        standings = conn.execute(
            'SELECT wins, losses FROM standings WHERE team_id = ? AND season_id = ?',
            (team['id'], season_id)
        ).fetchone()
        if standings and (standings['wins'] + standings['losses']) > 0:
            win_pct = standings['wins'] / (standings['wins'] + standings['losses'])
        else:
            win_pct = 0.5
        
        headline = None
        
        # GREAT CHEMISTRY — multiple leaders, winning team
        if leader_count >= 3 and win_pct > 0.520 and random.random() < 0.5:
            leader_names = [f"{l['first_name']} {l['last_name']}" for l in leaders[:2]]
            templates = [
                f"Brotherhood in {team_name} Clubhouse — {leader_names[0]} and {leader_names[1]} Set the Tone",
                f"Sources: {team_name} Clubhouse Chemistry 'Best in the League'",
                f"Winning Culture: {team_name} Veterans {leader_names[0]}, {leader_names[1]} Keep Locker Room Tight",
                f"Team-First Mentality Fueling {team_name}'s Success This Season",
                f"Report: {team_name} Players Rave About Clubhouse Culture — 'Like a Family'",
            ]
            headline = random.choice(templates)
        
        # GRITTY TEAM — blue collar vibe
        elif gritty_count >= 4 and random.random() < 0.35:
            templates = [
                f"Blue Collar Ballclub: {team_name}'s Gritty Roster Outworking the Competition",
                f"Hard Nosed: {team_name} Built on Effort and Toughness",
                f"No Days Off: {team_name}'s Work Ethic Drawing League Attention",
                f"Grind Mentality: Inside {team_name}'s 'Outwork Everyone' Clubhouse",
            ]
            headline = random.choice(templates)
        
        # CEREBRAL TEAM — smart baseball
        elif cerebral_count >= 3 and random.random() < 0.35:
            templates = [
                f"Baseball IQ: {team_name} Playing 'The Smartest Ball in the League'",
                f"Analytics Darlings: {team_name}'s Cerebral Roster Making All the Right Plays",
                f"Heady Ball: Inside {team_name}'s High-IQ Approach to the Game",
            ]
            headline = random.choice(templates)
        
        # HOTHEAD TROUBLE — clubhouse issues
        elif hothead_count >= 2 and random.random() < 0.5:
            hh_names = [f"{h['first_name']} {h['last_name']}" for h in hotheads[:2]]
            if win_pct < 0.450:
                templates = [
                    f"Trouble in {team_name} Clubhouse: Sources Report Tension Between Players",
                    f"Losing and Feuding: {team_name} Dealing with Internal Drama",
                    f"Report: {hh_names[0]} and {hh_names[1]} in Heated Exchange After Loss",
                    f"Clubhouse Rift: {team_name} Struggling On and Off the Field",
                    f"Sources: {team_name} Veterans Growing Frustrated with Team Direction",
                ]
            else:
                templates = [
                    f"Fire and Ice: {team_name}'s {hh_names[0]} Gets Fiery After Tough Loss",
                    f"Competitive Edge: {team_name}'s Intensity Sometimes Boils Over",
                    f"Heated Moment: {hh_names[0]} Lets Emotions Fly in {team_name} Dugout",
                ]
            headline = random.choice(templates)
        
        # FLASHY TEAM — style over substance?
        elif flashy_count >= 3 and random.random() < 0.35:
            if win_pct < 0.480:
                templates = [
                    f"All Sizzle? Critics Say {team_name} Need Less Flash, More Fundamentals",
                    f"Style Points Don't Win Games: {team_name}'s Flashy Roster Under Fire",
                ]
            else:
                templates = [
                    f"Showtime: {team_name}'s Flashy Roster Backing Up the Swagger with Wins",
                    f"Electric: {team_name}'s High-Energy Clubhouse Becoming Must-See Baseball",
                ]
            headline = random.choice(templates)
        
        # LEADER CALMS A LOSING TEAM
        elif leader_count >= 1 and win_pct < 0.420 and random.random() < 0.4:
            leader = leaders[0]
            ln = f"{leader['first_name']} {leader['last_name']}"
            templates = [
                f"Steady Hand: {ln} Keeping {team_name} Together Through Rough Stretch",
                f"Captain's Voice: {ln} Addresses {team_name} Clubhouse — 'We'll Fight Through This'",
                f"Rock: {ln}'s Leadership Holding Struggling {team_name} Together",
            ]
            headline = random.choice(templates)
        
        if headline:
            stories.append({
                'headline': headline,
                'category': 'chemistry', 'team_id': team['id'],
            })
    
    # Limit
    if len(stories) > 2:
        stories = random.sample(stories, 2)
    
    return stories


# =========================================================================
# PERSONALITY-DRIVEN DRAMA HEADLINES
# =========================================================================

def _personality_drama_headlines(conn, season_id, game_day):
    """Generate individual personality-driven stories (feuds, celebrations, quotes)."""
    stories = []
    
    season = conn.execute('SELECT year FROM seasons WHERE id = ?', (season_id,)).fetchone()
    year = season['year'] if season else 2025
    
    # Get players with interesting personalities
    players = conn.execute('''
        SELECT p.*, t.name as team_name, t.abbreviation as team_abbr
        FROM players p
        JOIN teams t ON p.team_id = t.id
        WHERE p.is_active = 1 AND p.is_retired = 0
        AND p.personality IN ('leader', 'hothead', 'flashy', 'clutch', 'gritty', 'cerebral')
        ORDER BY RANDOM() LIMIT 10
    ''').fetchall()
    
    for p in players:
        name = f"{p['first_name']} {p['last_name']}"
        team = p['team_name']
        personality = p['personality']
        ovr = p['overall']
        age = year - p['birth_year']
        
        roll = random.random()
        headline = None
        
        if personality == 'leader':
            if roll < 0.25:
                templates = [
                    f"Captain {name}: 'This Team Has What It Takes'",
                    f"{name} Gathers {team} Players for Team Dinner — 'Building Bonds'",
                    f"Mentor: Younger {team} Players Credit {name} with Their Development",
                    f"Locker Room Speech: {name} Fires Up {team} Before Big Series",
                    f"{name} Takes Rookie Under His Wing — 'That's What Leaders Do'",
                    f"Respected: {name} Voted Team Captain by {team} Teammates",
                ]
                headline = random.choice(templates)
        
        elif personality == 'hothead':
            if roll < 0.30:
                templates = [
                    f"Ejected! {name} Tossed After Arguing Strike Call",
                    f"{name} Slams Helmet in Dugout After Strikeout — Cameras Catch Everything",
                    f"Hot Head, Hot Bat? {name}'s Temper Fuels {team} Fire",
                    f"{name} Fined for Arguing with Umpire in Yesterday's Game",
                    f"Fiery: {name} Gets in Opposing Pitcher's Face After Inside Pitch",
                    f"Warning: {name} Received Formal Warning from League Office for Conduct",
                    f"{team} Manager on {name}: 'I Love His Passion, Not Always the Execution'",
                    f"Benches Clear After {name} Takes Exception to Pitch — Cooler Heads Prevail",
                ]
                headline = random.choice(templates)
        
        elif personality == 'flashy':
            if roll < 0.25:
                templates = [
                    f"Bat Flip King: {name}'s Latest Homer Celebration Goes Viral",
                    f"{name} Debuts Custom Cleats — {team} Clubhouse Reacts",
                    f"Show Stopper: {name}'s Pregame Outfit Turns Heads at {team} Ballpark",
                    f"{name} Challenges Teammate to Dance-Off in Clubhouse",
                    f"Brand Deal: {name} Signs Endorsement with Major Fashion Label",
                    f"Social Media Star: {name} Hits 1 Million Followers After Viral Moment",
                    f"{name}'s Walk-Up Song Selection Sparks Debate Among {team} Fans",
                ]
                headline = random.choice(templates)
        
        elif personality == 'clutch':
            if roll < 0.20:
                templates = [
                    f"Ice in His Veins: {name} Delivers Again in Pressure Spot for {team}",
                    f"Mr. October? {name}'s Late-Game Heroics Earning Him a New Nickname",
                    f"Clutch Gene: {name} Thrives When {team} Needs Him Most",
                    f"Big Moment Player: {name}'s Stats in High-Leverage Situations Are Remarkable",
                    f"When It Matters: {name} Has {team}'s Trust in Every Big Spot",
                ]
                headline = random.choice(templates)
        
        elif personality == 'gritty':
            if roll < 0.20:
                templates = [
                    f"Warrior: {name} Plays Through Pain for {team} — 'I'm Not Coming Out'",
                    f"Dirt Dog: {name}'s Hustle Play Fires Up {team} Dugout",
                    f"Tough as Nails: {name} Back in Lineup Day After Getting Hit by Pitch",
                    f"Grit Over Glamour: {name} Does the Little Things That Win Games for {team}",
                    f"Fan Favorite: {team} Faithful Love {name}'s Blue-Collar Approach",
                    f"All Out: {name} Dives Into Stands, Comes Up with the Catch",
                ]
                headline = random.choice(templates)
        
        elif personality == 'cerebral':
            if roll < 0.20:
                templates = [
                    f"Student of the Game: {name} Spends Hours Studying Film Before Every Series",
                    f"Baseball IQ Off the Charts: Coaches Say {name} Thinks 3 Pitches Ahead",
                    f"Professor: {team} Teammates Call {name} 'The Brain' for His Game Knowledge",
                    f"{name}'s Pre-Pitch Routine Has Become a Science — And It's Working",
                    f"Cerebral Approach: How {name} Adjusted His Game to Stay Elite at {age}",
                ]
                headline = random.choice(templates)
        
        if headline:
            stories.append({
                'headline': headline,
                'category': 'personality', 'team_id': p['team_id'], 'player_id': p['id'],
            })
    
    if len(stories) > 2:
        stories = random.sample(stories, 2)
    
    return stories


# =========================================================================
# CAREER LONGEVITY HEADLINES
# =========================================================================

def _career_longevity_headlines(conn, season_id, game_day):
    """Generate headlines for career milestones — years played, iron man status."""
    stories = []
    
    season = conn.execute('SELECT year FROM seasons WHERE id = ?', (season_id,)).fetchone()
    year = season['year'] if season else 2025
    
    # Find players with long careers
    veterans = conn.execute('''
        SELECT p.*, t.name as team_name, t.abbreviation as team_abbr
        FROM players p
        JOIN teams t ON p.team_id = t.id
        WHERE p.is_active = 1 AND p.is_retired = 0
    ''').fetchall()
    
    for p in veterans:
        name = f"{p['first_name']} {p['last_name']}"
        team = p['team_name']
        years_active = year - p['debut_season']
        age = year - p['birth_year']
        ovr = p['overall']
        
        headline = None
        
        # Major career length milestones
        if years_active == 20:
            templates = [
                f"TWO DECADES: {name} Enters {years_active}th Season — A True UBL Legend",
                f"Incredible: {name} Reaches 20 Years in Professional Baseball",
                f"Living Legend: {name}'s 20-Year Career Stands Alone in {team} History",
                f"Iron Man: {name} Begins His 20th Season, One of the Longest Careers in UBL History",
            ]
            headline = random.choice(templates)
        
        elif years_active == 15:
            templates = [
                f"15 Seasons and Counting: {name} Shows Remarkable Longevity for {team}",
                f"Veteran Presence: {name}'s 15-Year Career Anchors {team} Clubhouse",
                f"Still Going Strong: {name} Enters Year 15 at Age {age}",
            ]
            headline = random.choice(templates)
        
        elif years_active == 18:
            templates = [
                f"Chasing History: {name} in Year {years_active} — 20 Seasons in Sight",
                f"Ageless: {name}, {age}, Enters {years_active}th Professional Season",
            ]
            headline = random.choice(templates)
        
        elif years_active == 10 and random.random() < 0.5:
            templates = [
                f"Decade of Service: {name} Marks 10 Years in the UBL",
                f"10-Year Man: {team} Honor {name} for a Decade of Play",
            ]
            headline = random.choice(templates)
        
        # Old players still performing
        elif age >= 40 and ovr >= 55 and random.random() < 0.6:
            templates = [
                f"Defying Father Time: {name}, {age}, Still Contributing for {team}",
                f"Age Is Just a Number: {age}-Year-Old {name} Refuses to Slow Down",
                f"Ageless Wonder: {name} Proving {age} Is the New 30",
                f"Ancient by Baseball Standards, {name} ({age}) Keeps Producing for {team}",
            ]
            headline = random.choice(templates)
        
        elif age >= 38 and ovr >= 65 and random.random() < 0.4:
            templates = [
                f"Still Elite at {age}: {name} Defying Expectations for {team}",
                f"Wine Gets Better with Age — So Does {team}'s {name} ({age})",
                f"Remarkable: {name} Maintaining {ovr} OVR at Age {age}",
            ]
            headline = random.choice(templates)
        
        # Franchise player milestone (same team for 10+ years)
        elif (p.get('team_tenure', 0) or 0) == 10 and random.random() < 0.5:
            templates = [
                f"Franchise Icon: {name} Celebrates 10 Years with {team}",
                f"One Team, One Heart: {name}'s Decade of Loyalty to {team}",
                f"Mr. {team.split()[-1]}: {name} Marks 10 Seasons in Same Uniform",
            ]
            headline = random.choice(templates)
        
        elif (p.get('team_tenure', 0) or 0) == 15 and random.random() < 0.7:
            templates = [
                f"Lifer: {name} Begins 15th Year with {team} — A One-Team Legend",
                f"Forever {team.split()[-1]}: {name}'s 15-Year Tenure Is Historic",
            ]
            headline = random.choice(templates)
        
        if headline:
            stories.append({
                'headline': headline,
                'category': 'milestone', 'team_id': p['team_id'], 'player_id': p['id'],
            })
    
    if len(stories) > 2:
        stories = random.sample(stories, 2)
    
    return stories
