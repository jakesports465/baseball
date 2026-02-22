"""
UBL Leaderboards
- Current season leaders
- All-time single-season records
- Career leaders (accumulated across all seasons)
- Team leaders (per-team for current season)
"""
from models import format_ip

# =========================================================================
# STAT DEFINITIONS (reusable across all queries)
# =========================================================================

BATTING_CATS = [
    ('avg', 'CAST(b.hits AS FLOAT)/CASE WHEN b.at_bats>0 THEN b.at_bats ELSE 1 END', 'AVG', 100, 'avg', 'DESC'),
    ('hr', 'b.home_runs', 'HR', 0, 'int', 'DESC'),
    ('rbi', 'b.rbi', 'RBI', 0, 'int', 'DESC'),
    ('hits', 'b.hits', 'H', 0, 'int', 'DESC'),
    ('runs', 'b.runs', 'R', 0, 'int', 'DESC'),
    ('sb', 'b.stolen_bases', 'SB', 0, 'int', 'DESC'),
    ('obp', '(b.hits+b.walks+b.hit_by_pitch)*1.0/CASE WHEN (b.at_bats+b.walks+b.hit_by_pitch+b.sacrifice_flies)>0 THEN (b.at_bats+b.walks+b.hit_by_pitch+b.sacrifice_flies) ELSE 1 END', 'OBP', 100, 'avg', 'DESC'),
    ('slg', '(b.total_bases)*1.0/CASE WHEN b.at_bats>0 THEN b.at_bats ELSE 1 END', 'SLG', 100, 'avg', 'DESC'),
    ('doubles', 'b.doubles', '2B', 0, 'int', 'DESC'),
    ('triples', 'b.triples', '3B', 0, 'int', 'DESC'),
    ('bb', 'b.walks', 'BB', 0, 'int', 'DESC'),
    ('tb', 'b.total_bases', 'TB', 0, 'int', 'DESC'),
]

PITCHING_CATS = [
    ('era', 'CASE WHEN ps.innings_pitched_outs>0 THEN (ps.earned_runs*27.0)/ps.innings_pitched_outs ELSE 99 END', 'ERA', 50, 'era', 'ASC'),
    ('wins', 'ps.wins', 'W', 0, 'int', 'DESC'),
    ('so', 'ps.strikeouts', 'K', 0, 'int', 'DESC'),
    ('saves', 'ps.saves', 'SV', 0, 'int', 'DESC'),
    ('no_hitters', 'ps.no_hitters', 'NH', 0, 'int', 'DESC'),
    ('perfect_games', 'ps.perfect_games', 'PG', 0, 'int', 'DESC'),
    ('whip', 'CASE WHEN ps.innings_pitched_outs>0 THEN (ps.walks+ps.hits_allowed)*3.0/ps.innings_pitched_outs ELSE 99 END', 'WHIP', 50, 'era', 'ASC'),
    ('ip', 'ps.innings_pitched_outs', 'IP', 0, 'ip', 'DESC'),
    ('cg', 'ps.complete_games', 'CG', 0, 'int', 'DESC'),
    ('sho', 'ps.shutouts', 'SHO', 0, 'int', 'DESC'),
]

# Shorter lists for team pages and compact displays
BATTING_CATS_SHORT = [c for c in BATTING_CATS if c[0] in ('avg', 'hr', 'rbi', 'hits', 'runs', 'sb')]
PITCHING_CATS_SHORT = [c for c in PITCHING_CATS if c[0] in ('era', 'wins', 'so', 'saves')]


# =========================================================================
# CURRENT SEASON LEADERS
# =========================================================================

