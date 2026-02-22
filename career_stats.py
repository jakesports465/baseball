"""
UBL Career Stats, Awards & Hall of Fame
- Career stat aggregation across seasons
- Season-end awards: MVP, Cy Young, Rookie of Year, Batting/HR/ERA titles
- Hall of Fame induction based on career milestones
"""
from models import get_db, format_ip


def get_player_career_batting(conn, player_id):
    """Get season-by-season batting stats for a player (only seasons with games)."""
    return conn.execute('''
        SELECT b.*, s.year, t.name as team_name, t.abbreviation as team_abbr,
               CASE WHEN b.at_bats > 0 THEN CAST(b.hits AS FLOAT) / b.at_bats ELSE 0 END as avg,
               CASE WHEN (b.at_bats + b.walks + b.hit_by_pitch + b.sacrifice_flies) > 0
                    THEN (b.hits + b.walks + b.hit_by_pitch) * 1.0 / (b.at_bats + b.walks + b.hit_by_pitch + b.sacrifice_flies)
                    ELSE 0 END as obp,
               CASE WHEN b.at_bats > 0 THEN b.total_bases * 1.0 / b.at_bats ELSE 0 END as slg
        FROM batting_stats b
        JOIN seasons s ON b.season_id = s.id
        JOIN teams t ON b.team_id = t.id
        WHERE b.player_id = ? AND b.games > 0
        ORDER BY s.year
    ''', (player_id,)).fetchall()


def get_player_career_pitching(conn, player_id):
    """Get season-by-season pitching stats for a player (only seasons with games)."""
    return conn.execute('''
        SELECT p.*, s.year, t.name as team_name, t.abbreviation as team_abbr,
               CASE WHEN p.innings_pitched_outs > 0
                    THEN (p.earned_runs * 27.0) / p.innings_pitched_outs ELSE 0 END as era,
               CASE WHEN p.innings_pitched_outs > 0
                    THEN (p.walks + p.hits_allowed) * 3.0 / p.innings_pitched_outs ELSE 0 END as whip
        FROM pitching_stats p
        JOIN seasons s ON p.season_id = s.id
        JOIN teams t ON p.team_id = t.id
        WHERE p.player_id = ? AND p.games > 0
        ORDER BY s.year
    ''', (player_id,)).fetchall()


def get_career_totals_batting(conn, player_id):
    """Get career batting totals (only from seasons with games played)."""
    return conn.execute('''
        SELECT COUNT(DISTINCT b.season_id) as seasons,
               SUM(b.games) as games, SUM(b.at_bats) as at_bats,
               SUM(b.runs) as runs, SUM(b.hits) as hits,
               SUM(b.doubles) as doubles, SUM(b.triples) as triples,
               SUM(b.home_runs) as home_runs, SUM(b.rbi) as rbi,
               SUM(b.walks) as walks, SUM(b.strikeouts) as strikeouts,
               SUM(b.stolen_bases) as stolen_bases,
               SUM(b.total_bases) as total_bases,
               SUM(b.plate_appearances) as plate_appearances,
               CASE WHEN SUM(b.at_bats) > 0
                    THEN CAST(SUM(b.hits) AS FLOAT) / SUM(b.at_bats) ELSE 0 END as avg,
               CASE WHEN SUM(b.at_bats + b.walks + b.hit_by_pitch + b.sacrifice_flies) > 0
                    THEN (SUM(b.hits + b.walks + b.hit_by_pitch)) * 1.0 /
                         SUM(b.at_bats + b.walks + b.hit_by_pitch + b.sacrifice_flies)
                    ELSE 0 END as obp,
               CASE WHEN SUM(b.at_bats) > 0
                    THEN SUM(b.total_bases) * 1.0 / SUM(b.at_bats) ELSE 0 END as slg
        FROM batting_stats b
        WHERE b.player_id = ? AND b.games > 0
    ''', (player_id,)).fetchone()


