"""
UBL Stat Recorder
After a game simulation, saves all results to the database:
- Game record
- Individual game batting/pitching lines
- Season stat accumulations
- Standings updates
- News headlines
"""
import json
from models import get_db, update_standings_after_game
from sim_engine import generate_headline


def record_game(conn, season_id, schedule_id, home_team_id, away_team_id, 
                game_day, result, home_name, away_name, is_playoff=0):
    """
    Record a complete game into the database.
    
    Args:
        conn: database connection
        season_id: current season id
        schedule_id: schedule entry id
        home_team_id, away_team_id: team ids
        game_day: day number in season
        result: dict from simulate_game()
        home_name, away_name: team names for headlines
        is_playoff: 0 or 1
    
    Returns: game_id
    """
    home_won = result['home_score'] > result['away_score']
    
    # Generate headline
    headline = generate_headline(
        home_name, away_name,
        result['home_score'], result['away_score'],
        result['player_stats'], home_won
    )
    
    # Find W/L/S pitcher IDs
    wp_id = None
    lp_id = None
    sv_id = None
    for pid, ps in result['player_stats'].items():
        if ps.get('decision') == 'W': wp_id = pid
        elif ps.get('decision') == 'L': lp_id = pid
        elif ps.get('decision') == 'S': sv_id = pid
    
    # Compact play log for storage
    play_log_compact = [
        {'t': p['text'], 'i': p.get('inning', 0), 'h': p.get('half', ''),
         'e': p.get('event', ''), 'r': p.get('runs', 0),
         'bn': p.get('bn'), 'pn': p.get('pn'),
         'b1': p.get('b1'), 'b2': p.get('b2'), 'b3': p.get('b3')}
        for p in result.get('play_log', [])
    ]
    
    # Insert game record
    inning_scores_json = json.dumps(result.get('inning_scores', {}))
    conn.execute('''
        INSERT INTO games (season_id, game_day, home_team_id, away_team_id,
                          home_score, away_score, innings, is_complete,
                          winning_pitcher_id, losing_pitcher_id, save_pitcher_id,
                          play_by_play, headline, is_playoff, inning_scores)
        VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?)
    ''', (season_id, game_day, home_team_id, away_team_id,
          result['home_score'], result['away_score'], result['innings'],
          wp_id, lp_id, sv_id,
          json.dumps(play_log_compact), headline, is_playoff, inning_scores_json))
    
    game_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
    
    # Mark schedule entry as played
    if schedule_id:
        conn.execute('UPDATE schedule SET is_played = 1, game_id = ? WHERE id = ?',
                    (game_id, schedule_id))
    
    # Insert individual game batting stats
    for i, pid in enumerate(result.get('home_lineup', [])):
        ps = result['player_stats'].get(pid, {})
        if ps:
            _insert_game_batting(conn, game_id, pid, home_team_id, i+1, 
                               ps['player']['position'], ps)
    
    for i, pid in enumerate(result.get('away_lineup', [])):
        ps = result['player_stats'].get(pid, {})
        if ps:
            _insert_game_batting(conn, game_id, pid, away_team_id, i+1,
                               ps['player']['position'], ps)
    
    # Insert individual game pitching stats
    for pid in result.get('home_pitchers', []):
        ps = result['player_stats'].get(pid, {})
        if ps:
            _insert_game_pitching(conn, game_id, pid, home_team_id, ps)
    
    for pid in result.get('away_pitchers', []):
        ps = result['player_stats'].get(pid, {})
        if ps:
            _insert_game_pitching(conn, game_id, pid, away_team_id, ps)
    
    # Update season batting/pitching totals
    # First, detect advanced pitching events (CG, SHO, QS, NH, PG)
    _detect_advanced_pitching(result)
    
    for pid, ps in result['player_stats'].items():
        player = ps['player']
        team_id = player.get('team_id')
        if not team_id:
            continue
        
        _update_season_batting(conn, pid, season_id, team_id, ps)
        
        if ps['ip_outs'] > 0 or ps['is_starter']:
            _update_season_pitching(conn, pid, season_id, team_id, ps)
    
    # Update standings
    update_standings_after_game(conn, game_id)
    
    # === Notable game headlines (perfect games, no-hitters, milestones) ===
    try:
        for pid, ps in result['player_stats'].items():
            player = ps['player']
            name = f"{player['first_name']} {player['last_name']}"
            team_name = conn.execute('SELECT name FROM teams WHERE id=?', (player.get('team_id'),)).fetchone()
            tname = team_name['name'] if team_name else '?'
            
            # Perfect game
            if ps.get('is_perfect_game'):
                conn.execute('''INSERT INTO news (season_id, game_day, headline, category, related_player_id, related_game_id)
                    VALUES (?, ?, ?, 'highlight', ?, ?)''',
                    (season_id, game_day, f"⚡ PERFECT GAME! {name} ({tname}) throws a PERFECT GAME!", pid, game_id))
            elif ps.get('is_no_hitter'):
                conn.execute('''INSERT INTO news (season_id, game_day, headline, category, related_player_id, related_game_id)
                    VALUES (?, ?, ?, 'highlight', ?, ?)''',
                    (season_id, game_day, f"🔥 NO-HITTER! {name} ({tname}) no-hits the opposition!", pid, game_id))
            elif ps.get('is_shutout') and ps.get('is_complete_game'):
                conn.execute('''INSERT INTO news (season_id, game_day, headline, category, related_player_id, related_game_id)
                    VALUES (?, ?, ?, 'highlight', ?, ?)''',
                    (season_id, game_day, f"⭐ {name} ({tname}) hurls a complete game shutout!", pid, game_id))
            elif ps.get('is_complete_game') and not ps.get('is_shutout'):
                # CG with runs allowed — still newsworthy
                ip_outs = ps.get('cg_ip_outs', 27)
                ra = ps.get('cg_runs', 0)
                ip_str = f"{ip_outs // 3}.{ip_outs % 3}" if ip_outs % 3 else str(ip_outs // 3)
                conn.execute('''INSERT INTO news (season_id, game_day, headline, category, related_player_id, related_game_id)
                    VALUES (?, ?, ?, 'highlight', ?, ?)''',
                    (season_id, game_day, f"💪 {name} ({tname}) tosses a complete game — {ip_str} IP, {ra} runs", pid, game_id))
            elif ps.get('led_combined_shutout'):
                # Combined shutout — credit the starter who led it
                ip_outs = ps.get('ip_outs', 0)
                ip_str = f"{ip_outs // 3}.{ip_outs % 3}" if ip_outs % 3 else str(ip_outs // 3)
                conn.execute('''INSERT INTO news (season_id, game_day, headline, category, related_player_id, related_game_id)
                    VALUES (?, ?, ?, 'highlight', ?, ?)''',
                    (season_id, game_day, f"🛡️ {tname} pitching staff combines for a shutout — {name} leads with {ip_str} IP", pid, game_id))
            
            # Single-game milestones
            hr = ps.get('hr', 0)
            rbi = ps.get('rbi', 0)
            sb = ps.get('sb', 0)
            k = ps.get('k', 0)
            if hr >= 3:
                conn.execute('''INSERT INTO news (season_id, game_day, headline, category, related_player_id)
                    VALUES (?, ?, ?, 'highlight', ?)''',
                    (season_id, game_day, f"💣 {name} ({tname}) CRUSHES {hr} HOME RUNS in one game!", pid))
            if rbi >= 7:
                conn.execute('''INSERT INTO news (season_id, game_day, headline, category, related_player_id)
                    VALUES (?, ?, ?, 'highlight', ?)''',
                    (season_id, game_day, f"🔥 {name} ({tname}) drives in {rbi} runs in a monster game!", pid))
            if k >= 12:
                conn.execute('''INSERT INTO news (season_id, game_day, headline, category, related_player_id)
                    VALUES (?, ?, ?, 'highlight', ?)''',
                    (season_id, game_day, f"🌪️ {name} ({tname}) strikes out {k} batters — dominant!", pid))
        
        # Career milestone checks (check after updating season stats)
        _check_career_milestones(conn, season_id, game_day, result)
    except Exception:
        pass  # Don't let headlines crash game recording
    
    # Insert news headline
    conn.execute('''
        INSERT INTO news (season_id, game_day, headline, category, 
                         related_team_id, related_game_id)
        VALUES (?, ?, ?, 'game_recap', ?, ?)
    ''', (season_id, game_day, headline,
          home_team_id if home_won else away_team_id, game_id))
    
    return game_id


def _insert_game_batting(conn, game_id, player_id, team_id, order, position, stats):
    conn.execute('''
        INSERT INTO game_batting (game_id, player_id, team_id, batting_order, position,
            at_bats, runs, hits, doubles, triples, home_runs, rbi,
            walks, strikeouts, stolen_bases, caught_stealing, hit_by_pitch,
            sacrifice_flies, errors)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (game_id, player_id, team_id, order, position,
          stats.get('ab', 0), stats.get('r', 0), stats.get('h', 0),
          stats.get('2b', 0), stats.get('3b', 0), stats.get('hr', 0),
          stats.get('rbi', 0), stats.get('bb', 0), stats.get('so', 0),
          stats.get('sb', 0), stats.get('cs', 0), stats.get('hbp', 0),
          stats.get('sf', 0), stats.get('e', 0)))


def _insert_game_pitching(conn, game_id, player_id, team_id, stats):
    conn.execute('''
        INSERT INTO game_pitching (game_id, player_id, team_id, is_starter,
            innings_pitched_outs, hits_allowed, runs_allowed, earned_runs,
            walks, strikeouts, home_runs_allowed, hit_batters, pitches_thrown, decision)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (game_id, player_id, team_id, 1 if stats.get('is_starter') else 0,
          stats.get('ip_outs', 0), stats.get('ha', 0), stats.get('ra', 0),
          stats.get('er', 0), stats.get('bba', 0), stats.get('soa', 0),
          stats.get('hra', 0), stats.get('hbp_p', 0), stats.get('pitches', 0),
          stats.get('decision')))


def _update_season_batting(conn, player_id, season_id, team_id, stats):
    """Accumulate batting stats for the season."""
    # Ensure row exists
    conn.execute('''
        INSERT OR IGNORE INTO batting_stats (player_id, season_id, team_id)
        VALUES (?, ?, ?)
    ''', (player_id, season_id, team_id))
    
    conn.execute('''
        UPDATE batting_stats SET
            games = games + 1,
            at_bats = at_bats + ?,
            runs = runs + ?,
            hits = hits + ?,
            doubles = doubles + ?,
            triples = triples + ?,
            home_runs = home_runs + ?,
            rbi = rbi + ?,
            walks = walks + ?,
            strikeouts = strikeouts + ?,
            stolen_bases = stolen_bases + ?,
            caught_stealing = caught_stealing + ?,
            hit_by_pitch = hit_by_pitch + ?,
            sacrifice_flies = sacrifice_flies + ?,
            gidp = gidp + ?,
            plate_appearances = plate_appearances + ?,
            total_bases = total_bases + ?,
            errors = errors + ?
        WHERE player_id = ? AND season_id = ? AND team_id = ?
    ''', (
        stats.get('ab', 0), stats.get('r', 0), stats.get('h', 0),
        stats.get('2b', 0), stats.get('3b', 0), stats.get('hr', 0),
        stats.get('rbi', 0), stats.get('bb', 0), stats.get('so', 0),
        stats.get('sb', 0), stats.get('cs', 0), stats.get('hbp', 0),
        stats.get('sf', 0), stats.get('gidp', 0),
        stats.get('ab', 0) + stats.get('bb', 0) + stats.get('hbp', 0) + stats.get('sf', 0),
        stats.get('h', 0) + stats.get('2b', 0) + stats.get('3b', 0) * 2 + stats.get('hr', 0) * 3,
        stats.get('e', 0),
        player_id, season_id, team_id
    ))


def _update_season_pitching(conn, player_id, season_id, team_id, stats):
    """Accumulate pitching stats for the season."""
    conn.execute('''
        INSERT OR IGNORE INTO pitching_stats (player_id, season_id, team_id)
        VALUES (?, ?, ?)
    ''', (player_id, season_id, team_id))
    
    decision = stats.get('decision', '')
    wins = 1 if decision == 'W' else 0
    losses = 1 if decision == 'L' else 0
    saves = 1 if decision == 'S' else 0
    
    # Advanced pitching stats (detected in record_game, passed via stats dict)
    cg = 1 if stats.get('is_complete_game') else 0
    sho = 1 if stats.get('is_shutout') else 0
    qs = 1 if stats.get('is_quality_start') else 0
    nh = 1 if stats.get('is_no_hitter') else 0
    pg = 1 if stats.get('is_perfect_game') else 0
    
    conn.execute('''
        UPDATE pitching_stats SET
            games = games + 1,
            games_started = games_started + ?,
            wins = wins + ?,
            losses = losses + ?,
            saves = saves + ?,
            innings_pitched_outs = innings_pitched_outs + ?,
            hits_allowed = hits_allowed + ?,
            runs_allowed = runs_allowed + ?,
            earned_runs = earned_runs + ?,
            walks = walks + ?,
            strikeouts = strikeouts + ?,
            home_runs_allowed = home_runs_allowed + ?,
            hit_batters = hit_batters + ?,
            batters_faced = batters_faced + ?,
            complete_games = complete_games + ?,
            shutouts = shutouts + ?,
            quality_starts = quality_starts + ?,
            no_hitters = no_hitters + ?,
            perfect_games = perfect_games + ?
        WHERE player_id = ? AND season_id = ? AND team_id = ?
    ''', (
        1 if stats.get('is_starter') else 0,
        wins, losses, saves,
        stats.get('ip_outs', 0), stats.get('ha', 0), stats.get('ra', 0),
        stats.get('er', 0), stats.get('bba', 0), stats.get('soa', 0),
        stats.get('hra', 0), stats.get('hbp_p', 0),
        stats.get('ha', 0) + stats.get('bba', 0) + stats.get('soa', 0) + stats.get('hbp_p', 0),
        cg, sho, qs, nh, pg,
        player_id, season_id, team_id
    ))


def _detect_advanced_pitching(result):
    """Detect complete games, shutouts, quality starts, no-hitters, perfect games.
    
    Also detects combined shutouts (team shutout with multiple pitchers).
    
    Sets flags on each pitcher's stats dict within result['player_stats'].
    Must be called BEFORE _update_season_pitching accumulates stats.
    
    MLB rules:
      - Complete Game (CG): pitcher was the sole pitcher for their team
        Requires at least 24 outs (8 IP — handles away CG in walkoff losses)
      - Shutout (SHO): CG with 0 runs allowed AND team won
        (can't shut out a team that beat you)
      - No-Hitter (NH): CG with 0 hits allowed AND team won
      - Perfect Game (PG): CG with 0 hits, 0 walks, 0 HBP AND team won
      - Combined Shutout: multiple pitchers hold opponent to 0 runs AND team won
      - Quality Start (QS): starter pitched 6+ IP (18 outs) with <= 3 ER
    """
    player_stats = result.get('player_stats', {})
    home_score = result.get('home_score', 0)
    away_score = result.get('away_score', 0)
    
    for side in ['home', 'away']:
        pitchers = result.get(f'{side}_pitchers', [])
        if not pitchers:
            continue
        
        # Did this pitching staff's team win?
        team_won = (home_score > away_score) if side == 'home' else (away_score > home_score)
        
        starter_id = pitchers[0]
        starter_stats = player_stats.get(starter_id, {})
        
        if not starter_stats.get('is_starter'):
            continue
        
        # === COMPLETE GAME: starter was the ONLY pitcher used ===
        is_cg = len(pitchers) == 1
        
        if is_cg:
            ip_outs = starter_stats.get('ip_outs', 0)
            ha = starter_stats.get('ha', 0)
            ra = starter_stats.get('ra', 0)
            er = starter_stats.get('er', 0)
            bba = starter_stats.get('bba', 0)
            hbp = starter_stats.get('hbp_p', 0)
            
            # CG requires at least 24 outs (8 IP minimum — handles walkoff losses)
            # Normal 9-inning CG = 27 outs; away CG in walkoff loss = 24-26
            if ip_outs >= 24:
                starter_stats['is_complete_game'] = True
                starter_stats['cg_ip_outs'] = ip_outs
                starter_stats['cg_runs'] = ra
                
                # CG Shutout: 0 runs allowed AND team won
                # Note: no-hitters and perfect games ARE also shutouts
                if ra == 0 and team_won:
                    starter_stats['is_shutout'] = True
                
                # No-Hitter: 0 hits allowed AND team won
                if ha == 0 and team_won:
                    starter_stats['is_no_hitter'] = True
                    
                    # Perfect Game: 0 hits, 0 walks, 0 HBP AND team won
                    if bba == 0 and hbp == 0:
                        starter_stats['is_perfect_game'] = True
        
        # === COMBINED SHUTOUT: multiple pitchers hold opponent to 0 runs AND team won ===
        if len(pitchers) > 1 and team_won:
            total_ra = sum(player_stats.get(pid, {}).get('ra', 0) for pid in pitchers)
            if total_ra == 0:
                # It's a combined shutout — credit each pitcher with their contribution
                for pid in pitchers:
                    ps = player_stats.get(pid, {})
                    ps['is_combined_shutout'] = True
                    ps['combined_shutout_ip_outs'] = ps.get('ip_outs', 0)
                # Starter gets special flag for leading the combined shutout
                starter_stats['led_combined_shutout'] = True
        
        # === QUALITY START: 6+ IP (18 outs) with ≤ 3 ER ===
        ip_outs = starter_stats.get('ip_outs', 0)
        er = starter_stats.get('er', 0)
        if ip_outs >= 18 and er <= 3:
            starter_stats['is_quality_start'] = True


def sim_and_record_game(conn, season_id, schedule_entry):
    """Convenience: simulate a scheduled game and record all results."""
    from sim_engine import simulate_game
    
    home_id = schedule_entry['home_team_id']
    away_id = schedule_entry['away_team_id']
    game_day = schedule_entry['game_day']
    
    # Get rosters
    home_roster = conn.execute(
        "SELECT * FROM players WHERE team_id=? AND is_active=1 AND is_retired=0 AND roster_status='active'", (home_id,)
    ).fetchall()
    away_roster = conn.execute(
        "SELECT * FROM players WHERE team_id=? AND is_active=1 AND is_retired=0 AND roster_status='active'", (away_id,)
    ).fetchall()
    
    home_name = conn.execute('SELECT name FROM teams WHERE id=?', (home_id,)).fetchone()['name']
    away_name = conn.execute('SELECT name FROM teams WHERE id=?', (away_id,)).fetchone()['name']
    
    # Query pitcher season usage for realistic workload caps
    pitcher_usage = {}
    all_pitchers = [dict(r) for r in home_roster + away_roster 
                    if r['position'] in ('SP', 'RP', 'CL')]
    if all_pitchers:
        pids = [p['id'] for p in all_pitchers]
        placeholders = ','.join('?' * len(pids))
        usage_rows = conn.execute(
            f'''SELECT player_id, games, games_started, innings_pitched_outs 
                FROM pitching_stats WHERE player_id IN ({placeholders}) AND season_id=?''',
            pids + [season_id]
        ).fetchall()
        for row in usage_rows:
            pitcher_usage[row['player_id']] = {
                'games': row['games'],
                'games_started': row['games_started'],
                'ip_outs': row['innings_pitched_outs'],
            }
    
    # Simulate with usage data
    result = simulate_game([dict(r) for r in home_roster], [dict(r) for r in away_roster], 
                           quick=True, game_day=game_day, pitcher_usage=pitcher_usage)
    
    # Record
    game_id = record_game(
        conn, season_id, schedule_entry['id'],
        home_id, away_id, game_day, result,
        home_name, away_name
    )
    
    return game_id, result


def sim_and_record_game_with_pbp(conn, season_id, schedule_entry):
    """Same as above but keeps full play-by-play."""
    from sim_engine import simulate_game
    
    home_id = schedule_entry['home_team_id']
    away_id = schedule_entry['away_team_id']
    game_day = schedule_entry['game_day']
    
    home_roster = conn.execute(
        "SELECT * FROM players WHERE team_id=? AND is_active=1 AND is_retired=0 AND roster_status='active'", (home_id,)
    ).fetchall()
    away_roster = conn.execute(
        "SELECT * FROM players WHERE team_id=? AND is_active=1 AND is_retired=0 AND roster_status='active'", (away_id,)
    ).fetchall()
    
    home_name = conn.execute('SELECT name FROM teams WHERE id=?', (home_id,)).fetchone()['name']
    away_name = conn.execute('SELECT name FROM teams WHERE id=?', (away_id,)).fetchone()['name']
    
    # Query pitcher season usage for realistic workload caps
    pitcher_usage = {}
    all_pitchers = [dict(r) for r in home_roster + away_roster 
                    if r['position'] in ('SP', 'RP', 'CL')]
    if all_pitchers:
        pids = [p['id'] for p in all_pitchers]
        placeholders = ','.join('?' * len(pids))
        usage_rows = conn.execute(
            f'''SELECT player_id, games, games_started, innings_pitched_outs 
                FROM pitching_stats WHERE player_id IN ({placeholders}) AND season_id=?''',
            pids + [season_id]
        ).fetchall()
        for row in usage_rows:
            pitcher_usage[row['player_id']] = {
                'games': row['games'],
                'games_started': row['games_started'],
                'ip_outs': row['innings_pitched_outs'],
            }
    
    result = simulate_game([dict(r) for r in home_roster], [dict(r) for r in away_roster], 
                           quick=False, game_day=game_day, pitcher_usage=pitcher_usage)
    
    game_id = record_game(
        conn, season_id, schedule_entry['id'],
        home_id, away_id, game_day, result,
        home_name, away_name
    )
    
    return game_id, result


# =========================================================================
# CAREER MILESTONE CHECKS
# =========================================================================

BATTING_MILESTONES = {
    'home_runs': [100, 200, 300, 400, 500, 600, 700],
    'hits': [500, 1000, 1500, 2000, 2500, 3000],
    'rbi': [500, 1000, 1500, 2000],
    'runs': [500, 1000, 1500, 2000],
    'stolen_bases': [100, 200, 300, 400, 500],
}

PITCHING_MILESTONES = {
    'wins': [50, 100, 150, 200, 250, 300],
    'strikeouts': [500, 1000, 1500, 2000, 2500, 3000],
    'saves': [50, 100, 150, 200, 250, 300],
}

def _check_career_milestones(conn, season_id, game_day, result):
    """Check if any player hit a career milestone this game."""
    import random
    
    for pid, ps in result['player_stats'].items():
        player = ps['player']
        name = f"{player['first_name']} {player['last_name']}"
        tid = player.get('team_id')
        if not tid:
            continue
        team_name = conn.execute('SELECT name FROM teams WHERE id=?', (tid,)).fetchone()
        tname = team_name['name'] if team_name else '?'
        
        # Get career batting totals
        career_bat = conn.execute('''
            SELECT SUM(home_runs) as hr, SUM(hits) as h, SUM(rbi) as rbi, 
                   SUM(runs) as r, SUM(stolen_bases) as sb
            FROM batting_stats WHERE player_id = ?
        ''', (pid,)).fetchone()
        
        if career_bat and career_bat['hr']:
            for stat, thresholds in BATTING_MILESTONES.items():
                col_map = {'home_runs': 'hr', 'hits': 'h', 'rbi': 'rbi', 'runs': 'r', 'stolen_bases': 'sb'}
                val = career_bat[col_map[stat]] or 0
                game_val = ps.get(col_map.get(stat, stat), 0)
                if game_val <= 0:
                    continue
                for t in thresholds:
                    # Hit the milestone this game (was below, now at or above)
                    if val >= t and (val - game_val) < t:
                        stat_name = stat.replace('_', ' ').title()
                        headlines = [
                            f"🎉 MILESTONE! {name} ({tname}) reaches {t} career {stat_name}!",
                            f"🏅 {name} joins the {t} {stat_name} club!",
                            f"📊 History made: {name} ({tname}) hits {t} career {stat_name}!",
                        ]
                        conn.execute('''INSERT INTO news (season_id, game_day, headline, category, related_player_id)
                            VALUES (?, ?, ?, 'milestone', ?)''',
                            (season_id, game_day, random.choice(headlines), pid))
                        break
        
        # Career pitching milestones
        career_pit = conn.execute('''
            SELECT SUM(wins) as w, SUM(strikeouts) as k, SUM(saves) as sv
            FROM pitching_stats WHERE player_id = ?
        ''', (pid,)).fetchone()
        
        if career_pit and (career_pit['w'] or career_pit['k']):
            game_w = 1 if ps.get('decision') == 'W' else 0
            game_k = ps.get('soa', 0)
            game_sv = 1 if ps.get('decision') == 'S' else 0
            
            for stat, thresholds in PITCHING_MILESTONES.items():
                col_map = {'wins': 'w', 'strikeouts': 'k', 'saves': 'sv'}
                val = career_pit[col_map[stat]] or 0
                gv = {'wins': game_w, 'strikeouts': game_k, 'saves': game_sv}[stat]
                if gv <= 0:
                    continue
                for t in thresholds:
                    if val >= t and (val - gv) < t:
                        stat_name = stat.title()
                        conn.execute('''INSERT INTO news (season_id, game_day, headline, category, related_player_id)
                            VALUES (?, ?, ?, 'milestone', ?)''',
                            (season_id, game_day, f"🎉 MILESTONE! {name} ({tname}) reaches {t} career {stat_name}!", pid))
                        break