def get_season_batting_leaders(conn, season_id, cats=None, limit=15, team_id=None):
    """Get batting leaders for a specific season."""
    if cats is None:
        cats = BATTING_CATS
    
    leaders = {}
    team_filter = f'AND b.team_id = {team_id}' if team_id else ''
    
    for stat_name, col, label, min_qual, fmt, order in cats:
        qual = f'AND b.at_bats >= {min_qual}' if min_qual else ''
        rows = conn.execute(f'''
            SELECT p.id, p.first_name, p.last_name, p.position, t.abbreviation, t.name as team_name,
                   b.games, b.at_bats, b.hits, b.home_runs, b.rbi, b.runs, b.walks, b.stolen_bases,
                   b.strikeouts, b.total_bases, b.doubles, b.triples,
                   ({col}) as stat_val
            FROM batting_stats b
            JOIN players p ON b.player_id = p.id
            JOIN teams t ON b.team_id = t.id
            WHERE b.season_id = ? AND b.games > 0 {qual} {team_filter}
            ORDER BY stat_val {order} LIMIT ?
        ''', (season_id, limit)).fetchall()
        leaders[stat_name] = {'label': label, 'rows': rows, 'fmt': fmt}
    
    return leaders


def get_season_pitching_leaders(conn, season_id, cats=None, limit=15, team_id=None):
    """Get pitching leaders for a specific season."""
    if cats is None:
        cats = PITCHING_CATS
    
    leaders = {}
    team_filter = f'AND ps.team_id = {team_id}' if team_id else ''
    
    for stat_name, col, label, min_qual, fmt, order in cats:
        qual = f'AND ps.innings_pitched_outs >= {min_qual}' if min_qual else ''
        rows = conn.execute(f'''
            SELECT p.id, p.first_name, p.last_name, p.position, t.abbreviation, t.name as team_name,
                   ps.wins, ps.losses, ps.saves, ps.earned_runs, ps.innings_pitched_outs,
                   ps.strikeouts, ps.walks, ps.hits_allowed, ps.games, ps.games_started,
                   ({col}) as stat_val
            FROM pitching_stats ps
            JOIN players p ON ps.player_id = p.id
            JOIN teams t ON ps.team_id = t.id
            WHERE ps.season_id = ? AND ps.games > 0 {qual} {team_filter}
            ORDER BY stat_val {order} LIMIT ?
        ''', (season_id, limit)).fetchall()
        leaders[stat_name] = {'label': label, 'rows': rows, 'fmt': fmt}
    
    return leaders


# =========================================================================
# ALL-TIME SINGLE SEASON RECORDS
# =========================================================================

def get_alltime_season_batting(conn, cats=None, limit=10):
    """Get the best single-season batting performances of all time."""
    if cats is None:
        cats = BATTING_CATS
    
    leaders = {}
    for stat_name, col, label, min_qual, fmt, order in cats:
        qual = f'AND b.at_bats >= {min_qual}' if min_qual else ''
        rows = conn.execute(f'''
            SELECT p.id, p.first_name, p.last_name, p.position, t.abbreviation, t.name as team_name,
                   s.year, b.games, b.at_bats, b.hits, b.home_runs, b.rbi, b.runs,
                   b.walks, b.stolen_bases, b.total_bases, b.doubles, b.triples,
                   ({col}) as stat_val
            FROM batting_stats b
            JOIN players p ON b.player_id = p.id
            JOIN teams t ON b.team_id = t.id
            JOIN seasons s ON b.season_id = s.id
            WHERE b.games > 0 {qual}
            ORDER BY stat_val {order} LIMIT ?
        ''', (limit,)).fetchall()
        leaders[stat_name] = {'label': label, 'rows': rows, 'fmt': fmt}
    
    return leaders