def get_career_totals_pitching(conn, player_id):
    """Get career pitching totals (only from seasons with games played)."""
    return conn.execute('''
        SELECT COUNT(DISTINCT p.season_id) as seasons,
               SUM(p.games) as games, SUM(p.games_started) as games_started,
               SUM(p.wins) as wins, SUM(p.losses) as losses, SUM(p.saves) as saves,
               SUM(p.innings_pitched_outs) as innings_pitched_outs,
               SUM(p.hits_allowed) as hits_allowed,
               SUM(p.earned_runs) as earned_runs,
               SUM(p.walks) as walks, SUM(p.strikeouts) as strikeouts,
               SUM(p.home_runs_allowed) as home_runs_allowed,
               CASE WHEN SUM(p.innings_pitched_outs) > 0
                    THEN (SUM(p.earned_runs) * 27.0) / SUM(p.innings_pitched_outs) ELSE 0 END as era,
               CASE WHEN SUM(p.innings_pitched_outs) > 0
                    THEN (SUM(p.walks) + SUM(p.hits_allowed)) * 3.0 / SUM(p.innings_pitched_outs) ELSE 0 END as whip
        FROM pitching_stats p
        WHERE p.player_id = ? AND p.games > 0
    ''', (player_id,)).fetchone()


# =========================================================================
# AWARDS
# =========================================================================

