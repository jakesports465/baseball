"""
UBL Database Models - SQLite backed
All persistent data for the Universal Baseball League simulation platform.
"""
import sqlite3
import os

DB_PATH = os.environ.get('UBL_DB_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ubl.db'))

_migrations_applied = False

def _apply_pending_migrations(conn):
    """Lightweight migration check — runs once per process."""
    global _migrations_applied
    if _migrations_applied:
        return
    try:
        c = conn.cursor()
        # dev_level column (Phase 6)
        try:
            c.execute('SELECT dev_level FROM players LIMIT 1')
        except Exception:
            try:
                c.execute("ALTER TABLE players ADD COLUMN dev_level TEXT DEFAULT NULL")
                c.execute("UPDATE players SET dev_level = 'A' WHERE roster_status = 'minors' AND dev_level IS NULL")
                conn.commit()
            except Exception:
                pass
        # game_time column
        try:
            c.execute('SELECT game_time FROM schedule LIMIT 1')
        except Exception:
            try:
                c.execute("ALTER TABLE schedule ADD COLUMN game_time TEXT DEFAULT '19:05'")
                conn.commit()
            except Exception:
                pass
        # game_date column
        try:
            c.execute('SELECT game_date FROM schedule LIMIT 1')
        except Exception:
            try:
                c.execute("ALTER TABLE schedule ADD COLUMN game_date TEXT DEFAULT NULL")
                conn.commit()
            except Exception:
                pass
        # inning_scores column
        try:
            c.execute('SELECT inning_scores FROM games LIMIT 1')
        except Exception:
            try:
                c.execute("ALTER TABLE games ADD COLUMN inning_scores TEXT DEFAULT NULL")
                conn.commit()
            except Exception:
                pass
    except Exception:
        pass
    _migrations_applied = True