def get_alltime_season_pitching(conn, cats=None, limit=10):
    """Get the best single-season pitching performances of all time."""
    if cats is None:
        cats = PITCHING_CATS
    
    leaders = {}
    for stat_name, col, label, min_qual, fmt, order in cats:
        qual = f'AND ps.innings_pitched_outs >= {min_qual}' if min_qual else ''
        rows = conn.execute(f'''
            SELECT p.id, p.first_name, p.last_name, p.position, t.abbreviation, t.name as team_name,
                   s.year, ps.wins, ps.losses, ps.saves, ps.earned_runs, ps.innings_pitched_outs,
                   ps.strikeouts, ps.walks, ps.hits_allowed, ps.games, ps.games_started,
                   ({col}) as stat_val
            FROM pitching_stats ps
            JOIN players p ON ps.player_id = p.id
            JOIN teams t ON ps.team_id = t.id
            JOIN seasons s ON ps.season_id = s.id
            WHERE ps.games > 0 {qual}
            ORDER BY stat_val {order} LIMIT ?
        ''', (limit,)).fetchall()
        leaders[stat_name] = {'label': label, 'rows': rows, 'fmt': fmt}
    
    return leaders


# =========================================================================
# CAREER LEADERS (all-time accumulated)
# =========================================================================

CAREER_BATTING_CATS = [
    ('hits', 'SUM(b.hits)', 'H', 'int', 'DESC'),
    ('hr', 'SUM(b.home_runs)', 'HR', 'int', 'DESC'),
    ('rbi', 'SUM(b.rbi)', 'RBI', 'int', 'DESC'),
    ('runs', 'SUM(b.runs)', 'R', 'int', 'DESC'),
    ('avg', 'CAST(SUM(b.hits) AS FLOAT)/CASE WHEN SUM(b.at_bats)>0 THEN SUM(b.at_bats) ELSE 1 END', 'AVG', 'avg', 'DESC'),
    ('sb', 'SUM(b.stolen_bases)', 'SB', 'int', 'DESC'),
    ('tb', 'SUM(b.total_bases)', 'TB', 'int', 'DESC'),
    ('doubles', 'SUM(b.doubles)', '2B', 'int', 'DESC'),
    ('bb', 'SUM(b.walks)', 'BB', 'int', 'DESC'),
    ('games', 'SUM(b.games)', 'G', 'int', 'DESC'),
]

CAREER_PITCHING_CATS = [
    ('wins', 'SUM(ps.wins)', 'W', 'int', 'DESC'),
    ('so', 'SUM(ps.strikeouts)', 'K', 'int', 'DESC'),
    ('saves', 'SUM(ps.saves)', 'SV', 'int', 'DESC'),
    ('no_hitters', 'SUM(ps.no_hitters)', 'NH', 'int', 'DESC'),
    ('perfect_games', 'SUM(ps.perfect_games)', 'PG', 'int', 'DESC'),
    ('era', 'CASE WHEN SUM(ps.innings_pitched_outs)>0 THEN (SUM(ps.earned_runs)*27.0)/SUM(ps.innings_pitched_outs) ELSE 99 END', 'ERA', 'era', 'ASC'),
    ('whip', 'CASE WHEN SUM(ps.innings_pitched_outs)>0 THEN (SUM(ps.walks)+SUM(ps.hits_allowed))*3.0/SUM(ps.innings_pitched_outs) ELSE 99 END', 'WHIP', 'era', 'ASC'),
    ('ip', 'SUM(ps.innings_pitched_outs)', 'IP', 'ip', 'DESC'),
    ('games', 'SUM(ps.games)', 'G', 'int', 'DESC'),
    ('cg', 'SUM(ps.complete_games)', 'CG', 'int', 'DESC'),
    ('sho', 'SUM(ps.shutouts)', 'SHO', 'int', 'DESC'),
]