def calculate_season_awards(conn, season_id):
    """Calculate and store end-of-season awards."""
    season = conn.execute('SELECT * FROM seasons WHERE id = ?', (season_id,)).fetchone()
    year = season['year']
    
    awards_given = []
    
    # Get league IDs
    leagues = conn.execute('SELECT id, abbreviation FROM leagues').fetchall()
    
    for league in leagues:
        lid = league['id']
        labbr = league['abbreviation']
        
        # --- MVP (best position player by composite score) ---
        mvp = conn.execute('''
            SELECT p.id, p.first_name, p.last_name, t.name as team_name,
                   b.home_runs, b.rbi, b.runs, b.hits, b.at_bats, b.stolen_bases,
                   b.walks, b.total_bases,
                   (b.home_runs * 4 + b.rbi * 2 + b.runs * 2 + b.stolen_bases * 1.5 + 
                    b.hits * 1.5 + b.walks * 1 + b.total_bases * 1.5) as mvp_score
            FROM batting_stats b
            JOIN players p ON b.player_id = p.id
            JOIN teams t ON b.team_id = t.id
            JOIN divisions d ON t.division_id = d.id
            WHERE b.season_id = ? AND d.league_id = ? AND b.at_bats >= 300
                  AND p.position NOT IN ('SP', 'RP', 'CL')
            ORDER BY mvp_score DESC LIMIT 1
        ''', (season_id, lid)).fetchone()
        
        if mvp:
            conn.execute('''
                INSERT OR REPLACE INTO awards (season_id, award_type, player_id, team_id)
                VALUES (?, ?, ?, (SELECT team_id FROM players WHERE id = ?))
            ''', (season_id, f'mvp_{labbr.lower()}', mvp['id'], mvp['id']))
            awards_given.append({
                'type': f'{labbr} MVP', 'player': f"{mvp['first_name']} {mvp['last_name']}",
                'team': mvp['team_name'],
                'stats': f".{int(mvp['hits']/mvp['at_bats']*1000):03d}, {mvp['home_runs']} HR, {mvp['rbi']} RBI"
            })
        
        # --- Cy Young (best pitcher) ---
        cy = conn.execute('''
            SELECT p.id, p.first_name, p.last_name, t.name as team_name,
                   ps.wins, ps.losses, ps.saves, ps.earned_runs, ps.innings_pitched_outs,
                   ps.strikeouts, ps.walks,
                   CASE WHEN ps.innings_pitched_outs > 0
                        THEN (ps.earned_runs * 27.0) / ps.innings_pitched_outs ELSE 99 END as era,
                   (ps.wins * 8 + ps.strikeouts * 0.5 + ps.saves * 5 - ps.losses * 3 -
                    ps.earned_runs * 2 + ps.innings_pitched_outs * 0.3) as cy_score
            FROM pitching_stats ps
            JOIN players p ON ps.player_id = p.id
            JOIN teams t ON ps.team_id = t.id
            JOIN divisions d ON t.division_id = d.id
            WHERE ps.season_id = ? AND d.league_id = ? AND ps.innings_pitched_outs >= 250
            ORDER BY cy_score DESC LIMIT 1
        ''', (season_id, lid)).fetchone()
        
        if cy:
            conn.execute('''
                INSERT OR REPLACE INTO awards (season_id, award_type, player_id, team_id)
                VALUES (?, ?, ?, (SELECT team_id FROM players WHERE id = ?))
            ''', (season_id, f'cy_young_{labbr.lower()}', cy['id'], cy['id']))
            era_str = f"{cy['era']:.2f}" if cy['era'] < 99 else '-'
            awards_given.append({
                'type': f'{labbr} Cy Young', 'player': f"{cy['first_name']} {cy['last_name']}",
                'team': cy['team_name'],
                'stats': f"{cy['wins']}-{cy['losses']}, {era_str} ERA, {cy['strikeouts']} K"
            })
        
        # --- Rookie of the Year ---
        roy = conn.execute('''
            SELECT p.id, p.first_name, p.last_name, t.name as team_name,
                   b.home_runs, b.rbi, b.hits, b.at_bats, b.runs,
                   (b.home_runs * 4 + b.rbi * 2 + b.hits * 1.5 + b.runs * 1.5) as roy_score
            FROM batting_stats b
            JOIN players p ON b.player_id = p.id
            JOIN teams t ON b.team_id = t.id
            JOIN divisions d ON t.division_id = d.id
            WHERE b.season_id = ? AND d.league_id = ? AND b.at_bats >= 100
                  AND p.debut_season = ?
            ORDER BY roy_score DESC LIMIT 1
        ''', (season_id, lid, year)).fetchone()
        
        # Also check pitchers for ROY
        roy_p = conn.execute('''
            SELECT p.id, p.first_name, p.last_name, t.name as team_name,
                   ps.wins, ps.losses, ps.strikeouts, ps.earned_runs, ps.innings_pitched_outs,
                   CASE WHEN ps.innings_pitched_outs > 0
                        THEN (ps.earned_runs * 27.0) / ps.innings_pitched_outs ELSE 99 END as era,
                   (ps.wins * 8 + ps.strikeouts * 0.5 - ps.earned_runs * 2) as roy_score
            FROM pitching_stats ps
            JOIN players p ON ps.player_id = p.id
            JOIN teams t ON ps.team_id = t.id
            JOIN divisions d ON t.division_id = d.id
            WHERE ps.season_id = ? AND d.league_id = ? AND ps.innings_pitched_outs >= 50
                  AND p.debut_season = ?
            ORDER BY roy_score DESC LIMIT 1
        ''', (season_id, lid, year)).fetchone()
        
        best_roy = None
        if roy and roy_p:
            best_roy = roy if roy['roy_score'] >= roy_p['roy_score'] else roy_p
        elif roy:
            best_roy = roy
        elif roy_p:
            best_roy = roy_p
        
        if best_roy:
            conn.execute('''
                INSERT OR REPLACE INTO awards (season_id, award_type, player_id, team_id)
                VALUES (?, ?, ?, (SELECT team_id FROM players WHERE id = ?))
            ''', (season_id, f'roy_{labbr.lower()}', best_roy['id'], best_roy['id']))
            awards_given.append({
                'type': f'{labbr} ROY', 'player': f"{best_roy['first_name']} {best_roy['last_name']}",
                'team': best_roy['team_name'], 'stats': ''
            })
    
    # --- League-wide titles ---
    # Batting champion (highest AVG, min 400 AB)
    bat_champ = conn.execute('''
        SELECT p.id, p.first_name, p.last_name, t.name as team_name,
               b.hits, b.at_bats,
               CAST(b.hits AS FLOAT) / b.at_bats as avg
        FROM batting_stats b
        JOIN players p ON b.player_id = p.id
        JOIN teams t ON b.team_id = t.id
        WHERE b.season_id = ? AND b.at_bats >= 400
        ORDER BY avg DESC LIMIT 1
    ''', (season_id,)).fetchone()
    
    if bat_champ:
        conn.execute('''
            INSERT OR REPLACE INTO awards (season_id, award_type, player_id, team_id)
            VALUES (?, 'batting_champion', ?, (SELECT team_id FROM players WHERE id = ?))
        ''', (season_id, bat_champ['id'], bat_champ['id']))
        awards_given.append({
            'type': 'Batting Champion',
            'player': f"{bat_champ['first_name']} {bat_champ['last_name']}",
            'team': bat_champ['team_name'],
            'stats': f".{int(bat_champ['avg']*1000):03d}"
        })
    
    # Home Run king
    hr_king = conn.execute('''
        SELECT p.id, p.first_name, p.last_name, t.name as team_name, b.home_runs
        FROM batting_stats b
        JOIN players p ON b.player_id = p.id
        JOIN teams t ON b.team_id = t.id
        WHERE b.season_id = ?
        ORDER BY b.home_runs DESC LIMIT 1
    ''', (season_id,)).fetchone()
    
    if hr_king:
        conn.execute('''
            INSERT OR REPLACE INTO awards (season_id, award_type, player_id, team_id)
            VALUES (?, 'home_run_champion', ?, (SELECT team_id FROM players WHERE id = ?))
        ''', (season_id, hr_king['id'], hr_king['id']))
        awards_given.append({
            'type': 'HR Champion',
            'player': f"{hr_king['first_name']} {hr_king['last_name']}",
            'team': hr_king['team_name'],
            'stats': f"{hr_king['home_runs']} HR"
        })
    
    # ERA title (min 162 IP outs = 54 innings)
    era_leader = conn.execute('''
        SELECT p.id, p.first_name, p.last_name, t.name as team_name,
               ps.earned_runs, ps.innings_pitched_outs,
               (ps.earned_runs * 27.0) / ps.innings_pitched_outs as era
        FROM pitching_stats ps
        JOIN players p ON ps.player_id = p.id
        JOIN teams t ON ps.team_id = t.id
        WHERE ps.season_id = ? AND ps.innings_pitched_outs >= 162
        ORDER BY era ASC LIMIT 1
    ''', (season_id,)).fetchone()
    
    if era_leader:
        conn.execute('''
            INSERT OR REPLACE INTO awards (season_id, award_type, player_id, team_id)
            VALUES (?, 'era_champion', ?, (SELECT team_id FROM players WHERE id = ?))
        ''', (season_id, era_leader['id'], era_leader['id']))
        awards_given.append({
            'type': 'ERA Champion',
            'player': f"{era_leader['first_name']} {era_leader['last_name']}",
            'team': era_leader['team_name'],
            'stats': f"{era_leader['era']:.2f} ERA"
        })
    
    # Strikeout king
    k_king = conn.execute('''
        SELECT p.id, p.first_name, p.last_name, t.name as team_name, ps.strikeouts
        FROM pitching_stats ps
        JOIN players p ON ps.player_id = p.id
        JOIN teams t ON ps.team_id = t.id
        WHERE ps.season_id = ?
        ORDER BY ps.strikeouts DESC LIMIT 1
    ''', (season_id,)).fetchone()
    
    if k_king:
        conn.execute('''
            INSERT OR REPLACE INTO awards (season_id, award_type, player_id, team_id)
            VALUES (?, 'strikeout_champion', ?, (SELECT team_id FROM players WHERE id = ?))
        ''', (season_id, k_king['id'], k_king['id']))
        awards_given.append({
            'type': 'K Champion',
            'player': f"{k_king['first_name']} {k_king['last_name']}",
            'team': k_king['team_name'],
            'stats': f"{k_king['strikeouts']} K"
        })
    
    # --- Best Closer (most saves, min 15) ---
    best_closer = conn.execute('''
        SELECT p.id, p.first_name, p.last_name, t.name as team_name,
               ps.saves, ps.earned_runs, ps.innings_pitched_outs,
               CASE WHEN ps.innings_pitched_outs > 0
                    THEN (ps.earned_runs * 27.0) / ps.innings_pitched_outs ELSE 99 END as era
        FROM pitching_stats ps
        JOIN players p ON ps.player_id = p.id
        JOIN teams t ON ps.team_id = t.id
        WHERE ps.season_id = ? AND ps.saves >= 10
        ORDER BY ps.saves DESC, era ASC LIMIT 1
    ''', (season_id,)).fetchone()
    
    if best_closer:
        conn.execute('''
            INSERT OR REPLACE INTO awards (season_id, award_type, player_id, team_id)
            VALUES (?, 'best_closer', ?, (SELECT team_id FROM players WHERE id = ?))
        ''', (season_id, best_closer['id'], best_closer['id']))
        era_str = f"{best_closer['era']:.2f}" if best_closer['era'] < 99 else '-'
        awards_given.append({
            'type': 'Best Closer',
            'player': f"{best_closer['first_name']} {best_closer['last_name']}",
            'team': best_closer['team_name'],
            'stats': f"{best_closer['saves']} SV, {era_str} ERA"
        })
    
    # --- Stolen Base Champion ---
    sb_champ = conn.execute('''
        SELECT p.id, p.first_name, p.last_name, t.name as team_name, b.stolen_bases
        FROM batting_stats b
        JOIN players p ON b.player_id = p.id
        JOIN teams t ON b.team_id = t.id
        WHERE b.season_id = ? AND b.stolen_bases >= 10
        ORDER BY b.stolen_bases DESC LIMIT 1
    ''', (season_id,)).fetchone()
    
    if sb_champ:
        conn.execute('''
            INSERT OR REPLACE INTO awards (season_id, award_type, player_id, team_id)
            VALUES (?, 'sb_champion', ?, (SELECT team_id FROM players WHERE id = ?))
        ''', (season_id, sb_champ['id'], sb_champ['id']))
        awards_given.append({
            'type': 'SB Champion',
            'player': f"{sb_champ['first_name']} {sb_champ['last_name']}",
            'team': sb_champ['team_name'],
            'stats': f"{sb_champ['stolen_bases']} SB"
        })
    
    conn.commit()
    
    # Generate news for awards
    for a in awards_given:
        conn.execute('''
            INSERT INTO news (season_id, game_day, headline, category)
            VALUES (?, 999, ?, 'award')
        ''', (season_id, f"🏆 {a['player']} ({a['team']}) wins {a['type']}" + 
              (f" — {a['stats']}" if a['stats'] else "")))
    
    conn.commit()
    return awards_given