def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=30000")
    _apply_pending_migrations(conn)
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    
    # League structure
    c.execute('''CREATE TABLE IF NOT EXISTS leagues (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, abbreviation TEXT NOT NULL
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS divisions (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL, league_id INTEGER NOT NULL,
        FOREIGN KEY (league_id) REFERENCES leagues(id)
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS teams (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, abbreviation TEXT NOT NULL,
        division_id INTEGER NOT NULL, logo_path TEXT DEFAULT NULL,
        primary_color TEXT DEFAULT '#d4a843', secondary_color TEXT DEFAULT '#1a1a2e',
        city TEXT DEFAULT '', ballpark TEXT DEFAULT '', founded_year INTEGER DEFAULT 2025,
        budget INTEGER DEFAULT 85000000, payroll INTEGER DEFAULT 0,
        FOREIGN KEY (division_id) REFERENCES divisions(id)
    )''')
    
    # Players
    c.execute('''CREATE TABLE IF NOT EXISTS players (
        id INTEGER PRIMARY KEY, player_id TEXT NOT NULL UNIQUE,
        first_name TEXT NOT NULL, last_name TEXT NOT NULL,
        team_id INTEGER, position TEXT NOT NULL, secondary_position TEXT DEFAULT NULL,
        bats TEXT NOT NULL DEFAULT 'R', throws TEXT NOT NULL DEFAULT 'R',
        birth_year INTEGER NOT NULL, debut_season INTEGER NOT NULL,
        contact INTEGER DEFAULT 50, power INTEGER DEFAULT 50, eye INTEGER DEFAULT 50,
        speed INTEGER DEFAULT 50, fielding INTEGER DEFAULT 50, arm INTEGER DEFAULT 50,
        velocity INTEGER DEFAULT 50, control INTEGER DEFAULT 50,
        movement INTEGER DEFAULT 50, stamina INTEGER DEFAULT 50,
        overall INTEGER DEFAULT 50, potential INTEGER DEFAULT 50,
        durability INTEGER DEFAULT 75, clutch INTEGER DEFAULT 50,
        is_active INTEGER DEFAULT 1, is_retired INTEGER DEFAULT 0,
        retirement_season INTEGER DEFAULT NULL, photo_path TEXT DEFAULT NULL,
        contract_years INTEGER DEFAULT 3, contract_salary INTEGER DEFAULT 1000000,
        is_free_agent INTEGER DEFAULT 0, roster_status TEXT DEFAULT 'active',
        personality TEXT DEFAULT 'normal',
        loyalty INTEGER DEFAULT 0, team_tenure INTEGER DEFAULT 0,
        injury_type TEXT DEFAULT NULL, injury_days INTEGER DEFAULT 0,
        dev_level TEXT DEFAULT NULL,
        FOREIGN KEY (team_id) REFERENCES teams(id)
    )''')
    
    # Draft prospects (pre-draft pool)
    c.execute('''CREATE TABLE IF NOT EXISTS draft_prospects (
        id INTEGER PRIMARY KEY, season_id INTEGER NOT NULL,
        first_name TEXT NOT NULL, last_name TEXT NOT NULL,
        position TEXT NOT NULL, bats TEXT DEFAULT 'R', throws TEXT DEFAULT 'R',
        birth_year INTEGER NOT NULL, overall INTEGER DEFAULT 50, potential INTEGER DEFAULT 50,
        contact INTEGER DEFAULT 50, power INTEGER DEFAULT 50, eye INTEGER DEFAULT 50,
        speed INTEGER DEFAULT 50, fielding INTEGER DEFAULT 50, arm INTEGER DEFAULT 50,
        velocity INTEGER DEFAULT 50, control INTEGER DEFAULT 50,
        movement INTEGER DEFAULT 50, stamina INTEGER DEFAULT 50,
        durability INTEGER DEFAULT 75, clutch INTEGER DEFAULT 50,
        personality TEXT DEFAULT 'normal', scouting_report TEXT DEFAULT '',
        is_drafted INTEGER DEFAULT 0, drafted_by_team_id INTEGER DEFAULT NULL,
        draft_round INTEGER DEFAULT NULL, draft_pick INTEGER DEFAULT NULL
    )''')
    
    # Draft picks (record of each pick)
    c.execute('''CREATE TABLE IF NOT EXISTS draft_picks (
        id INTEGER PRIMARY KEY, season_id INTEGER NOT NULL,
        round INTEGER NOT NULL, pick INTEGER NOT NULL,
        team_id INTEGER NOT NULL, prospect_id INTEGER DEFAULT NULL,
        player_id INTEGER DEFAULT NULL,
        FOREIGN KEY (team_id) REFERENCES teams(id)
    )''')
    
    # Seasons
    c.execute('''CREATE TABLE IF NOT EXISTS seasons (
        id INTEGER PRIMARY KEY, year INTEGER NOT NULL UNIQUE,
        phase TEXT NOT NULL DEFAULT 'preseason', current_day INTEGER DEFAULT 0,
        total_days INTEGER DEFAULT 0, is_current INTEGER DEFAULT 0,
        champion_team_id INTEGER DEFAULT NULL,
        gl_champion_team_id INTEGER DEFAULT NULL, sl_champion_team_id INTEGER DEFAULT NULL
    )''')
    
    # Schedule
    c.execute('''CREATE TABLE IF NOT EXISTS schedule (
        id INTEGER PRIMARY KEY, season_id INTEGER NOT NULL, game_day INTEGER NOT NULL,
        home_team_id INTEGER NOT NULL, away_team_id INTEGER NOT NULL,
        is_played INTEGER DEFAULT 0, game_id INTEGER DEFAULT NULL,
        is_playoff INTEGER DEFAULT 0, series_id INTEGER DEFAULT NULL,
        game_time TEXT DEFAULT '19:05',
        game_date TEXT DEFAULT NULL,
        FOREIGN KEY (season_id) REFERENCES seasons(id)
    )''')
    
    # Auto-sim configuration
    c.execute('''CREATE TABLE IF NOT EXISTS auto_sim_config (
        id INTEGER PRIMARY KEY,
        enabled INTEGER DEFAULT 0,
        game_days_per_real_day INTEGER DEFAULT 15,
        sim_start_date TEXT DEFAULT NULL,
        sim_start_game_day INTEGER DEFAULT 1,
        play_speed_seconds REAL DEFAULT 8.0
    )''')
    # Ensure exactly one config row exists
    existing_config = c.execute('SELECT COUNT(*) FROM auto_sim_config').fetchone()[0]
    if existing_config == 0:
        c.execute('INSERT INTO auto_sim_config (enabled) VALUES (0)')
    
    # Games
    c.execute('''CREATE TABLE IF NOT EXISTS games (
        id INTEGER PRIMARY KEY, season_id INTEGER NOT NULL, game_day INTEGER NOT NULL,
        home_team_id INTEGER NOT NULL, away_team_id INTEGER NOT NULL,
        home_score INTEGER DEFAULT 0, away_score INTEGER DEFAULT 0,
        innings INTEGER DEFAULT 9, is_complete INTEGER DEFAULT 0,
        winning_pitcher_id INTEGER DEFAULT NULL, losing_pitcher_id INTEGER DEFAULT NULL,
        save_pitcher_id INTEGER DEFAULT NULL,
        play_by_play TEXT DEFAULT NULL, headline TEXT DEFAULT NULL, recap TEXT DEFAULT NULL,
        inning_scores TEXT DEFAULT NULL,
        is_playoff INTEGER DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')
    
    # Standings
    c.execute('''CREATE TABLE IF NOT EXISTS standings (
        id INTEGER PRIMARY KEY, season_id INTEGER NOT NULL, team_id INTEGER NOT NULL,
        wins INTEGER DEFAULT 0, losses INTEGER DEFAULT 0,
        runs_scored INTEGER DEFAULT 0, runs_allowed INTEGER DEFAULT 0,
        streak TEXT DEFAULT '', last_10_wins INTEGER DEFAULT 0, last_10_losses INTEGER DEFAULT 0,
        home_wins INTEGER DEFAULT 0, home_losses INTEGER DEFAULT 0,
        away_wins INTEGER DEFAULT 0, away_losses INTEGER DEFAULT 0,
        UNIQUE(season_id, team_id)
    )''')
    
    # Batting stats (season totals)
    c.execute('''CREATE TABLE IF NOT EXISTS batting_stats (
        id INTEGER PRIMARY KEY, player_id INTEGER NOT NULL, season_id INTEGER NOT NULL,
        team_id INTEGER NOT NULL,
        games INTEGER DEFAULT 0, at_bats INTEGER DEFAULT 0, runs INTEGER DEFAULT 0,
        hits INTEGER DEFAULT 0, doubles INTEGER DEFAULT 0, triples INTEGER DEFAULT 0,
        home_runs INTEGER DEFAULT 0, rbi INTEGER DEFAULT 0, stolen_bases INTEGER DEFAULT 0,
        caught_stealing INTEGER DEFAULT 0, walks INTEGER DEFAULT 0, strikeouts INTEGER DEFAULT 0,
        hit_by_pitch INTEGER DEFAULT 0, sacrifice_flies INTEGER DEFAULT 0,
        sacrifice_hits INTEGER DEFAULT 0, gidp INTEGER DEFAULT 0,
        plate_appearances INTEGER DEFAULT 0, total_bases INTEGER DEFAULT 0,
        intentional_walks INTEGER DEFAULT 0, errors INTEGER DEFAULT 0,
        UNIQUE(player_id, season_id, team_id)
    )''')
    
    # Pitching stats (season totals)
    c.execute('''CREATE TABLE IF NOT EXISTS pitching_stats (
        id INTEGER PRIMARY KEY, player_id INTEGER NOT NULL, season_id INTEGER NOT NULL,
        team_id INTEGER NOT NULL,
        games INTEGER DEFAULT 0, games_started INTEGER DEFAULT 0,
        wins INTEGER DEFAULT 0, losses INTEGER DEFAULT 0, saves INTEGER DEFAULT 0,
        holds INTEGER DEFAULT 0, blown_saves INTEGER DEFAULT 0,
        innings_pitched_outs INTEGER DEFAULT 0, hits_allowed INTEGER DEFAULT 0,
        runs_allowed INTEGER DEFAULT 0, earned_runs INTEGER DEFAULT 0,
        home_runs_allowed INTEGER DEFAULT 0, walks INTEGER DEFAULT 0,
        strikeouts INTEGER DEFAULT 0, hit_batters INTEGER DEFAULT 0,
        wild_pitches INTEGER DEFAULT 0, batters_faced INTEGER DEFAULT 0,
        complete_games INTEGER DEFAULT 0, shutouts INTEGER DEFAULT 0,
        quality_starts INTEGER DEFAULT 0, no_hitters INTEGER DEFAULT 0,
        perfect_games INTEGER DEFAULT 0,
        UNIQUE(player_id, season_id, team_id)
    )''')
    
    # Game-level stats
    c.execute('''CREATE TABLE IF NOT EXISTS game_batting (
        id INTEGER PRIMARY KEY, game_id INTEGER NOT NULL, player_id INTEGER NOT NULL,
        team_id INTEGER NOT NULL, batting_order INTEGER NOT NULL, position TEXT NOT NULL,
        at_bats INTEGER DEFAULT 0, runs INTEGER DEFAULT 0, hits INTEGER DEFAULT 0,
        doubles INTEGER DEFAULT 0, triples INTEGER DEFAULT 0, home_runs INTEGER DEFAULT 0,
        rbi INTEGER DEFAULT 0, walks INTEGER DEFAULT 0, strikeouts INTEGER DEFAULT 0,
        stolen_bases INTEGER DEFAULT 0, caught_stealing INTEGER DEFAULT 0,
        hit_by_pitch INTEGER DEFAULT 0, sacrifice_flies INTEGER DEFAULT 0, errors INTEGER DEFAULT 0
    )''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS game_pitching (
        id INTEGER PRIMARY KEY, game_id INTEGER NOT NULL, player_id INTEGER NOT NULL,
        team_id INTEGER NOT NULL, is_starter INTEGER DEFAULT 0,
        innings_pitched_outs INTEGER DEFAULT 0, hits_allowed INTEGER DEFAULT 0,
        runs_allowed INTEGER DEFAULT 0, earned_runs INTEGER DEFAULT 0,
        walks INTEGER DEFAULT 0, strikeouts INTEGER DEFAULT 0,
        home_runs_allowed INTEGER DEFAULT 0, hit_batters INTEGER DEFAULT 0,
        pitches_thrown INTEGER DEFAULT 0, decision TEXT DEFAULT NULL
    )''')
    
    # Playoffs
    c.execute('''CREATE TABLE IF NOT EXISTS playoff_series (
        id INTEGER PRIMARY KEY, season_id INTEGER NOT NULL, round TEXT NOT NULL,
        league_id INTEGER DEFAULT NULL,
        home_team_id INTEGER NOT NULL, away_team_id INTEGER NOT NULL,
        home_seed INTEGER DEFAULT NULL, away_seed INTEGER DEFAULT NULL,
        series_length INTEGER DEFAULT 3,
        home_wins INTEGER DEFAULT 0, away_wins INTEGER DEFAULT 0,
        winner_team_id INTEGER DEFAULT NULL,
        is_complete INTEGER DEFAULT 0
    )''')
    
    # Awards
    c.execute('''CREATE TABLE IF NOT EXISTS awards (
        id INTEGER PRIMARY KEY, season_id INTEGER NOT NULL, award_type TEXT NOT NULL,
        player_id INTEGER DEFAULT NULL, team_id INTEGER DEFAULT NULL
    )''')
    
    # Transactions
    c.execute('''CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY, season_id INTEGER NOT NULL, game_day INTEGER DEFAULT NULL,
        type TEXT NOT NULL, player_id INTEGER NOT NULL,
        from_team_id INTEGER DEFAULT NULL, to_team_id INTEGER DEFAULT NULL,
        details TEXT DEFAULT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')
    
    # News
    c.execute('''CREATE TABLE IF NOT EXISTS news (
        id INTEGER PRIMARY KEY, season_id INTEGER NOT NULL, game_day INTEGER DEFAULT NULL,
        headline TEXT NOT NULL, body TEXT DEFAULT NULL, category TEXT DEFAULT 'general',
        related_team_id INTEGER DEFAULT NULL, related_player_id INTEGER DEFAULT NULL,
        related_game_id INTEGER DEFAULT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')
    
    # Indexes
    for idx in [
        'CREATE INDEX IF NOT EXISTS idx_players_team ON players(team_id)',
        'CREATE INDEX IF NOT EXISTS idx_players_active ON players(is_active)',
        'CREATE INDEX IF NOT EXISTS idx_players_retired ON players(is_retired)',
        'CREATE INDEX IF NOT EXISTS idx_players_position ON players(position)',
        'CREATE INDEX IF NOT EXISTS idx_schedule_season ON schedule(season_id, game_day)',
        'CREATE INDEX IF NOT EXISTS idx_games_season ON games(season_id)',
        'CREATE INDEX IF NOT EXISTS idx_games_day ON games(season_id, game_day)',
        'CREATE INDEX IF NOT EXISTS idx_standings_season ON standings(season_id)',
        'CREATE INDEX IF NOT EXISTS idx_batting_season ON batting_stats(player_id, season_id)',
        'CREATE INDEX IF NOT EXISTS idx_batting_team ON batting_stats(team_id)',
        'CREATE INDEX IF NOT EXISTS idx_batting_team_season ON batting_stats(season_id, team_id)',
        'CREATE INDEX IF NOT EXISTS idx_pitching_season ON pitching_stats(player_id, season_id)',
        'CREATE INDEX IF NOT EXISTS idx_pitching_team ON pitching_stats(team_id)',
        'CREATE INDEX IF NOT EXISTS idx_pitching_team_season ON pitching_stats(season_id, team_id)',
        'CREATE INDEX IF NOT EXISTS idx_news_season ON news(season_id, game_day)',
        'CREATE INDEX IF NOT EXISTS idx_news_category ON news(category)',
        'CREATE INDEX IF NOT EXISTS idx_transactions_type ON transactions(type)',
        'CREATE INDEX IF NOT EXISTS idx_transactions_season ON transactions(season_id)',
    ]:
        c.execute(idx)
    
    conn.commit()
    
    # Migrations for existing databases
    try:
        c.execute('SELECT game_time FROM schedule LIMIT 1')
    except Exception:
        try:
            c.execute("ALTER TABLE schedule ADD COLUMN game_time TEXT DEFAULT '19:05'")
            conn.commit()
        except Exception:
            pass
    try:
        c.execute('SELECT game_date FROM schedule LIMIT 1')
    except Exception:
        try:
            c.execute("ALTER TABLE schedule ADD COLUMN game_date TEXT DEFAULT NULL")
            conn.commit()
        except Exception:
            pass
    try:
        c.execute('SELECT inning_scores FROM games LIMIT 1')
    except Exception:
        try:
            c.execute("ALTER TABLE games ADD COLUMN inning_scores TEXT DEFAULT NULL")
            conn.commit()
        except Exception:
            pass
    try:
        c.execute('SELECT dev_level FROM players LIMIT 1')
    except Exception:
        try:
            c.execute("ALTER TABLE players ADD COLUMN dev_level TEXT DEFAULT NULL")
            # Set existing minors to 'A' as default
            c.execute("UPDATE players SET dev_level = 'A' WHERE roster_status = 'minors' AND dev_level IS NULL")
            conn.commit()
        except Exception:
            pass
    
    conn.close()


# =========================================================================
# HELPER FUNCTIONS
# =========================================================================

def get_current_season(conn):
    return conn.execute('SELECT * FROM seasons WHERE is_current = 1').fetchone()

def get_team_roster(conn, team_id, active_only=True):
    q = 'SELECT * FROM players WHERE team_id = ?'
    if active_only:
        q += " AND is_active = 1 AND is_retired = 0 AND roster_status = 'active'"
    q += ' ORDER BY position, last_name'
    return conn.execute(q, (team_id,)).fetchall()

def get_standings(conn, season_id):
    return conn.execute('''
        SELECT s.*, t.name as team_name, t.abbreviation as team_abbr,
               t.budget, t.payroll,
               d.name as division_name, d.id as division_id,
               l.name as league_name, l.abbreviation as league_abbr
        FROM standings s
        JOIN teams t ON s.team_id = t.id
        JOIN divisions d ON t.division_id = d.id
        JOIN leagues l ON d.league_id = l.id
        WHERE s.season_id = ?
        ORDER BY s.wins DESC, s.losses ASC
    ''', (season_id,)).fetchall()

def update_standings_after_game(conn, game_id):
    g = conn.execute('SELECT * FROM games WHERE id = ?', (game_id,)).fetchone()
    if not g or not g['is_complete']:
        return
    sid = g['season_id']
    hid, aid = g['home_team_id'], g['away_team_id']
    hs, as_ = g['home_score'], g['away_score']
    home_won = hs > as_
    
    if home_won:
        conn.execute('UPDATE standings SET wins=wins+1, home_wins=home_wins+1, runs_scored=runs_scored+?, runs_allowed=runs_allowed+? WHERE season_id=? AND team_id=?', (hs, as_, sid, hid))
        conn.execute('UPDATE standings SET losses=losses+1, away_losses=away_losses+1, runs_scored=runs_scored+?, runs_allowed=runs_allowed+? WHERE season_id=? AND team_id=?', (as_, hs, sid, aid))
    else:
        conn.execute('UPDATE standings SET losses=losses+1, home_losses=home_losses+1, runs_scored=runs_scored+?, runs_allowed=runs_allowed+? WHERE season_id=? AND team_id=?', (hs, as_, sid, hid))
        conn.execute('UPDATE standings SET wins=wins+1, away_wins=away_wins+1, runs_scored=runs_scored+?, runs_allowed=runs_allowed+? WHERE season_id=? AND team_id=?', (as_, hs, sid, aid))

def compute_avg(h, ab): return round(h/ab, 3) if ab else .000
def compute_obp(h, bb, hbp, ab, sf): 
    denom = ab + bb + hbp + sf
    return round((h+bb+hbp)/denom, 3) if denom else .000
def compute_slg(tb, ab): return round(tb/ab, 3) if ab else .000
def compute_era(er, ip_outs): return round((er/(ip_outs/3))*9, 2) if ip_outs else 0.00
def compute_whip(bb, h, ip_outs): return round((bb+h)/(ip_outs/3), 2) if ip_outs else 0.00
def format_ip(outs):
    return f"{outs//3}.{outs%3}"

if __name__ == '__main__':
    init_db()