def get_career_batting_leaders(conn, limit=15):
    """Get all-time career batting leaders."""
    leaders = {}
    for stat_name, col, label, fmt, order in CAREER_BATTING_CATS:
        min_ab = 'HAVING SUM(b.at_bats) >= 500' if stat_name == 'avg' else ''
        rows = conn.execute(f'''
            SELECT p.id, p.first_name, p.last_name, p.position, p.is_retired,
                   COALESCE(t.abbreviation, '—') as abbreviation,
                   COUNT(DISTINCT b.season_id) as seasons,
                   SUM(b.games) as total_games, SUM(b.at_bats) as total_ab,
                   SUM(b.hits) as total_hits, SUM(b.home_runs) as total_hr,
                   ({col}) as stat_val
            FROM batting_stats b
            JOIN players p ON b.player_id = p.id
            LEFT JOIN teams t ON p.team_id = t.id
            WHERE b.games > 0
            GROUP BY p.id
            {min_ab}
            ORDER BY stat_val {order} LIMIT ?
        ''', (limit,)).fetchall()
        leaders[stat_name] = {'label': label, 'rows': rows, 'fmt': fmt}
    
    return leaders


def get_career_pitching_leaders(conn, limit=15):
    """Get all-time career pitching leaders."""
    leaders = {}
    for stat_name, col, label, fmt, order in CAREER_PITCHING_CATS:
        min_ip = 'HAVING SUM(ps.innings_pitched_outs) >= 300' if stat_name in ('era', 'whip') else ''
        rows = conn.execute(f'''
            SELECT p.id, p.first_name, p.last_name, p.position, p.is_retired,
                   COALESCE(t.abbreviation, '—') as abbreviation,
                   COUNT(DISTINCT ps.season_id) as seasons,
                   SUM(ps.games) as total_games,
                   SUM(ps.wins) as total_wins, SUM(ps.losses) as total_losses,
                   SUM(ps.strikeouts) as total_so, SUM(ps.saves) as total_sv,
                   ({col}) as stat_val
            FROM pitching_stats ps
            JOIN players p ON ps.player_id = p.id
            LEFT JOIN teams t ON p.team_id = t.id
            WHERE ps.games > 0
            GROUP BY p.id
            {min_ip}
            ORDER BY stat_val {order} LIMIT ?
        ''', (limit,)).fetchall()
        leaders[stat_name] = {'label': label, 'rows': rows, 'fmt': fmt}
    
    return leaders


# =========================================================================
# FRANCHISE RECORDS (best single-season per team)
# =========================================================================

def get_franchise_batting_records(conn, team_id, limit=5):
    """Get best single-season batting performances for a specific team."""
    leaders = {}
    for stat_name, col, label, min_qual, fmt, order in BATTING_CATS:
        qual = f'AND b.at_bats >= {min_qual}' if min_qual else ''
        rows = conn.execute(f'''
            SELECT p.id, p.first_name, p.last_name, p.position,
                   t.abbreviation, t.name as team_name, s.year,
                   b.games, b.at_bats, b.hits, b.home_runs, b.rbi, b.runs,
                   b.walks, b.stolen_bases, b.total_bases, b.doubles, b.triples,
                   ({col}) as stat_val
            FROM batting_stats b
            JOIN players p ON b.player_id = p.id
            JOIN teams t ON b.team_id = t.id
            JOIN seasons s ON b.season_id = s.id
            WHERE b.team_id = ? AND b.games > 0 {qual}
            ORDER BY stat_val {order} LIMIT ?
        ''', (team_id, limit)).fetchall()
        leaders[stat_name] = {'label': label, 'rows': rows, 'fmt': fmt}
    return leaders


def get_franchise_pitching_records(conn, team_id, limit=5):
    """Get best single-season pitching performances for a specific team."""
    leaders = {}
    for stat_name, col, label, min_qual, fmt, order in PITCHING_CATS:
        qual = f'AND ps.innings_pitched_outs >= {min_qual}' if min_qual else ''
        rows = conn.execute(f'''
            SELECT p.id, p.first_name, p.last_name, p.position,
                   t.abbreviation, t.name as team_name, s.year,
                   ps.wins, ps.losses, ps.saves, ps.earned_runs, ps.innings_pitched_outs,
                   ps.strikeouts, ps.walks, ps.hits_allowed, ps.games, ps.games_started,
                   ({col}) as stat_val
            FROM pitching_stats ps
            JOIN players p ON ps.player_id = p.id
            JOIN teams t ON ps.team_id = t.id
            JOIN seasons s ON ps.season_id = s.id
            WHERE ps.team_id = ? AND ps.games > 0 {qual}
            ORDER BY stat_val {order} LIMIT ?
        ''', (team_id, limit)).fetchall()
        leaders[stat_name] = {'label': label, 'rows': rows, 'fmt': fmt}
    return leaders