# =========================================================================
# HALL OF FAME
# =========================================================================

# Career milestone thresholds for HOF consideration
HOF_THRESHOLDS = {
    'batter': {
        'hits': 2000,
        'home_runs': 400,
        'rbi': 1200,
        'runs': 1200,
        'stolen_bases': 500,
        'avg_min': 0.300,  # career min with 3000+ AB
    },
    'pitcher': {
        'wins': 200,
        'strikeouts': 2000,
        'saves': 300,
        'era_max': 3.50,  # career max with 1500+ IP outs
    }
}


def check_hof_eligibility(conn, player_id):
    """Check if a retired player qualifies for HOF."""
    player = conn.execute('SELECT * FROM players WHERE id = ?', (player_id,)).fetchone()
    if not player or not player['is_retired']:
        return False, []
    
    is_pitcher = player['position'] in ('SP', 'RP', 'CL')
    reasons = []
    
    if is_pitcher:
        totals = get_career_totals_pitching(conn, player_id)
        if not totals or not totals['games']:
            return False, reasons
        
        if totals['wins'] and totals['wins'] >= HOF_THRESHOLDS['pitcher']['wins']:
            reasons.append(f"{totals['wins']} career wins")
        if totals['strikeouts'] and totals['strikeouts'] >= HOF_THRESHOLDS['pitcher']['strikeouts']:
            reasons.append(f"{totals['strikeouts']} career strikeouts")
        if totals['saves'] and totals['saves'] >= HOF_THRESHOLDS['pitcher']['saves']:
            reasons.append(f"{totals['saves']} career saves")
        if (totals['era'] and totals['innings_pitched_outs'] and 
            totals['innings_pitched_outs'] >= 1500 and 
            totals['era'] <= HOF_THRESHOLDS['pitcher']['era_max']):
            reasons.append(f"{totals['era']:.2f} career ERA")
        
        # Awards boost
        awards = conn.execute(
            'SELECT COUNT(*) as cnt FROM awards WHERE player_id = ? AND award_type LIKE "cy_young%"',
            (player_id,)
        ).fetchone()['cnt']
        if awards >= 2:
            reasons.append(f"{awards}x Cy Young")
    else:
        totals = get_career_totals_batting(conn, player_id)
        if not totals or not totals['games']:
            return False, reasons
        
        if totals['hits'] and totals['hits'] >= HOF_THRESHOLDS['batter']['hits']:
            reasons.append(f"{totals['hits']} career hits")
        if totals['home_runs'] and totals['home_runs'] >= HOF_THRESHOLDS['batter']['home_runs']:
            reasons.append(f"{totals['home_runs']} career home runs")
        if totals['rbi'] and totals['rbi'] >= HOF_THRESHOLDS['batter']['rbi']:
            reasons.append(f"{totals['rbi']} career RBI")
        if totals['runs'] and totals['runs'] >= HOF_THRESHOLDS['batter']['runs']:
            reasons.append(f"{totals['runs']} career runs")
        if totals['stolen_bases'] and totals['stolen_bases'] >= HOF_THRESHOLDS['batter']['stolen_bases']:
            reasons.append(f"{totals['stolen_bases']} career stolen bases")
        if (totals['avg'] and totals['at_bats'] and
            totals['at_bats'] >= 3000 and
            totals['avg'] >= HOF_THRESHOLDS['batter']['avg_min']):
            reasons.append(f".{int(totals['avg']*1000):03d} career average")
        
        # Awards boost
        awards = conn.execute(
            'SELECT COUNT(*) as cnt FROM awards WHERE player_id = ? AND award_type LIKE "mvp%"',
            (player_id,)
        ).fetchone()['cnt']
        if awards >= 2:
            reasons.append(f"{awards}x MVP")
    
    return len(reasons) >= 1, reasons


def process_hof_inductions(conn, season_id):
    """Check retired players for HOF eligibility (must be retired 3+ years)."""
    season = conn.execute('SELECT year FROM seasons WHERE id = ?', (season_id,)).fetchone()
    year = season['year']
    
    # Get players retired 3+ years ago
    retired = conn.execute('''
        SELECT * FROM players WHERE is_retired = 1 
        AND retirement_season IS NOT NULL
        AND retirement_season <= ?
    ''', (year - 3,)).fetchall()
    
    inducted = []
    for p in retired:
        eligible, reasons = check_hof_eligibility(conn, p['id'])
        if eligible:
            # Check not already in HOF
            existing = conn.execute(
                'SELECT id FROM awards WHERE player_id = ? AND award_type = "hall_of_fame"',
                (p['id'],)
            ).fetchone()
            if not existing:
                conn.execute('''
                    INSERT INTO awards (season_id, award_type, player_id, team_id)
                    VALUES (?, 'hall_of_fame', ?, ?)
                ''', (season_id, p['id'], p['team_id']))
                
                name = f"{p['first_name']} {p['last_name']}"
                conn.execute('''
                    INSERT INTO news (season_id, game_day, headline, category)
                    VALUES (?, 999, ?, 'hall_of_fame')
                ''', (season_id, f"🎖️ {name} inducted into the Hall of Fame! ({', '.join(reasons)})"))
                
                inducted.append({'player': p, 'reasons': reasons})
    
    conn.commit()
    return inducted