# =========================================================================
# LEAGUE-WIDE RECORDS SUMMARY (for dedicated records page)
# =========================================================================

RECORDS_BATTING_CATS = [
    ('avg', 'CAST(b.hits AS FLOAT)/CASE WHEN b.at_bats>0 THEN b.at_bats ELSE 1 END', 'Highest AVG', 100, 'avg', 'DESC'),
    ('hr', 'b.home_runs', 'Most HR', 0, 'int', 'DESC'),
    ('rbi', 'b.rbi', 'Most RBI', 0, 'int', 'DESC'),
    ('hits', 'b.hits', 'Most Hits', 0, 'int', 'DESC'),
    ('runs', 'b.runs', 'Most Runs', 0, 'int', 'DESC'),
    ('sb', 'b.stolen_bases', 'Most SB', 0, 'int', 'DESC'),
    ('obp', '(b.hits+b.walks+b.hit_by_pitch)*1.0/CASE WHEN (b.at_bats+b.walks+b.hit_by_pitch+b.sacrifice_flies)>0 THEN (b.at_bats+b.walks+b.hit_by_pitch+b.sacrifice_flies) ELSE 1 END', 'Highest OBP', 100, 'avg', 'DESC'),
    ('slg', '(b.total_bases)*1.0/CASE WHEN b.at_bats>0 THEN b.at_bats ELSE 1 END', 'Highest SLG', 100, 'avg', 'DESC'),
    ('doubles', 'b.doubles', 'Most 2B', 0, 'int', 'DESC'),
    ('triples', 'b.triples', 'Most 3B', 0, 'int', 'DESC'),
    ('bb', 'b.walks', 'Most BB', 0, 'int', 'DESC'),
    ('tb', 'b.total_bases', 'Most TB', 0, 'int', 'DESC'),
    ('k_bat', 'b.strikeouts', 'Most K (batter)', 0, 'int', 'DESC'),
]

RECORDS_PITCHING_CATS = [
    ('era', 'CASE WHEN ps.innings_pitched_outs>0 THEN (ps.earned_runs*27.0)/ps.innings_pitched_outs ELSE 99 END', 'Lowest ERA', 50, 'era', 'ASC'),
    ('wins', 'ps.wins', 'Most Wins', 0, 'int', 'DESC'),
    ('so', 'ps.strikeouts', 'Most K', 0, 'int', 'DESC'),
    ('saves', 'ps.saves', 'Most Saves', 0, 'int', 'DESC'),
    ('no_hitters', 'ps.no_hitters', 'No-Hitters', 0, 'int', 'DESC'),
    ('perfect_games', 'ps.perfect_games', 'Perfect Games', 0, 'int', 'DESC'),
    ('whip', 'CASE WHEN ps.innings_pitched_outs>0 THEN (ps.walks+ps.hits_allowed)*3.0/ps.innings_pitched_outs ELSE 99 END', 'Lowest WHIP', 50, 'era', 'ASC'),
    ('ip', 'ps.innings_pitched_outs', 'Most IP', 0, 'ip', 'DESC'),
    ('cg', 'ps.complete_games', 'Most CG', 0, 'int', 'DESC'),
    ('shutouts', 'ps.shutouts', 'Most SHO', 0, 'int', 'DESC'),
    ('qs', 'ps.quality_starts', 'Most QS', 0, 'int', 'DESC'),
]

RECORDS_TEAM_CATS = [
    ('wins', 'wins', 'Most Wins', 'DESC'),
    ('losses', 'losses', 'Most Losses', 'DESC'),
    ('rs', 'runs_scored', 'Most Runs Scored', 'DESC'),
    ('ra', 'runs_allowed', 'Fewest Runs Allowed', 'ASC'),
    ('ra_most', 'runs_allowed', 'Most Runs Allowed', 'DESC'),
]


def get_all_single_season_records(conn, limit=5):
    """Get ALL-TIME single-season records across all categories. Returns top N per cat."""
    batting = {}
    for stat_name, col, label, min_qual, fmt, order in RECORDS_BATTING_CATS:
        qual = f'AND b.at_bats >= {min_qual}' if min_qual else ''
        rows = conn.execute(f'''
            SELECT p.id, p.first_name, p.last_name, p.position,
                   t.abbreviation, t.name as team_name, t.primary_color, s.year,
                   b.games, b.at_bats, b.hits, b.home_runs, b.rbi, b.runs,
                   b.walks, b.stolen_bases, b.total_bases, b.doubles, b.triples,
                   b.strikeouts,
                   ({col}) as stat_val
            FROM batting_stats b
            JOIN players p ON b.player_id = p.id
            JOIN teams t ON b.team_id = t.id
            JOIN seasons s ON b.season_id = s.id
            WHERE b.games > 0 {qual}
            ORDER BY stat_val {order} LIMIT ?
        ''', (limit,)).fetchall()
        batting[stat_name] = {'label': label, 'rows': rows, 'fmt': fmt}
    
    pitching = {}
    for stat_name, col, label, min_qual, fmt, order in RECORDS_PITCHING_CATS:
        qual = f'AND ps.innings_pitched_outs >= {min_qual}' if min_qual else ''
        rows = conn.execute(f'''
            SELECT p.id, p.first_name, p.last_name, p.position,
                   t.abbreviation, t.name as team_name, t.primary_color, s.year,
                   ps.wins, ps.losses, ps.saves, ps.earned_runs, ps.innings_pitched_outs,
                   ps.strikeouts, ps.walks, ps.hits_allowed, ps.games, ps.games_started,
                   ps.complete_games, ps.shutouts, ps.quality_starts, ps.no_hitters, ps.perfect_games,
                   ({col}) as stat_val
            FROM pitching_stats ps
            JOIN players p ON ps.player_id = p.id
            JOIN teams t ON ps.team_id = t.id
            JOIN seasons s ON ps.season_id = s.id
            WHERE ps.games > 0 {qual}
            ORDER BY stat_val {order} LIMIT ?
        ''', (limit,)).fetchall()
        pitching[stat_name] = {'label': label, 'rows': rows, 'fmt': fmt}
    
    return batting, pitching