def get_hall_of_fame(conn):
    """Get all Hall of Fame members."""
    return conn.execute('''
        SELECT a.season_id, s.year as induction_year,
               p.id, p.first_name, p.last_name, p.position, p.birth_year,
               p.debut_season, p.retirement_season, p.overall, p.potential,
               t.name as last_team, t.abbreviation as team_abbr
        FROM awards a
        JOIN players p ON a.player_id = p.id
        JOIN seasons s ON a.season_id = s.id
        LEFT JOIN teams t ON p.team_id = t.id
        WHERE a.award_type = 'hall_of_fame'
        ORDER BY s.year DESC, p.last_name
    ''').fetchall()


def get_season_awards(conn, season_id):
    """Get all awards for a specific season."""
    return conn.execute('''
        SELECT a.*, p.first_name, p.last_name, p.position,
               t.name as team_name, t.abbreviation as team_abbr,
               s.year
        FROM awards a
        LEFT JOIN players p ON a.player_id = p.id
        LEFT JOIN teams t ON a.team_id = t.id
        JOIN seasons s ON a.season_id = s.id
        WHERE a.season_id = ?
        ORDER BY a.award_type
    ''', (season_id,)).fetchall()


def get_player_awards(conn, player_id):
    """Get all awards won by a specific player."""
    return conn.execute('''
        SELECT a.*, s.year, t.name as team_name
        FROM awards a
        JOIN seasons s ON a.season_id = s.id
        LEFT JOIN teams t ON a.team_id = t.id
        WHERE a.player_id = ?
        ORDER BY s.year
    ''', (player_id,)).fetchall()


def get_all_seasons_history(conn):
    """Get summary of all completed seasons."""
    return conn.execute('''
        SELECT s.*,
               (SELECT t.name FROM awards a JOIN teams t ON a.team_id = t.id
                WHERE a.season_id = s.id AND a.award_type = 'world_series_champion' LIMIT 1) as champion
        FROM seasons s
        WHERE s.phase = 'offseason'
        ORDER BY s.year DESC
    ''').fetchall()


# Award type display names
AWARD_NAMES = {
    'mvp_gl': 'GL Most Valuable Player',
    'mvp_sl': 'SL Most Valuable Player',
    'cy_young_gl': 'GL Cy Young Award',
    'cy_young_sl': 'SL Cy Young Award',
    'roy_gl': 'GL Rookie of the Year',
    'roy_sl': 'SL Rookie of the Year',
    'batting_champion': 'Batting Champion',
    'home_run_champion': 'Home Run Champion',
    'era_champion': 'ERA Champion',
    'strikeout_champion': 'Strikeout Champion',
    'world_series_champion': 'World Series Champion',
    'hall_of_fame': 'Hall of Fame',
}