def get_team_season_records(conn, limit=5):
    """Get best/worst team season records across all time."""
    records = {}
    for stat_name, col, label, order in RECORDS_TEAM_CATS:
        rows = conn.execute(f'''
            SELECT s.wins, s.losses, s.runs_scored, s.runs_allowed,
                   t.id as team_id, t.name as team_name, t.abbreviation, t.primary_color,
                   se.year,
                   CASE WHEN (s.wins + s.losses) > 0 
                        THEN CAST(s.wins AS FLOAT) / (s.wins + s.losses) ELSE 0 END as win_pct
            FROM standings s
            JOIN teams t ON s.team_id = t.id
            JOIN seasons se ON s.season_id = se.id
            WHERE (s.wins + s.losses) >= 100
            ORDER BY s.{col} {order} LIMIT ?
        ''', (limit,)).fetchall()
        records[stat_name] = {'label': label, 'rows': rows}
    
    # Best win pct
    rows = conn.execute('''
        SELECT s.wins, s.losses, s.runs_scored, s.runs_allowed,
               t.id as team_id, t.name as team_name, t.abbreviation, t.primary_color,
               se.year,
               CAST(s.wins AS FLOAT) / (s.wins + s.losses) as win_pct
        FROM standings s
        JOIN teams t ON s.team_id = t.id
        JOIN seasons se ON s.season_id = se.id
        WHERE (s.wins + s.losses) >= 100
        ORDER BY win_pct DESC LIMIT ?
    ''', (limit,)).fetchall()
    records['best_pct'] = {'label': 'Best Win %', 'rows': rows}
    
    # Worst win pct
    rows2 = conn.execute('''
        SELECT s.wins, s.losses, s.runs_scored, s.runs_allowed,
               t.id as team_id, t.name as team_name, t.abbreviation, t.primary_color,
               se.year,
               CAST(s.wins AS FLOAT) / (s.wins + s.losses) as win_pct
        FROM standings s
        JOIN teams t ON s.team_id = t.id
        JOIN seasons se ON s.season_id = se.id
        WHERE (s.wins + s.losses) >= 100
        ORDER BY win_pct ASC LIMIT ?
    ''', (limit,)).fetchall()
    records['worst_pct'] = {'label': 'Worst Win %', 'rows': rows2}
    
    return records


def get_all_career_records(conn, limit=5):
    """Get all-time career records — aggregated across all seasons."""
    batting = {}
    for stat_name, col, label, fmt, order in CAREER_BATTING_CATS:
        min_ab = 'HAVING SUM(b.at_bats) >= 500' if stat_name == 'avg' else ''
        rows = conn.execute(f'''
            SELECT p.id, p.first_name, p.last_name, p.position, p.is_retired,
                   COALESCE(t.abbreviation, '—') as abbreviation,
                   COALESCE(t.primary_color, '#888') as primary_color,
                   COUNT(DISTINCT b.season_id) as seasons,
                   SUM(b.games) as total_games, SUM(b.at_bats) as total_ab,
                   SUM(b.hits) as total_hits, SUM(b.home_runs) as total_hr,
                   SUM(b.rbi) as total_rbi, SUM(b.runs) as total_runs,
                   SUM(b.stolen_bases) as total_sb,
                   ({col}) as stat_val
            FROM batting_stats b
            JOIN players p ON b.player_id = p.id
            LEFT JOIN teams t ON p.team_id = t.id
            WHERE b.games > 0
            GROUP BY p.id
            {min_ab}
            ORDER BY stat_val {order} LIMIT ?
        ''', (limit,)).fetchall()
        batting[stat_name] = {'label': label, 'rows': rows, 'fmt': fmt}
    
    pitching = {}
    for stat_name, col, label, fmt, order in CAREER_PITCHING_CATS:
        min_ip = 'HAVING SUM(ps.innings_pitched_outs) >= 300' if stat_name in ('era', 'whip') else ''
        rows = conn.execute(f'''
            SELECT p.id, p.first_name, p.last_name, p.position, p.is_retired,
                   COALESCE(t.abbreviation, '—') as abbreviation,
                   COALESCE(t.primary_color, '#888') as primary_color,
                   COUNT(DISTINCT ps.season_id) as seasons,
                   SUM(ps.games) as total_games,
                   SUM(ps.wins) as total_wins, SUM(ps.losses) as total_losses,
                   SUM(ps.strikeouts) as total_so, SUM(ps.saves) as total_sv,
                   ({col}) as stat_val
            FROM pitching_stats ps
            JOIN players p ON ps.player_id = p.id
            LEFT JOIN teams t ON p.team_id = t.id
            WHERE ps.games > 0
            GROUP BY p.id
            {min_ip}
            ORDER BY stat_val {order} LIMIT ?
        ''', (limit,)).fetchall()
        pitching[stat_name] = {'label': label, 'rows': rows, 'fmt': fmt}
    
    return batting, pitching
