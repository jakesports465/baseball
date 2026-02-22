"""
UBL Playoff System
MLB-format postseason:
  - Wild Card Round: Best-of-3 (4 teams per league, seeds 3-6)
  - Division Series: Best-of-5 (4 teams per league)
  - Championship Series: Best-of-7 (2 teams per league)
  - World Series: Best-of-7 (GL champ vs SL champ)

Seeding:
  - 3 division winners (seeded 1-3 by record)
  - 3 wild cards (next best records, seeded 4-6)
  - #1 seed gets bye in WC round
  - #2 seed gets bye in WC round  
  - WC round: #3 vs #6, #4 vs #5
  - DS: #1 vs lowest remaining, #2 vs other
  - CS: DS winners
  - WS: GL champ vs SL champ
"""
import json
from models import get_db, get_current_season
from sim_engine import simulate_game
from stat_recorder import record_game


def determine_playoff_seeds(conn, season_id):
    """Determine the 12 playoff teams (6 per league) and their seeds."""
    
    # Get all standings with division info
    teams = conn.execute('''
        SELECT s.*, t.name, t.abbreviation, t.primary_color,
               d.id as div_id, d.name as div_name, d.league_id,
               l.abbreviation as league_abbr
        FROM standings s
        JOIN teams t ON s.team_id = t.id
        JOIN divisions d ON t.division_id = d.id
        JOIN leagues l ON d.league_id = l.id
        WHERE s.season_id = ?
        ORDER BY l.id, s.wins DESC, s.losses ASC
    ''', (season_id,)).fetchall()
    
    seeds = {}  # league_id -> list of {seed, team_id, team_name, wins, losses, ...}
    
    # Get unique league IDs
    league_ids = list(set(t['league_id'] for t in teams))
    league_ids.sort()
    
    for lid in league_ids:
        league_teams = [dict(t) for t in teams if t['league_id'] == lid]
        league_abbr = league_teams[0]['league_abbr']
        
        # Find 3 division winners
        div_ids = list(set(t['div_id'] for t in league_teams))
        div_winners = []
        wild_card_pool = []
        
        for did in div_ids:
            div_teams = sorted(
                [t for t in league_teams if t['div_id'] == did],
                key=lambda t: (-t['wins'], t['losses'])
            )
            if div_teams:
                winner = div_teams[0]
                winner['is_div_winner'] = True
                div_winners.append(winner)
                # Rest go to wild card pool
                for t in div_teams[1:]:
                    t['is_div_winner'] = False
                    wild_card_pool.append(t)
        
        # Sort division winners by record (best record = #1 seed)
        div_winners.sort(key=lambda t: (-t['wins'], t['losses']))
        
        # Sort wild card pool by record, take top 3
        wild_card_pool.sort(key=lambda t: (-t['wins'], t['losses']))
        wild_cards = wild_card_pool[:3]
        
        # Assign seeds
        seeded = []
        for i, t in enumerate(div_winners):
            seeded.append({
                'seed': i + 1,
                'team_id': t['team_id'],
                'team_name': t['name'],
                'abbreviation': t['abbreviation'],
                'primary_color': t['primary_color'],
                'wins': t['wins'],
                'losses': t['losses'],
                'div_name': t['div_name'],
                'is_div_winner': True,
                'league_id': lid,
                'league_abbr': league_abbr,
            })
        
        for i, t in enumerate(wild_cards):
            seeded.append({
                'seed': len(div_winners) + i + 1,
                'team_id': t['team_id'],
                'team_name': t['name'],
                'abbreviation': t['abbreviation'],
                'primary_color': t['primary_color'],
                'wins': t['wins'],
                'losses': t['losses'],
                'div_name': t['div_name'],
                'is_div_winner': False,
                'league_id': lid,
                'league_abbr': league_abbr,
            })
        
        seeds[lid] = seeded
    
    return seeds


def initialize_playoffs(conn, season_id):
    """Set up playoff bracket and store in database."""
    seeds = determine_playoff_seeds(conn, season_id)
    
    # Clear existing playoff data for this season
    conn.execute('DELETE FROM playoff_series WHERE season_id = ?', (season_id,))
    
    for lid, seeded in seeds.items():
        league_abbr = seeded[0]['league_abbr']
        
        # Wild Card Round (Best-of-3)
        # #3 vs #6 (3 has home advantage)
        # #4 vs #5 (4 has home advantage)
        if len(seeded) >= 6:
            conn.execute('''
                INSERT INTO playoff_series (season_id, round, league_id, 
                    home_team_id, away_team_id, home_seed, away_seed,
                    series_length, home_wins, away_wins)
                VALUES (?, 'wild_card', ?, ?, ?, ?, ?, 3, 0, 0)
            ''', (season_id, lid, 
                  seeded[2]['team_id'], seeded[5]['team_id'],
                  seeded[2]['seed'], seeded[5]['seed']))
            
            conn.execute('''
                INSERT INTO playoff_series (season_id, round, league_id,
                    home_team_id, away_team_id, home_seed, away_seed,
                    series_length, home_wins, away_wins)
                VALUES (?, 'wild_card', ?, ?, ?, ?, ?, 3, 0, 0)
            ''', (season_id, lid,
                  seeded[3]['team_id'], seeded[4]['team_id'],
                  seeded[3]['seed'], seeded[4]['seed']))
    
    # Update season phase
    conn.execute('UPDATE seasons SET phase = ? WHERE id = ?', ('playoffs', season_id))
    conn.commit()
    
    # Record division champions
    for lid, seeded in seeds.items():
        for s in seeded:
            if s.get('is_div_winner'):
                existing = conn.execute(
                    'SELECT id FROM awards WHERE season_id=? AND award_type=? AND team_id=?',
                    (season_id, 'division_champion', s['team_id'])
                ).fetchone()
                if not existing:
                    conn.execute('''INSERT INTO awards (season_id, award_type, team_id)
                        VALUES (?, 'division_champion', ?)''', (season_id, s['team_id']))
    conn.commit()
    
    # Generate news
    for lid, seeded in seeds.items():
        league_abbr = seeded[0]['league_abbr']
        names = ', '.join(s['team_name'] for s in seeded)
        conn.execute('''
            INSERT INTO news (season_id, game_day, headline, category)
            VALUES (?, 999, ?, 'playoffs')
        ''', (season_id, f"{league_abbr} Playoff Field Set: {names}"))
    
    conn.commit()
    return seeds


def get_playoff_bracket(conn, season_id):
    """Get the full playoff bracket state."""
    series = conn.execute('''
        SELECT ps.*, 
               ht.name as home_name, ht.abbreviation as home_abbr, ht.primary_color as home_color,
               at.name as away_name, at.abbreviation as away_abbr, at.primary_color as away_color,
               l.abbreviation as league_abbr
        FROM playoff_series ps
        JOIN teams ht ON ps.home_team_id = ht.id
        JOIN teams at ON ps.away_team_id = at.id
        LEFT JOIN leagues l ON ps.league_id = l.id
        WHERE ps.season_id = ?
        ORDER BY ps.round, ps.league_id, ps.id
    ''', (season_id,)).fetchall()
    
    bracket = {
        'wild_card': [],
        'division_series': [],
        'championship_series': [],
        'world_series': [],
    }
    
    for s in series:
        bracket[s['round']].append(dict(s))
    
    return bracket


def simulate_playoff_game(conn, series, season_id, quick=False):
    """Simulate one game in a playoff series."""
    # Determine home team for this game
    total_games = series['home_wins'] + series['away_wins']
    # Home team gets games 1, 2, 5, 7 in best-of-7; games 1, 2 in best-of-3; games 1, 2, 5 in best-of-5
    if series['series_length'] == 3:
        home_games = {0, 1}  # Games 1, 2
    elif series['series_length'] == 5:
        home_games = {0, 1, 4}  # Games 1, 2, 5
    else:  # 7
        home_games = {0, 1, 5, 6}  # Games 1, 2, 6, 7
    
    is_home = total_games in home_games
    
    if is_home:
        home_id = series['home_team_id']
        away_id = series['away_team_id']
    else:
        home_id = series['away_team_id']
        away_id = series['home_team_id']
    
    # Get rosters
    home_roster = conn.execute(
        "SELECT * FROM players WHERE team_id=? AND is_active=1 AND is_retired=0 AND roster_status='active'", (home_id,)
    ).fetchall()
    away_roster = conn.execute(
        "SELECT * FROM players WHERE team_id=? AND is_active=1 AND is_retired=0 AND roster_status='active'", (away_id,)
    ).fetchall()
    
    home_name = conn.execute('SELECT name FROM teams WHERE id=?', (home_id,)).fetchone()['name']
    away_name = conn.execute('SELECT name FROM teams WHERE id=?', (away_id,)).fetchone()['name']
    
    # Simulate (use total_games as game_day for rotation)
    result = simulate_game([dict(r) for r in home_roster], [dict(r) for r in away_roster], quick=quick, game_day=total_games)
    
    # Record game
    game_id = record_game(
        conn, season_id, None, home_id, away_id, 999, result,
        home_name, away_name, is_playoff=1
    )
    
    # Update series wins
    if result['home_score'] > result['away_score']:
        # Home team of this game won
        if home_id == series['home_team_id']:
            conn.execute('UPDATE playoff_series SET home_wins = home_wins + 1 WHERE id = ?', (series['id'],))
        else:
            conn.execute('UPDATE playoff_series SET away_wins = away_wins + 1 WHERE id = ?', (series['id'],))
    else:
        if away_id == series['home_team_id']:
            conn.execute('UPDATE playoff_series SET home_wins = home_wins + 1 WHERE id = ?', (series['id'],))
        else:
            conn.execute('UPDATE playoff_series SET away_wins = away_wins + 1 WHERE id = ?', (series['id'],))
    
    # Check if series is over
    wins_needed = (series['series_length'] // 2) + 1
    updated = conn.execute('SELECT * FROM playoff_series WHERE id = ?', (series['id'],)).fetchone()
    
    if updated['home_wins'] >= wins_needed:
        conn.execute('UPDATE playoff_series SET winner_team_id = ?, is_complete = 1 WHERE id = ?',
                    (updated['home_team_id'], series['id']))
        winner_name = conn.execute('SELECT name FROM teams WHERE id=?', (updated['home_team_id'],)).fetchone()['name']
        loser_name = conn.execute('SELECT name FROM teams WHERE id=?', (updated['away_team_id'],)).fetchone()['name']
        conn.execute('''
            INSERT INTO news (season_id, game_day, headline, category, related_team_id)
            VALUES (?, 999, ?, 'playoffs', ?)
        ''', (season_id, 
              f"{winner_name} Eliminate {loser_name}, Win Series {updated['home_wins']}-{updated['away_wins']}",
              updated['home_team_id']))
    elif updated['away_wins'] >= wins_needed:
        conn.execute('UPDATE playoff_series SET winner_team_id = ?, is_complete = 1 WHERE id = ?',
                    (updated['away_team_id'], series['id']))
        winner_name = conn.execute('SELECT name FROM teams WHERE id=?', (updated['away_team_id'],)).fetchone()['name']
        loser_name = conn.execute('SELECT name FROM teams WHERE id=?', (updated['home_team_id'],)).fetchone()['name']
        conn.execute('''
            INSERT INTO news (season_id, game_day, headline, category, related_team_id)
            VALUES (?, 999, ?, 'playoffs', ?)
        ''', (season_id,
              f"{winner_name} Eliminate {loser_name}, Win Series {updated['away_wins']}-{updated['home_wins']}",
              updated['away_team_id']))
    
    conn.commit()
    return game_id, result


def advance_playoff_round(conn, season_id):
    """Check if current round is complete and set up next round."""
    bracket = get_playoff_bracket(conn, season_id)
    seeds_data = determine_playoff_seeds(conn, season_id)
    
    # Check Wild Card round
    wc_series = bracket['wild_card']
    if wc_series and all(s['winner_team_id'] for s in wc_series):
        # WC round complete - check if DS already exists
        if not bracket['division_series']:
            _setup_division_series(conn, season_id, seeds_data, wc_series)
            return 'division_series'
    
    # Check Division Series
    ds_series = bracket['division_series']
    if ds_series and all(s['winner_team_id'] for s in ds_series):
        if not bracket['championship_series']:
            _setup_championship_series(conn, season_id, ds_series)
            return 'championship_series'
    
    # Check Championship Series
    cs_series = bracket['championship_series']
    if cs_series and all(s['winner_team_id'] for s in cs_series):
        if not bracket['world_series']:
            # Record league (pennant) champions
            for s in cs_series:
                winner_id = s['winner_team_id']
                existing = conn.execute(
                    'SELECT id FROM awards WHERE season_id=? AND award_type=? AND team_id=?',
                    (season_id, 'league_champion', winner_id)
                ).fetchone()
                if not existing:
                    conn.execute('''INSERT INTO awards (season_id, award_type, team_id)
                        VALUES (?, 'league_champion', ?)''', (season_id, winner_id))
                    winner_name = conn.execute('SELECT name FROM teams WHERE id=?', (winner_id,)).fetchone()['name']
                    league_name = ''
                    if s.get('league_abbr'):
                        league_name = s['league_abbr']
                    else:
                        l = conn.execute('SELECT abbreviation FROM leagues WHERE id=?', (s['league_id'],)).fetchone()
                        league_name = l['abbreviation'] if l else ''
                    conn.execute('''INSERT INTO news (season_id, game_day, headline, category, related_team_id)
                        VALUES (?, 999, ?, 'playoffs', ?)''',
                        (season_id, f"{winner_name} Win the {league_name} Pennant!", winner_id))
                conn.commit()
            _setup_world_series(conn, season_id, cs_series)
            return 'world_series'
    
    # Check World Series
    ws_series = bracket['world_series']
    if ws_series and all(s['winner_team_id'] for s in ws_series):
        # Season over!
        winner_id = ws_series[0]['winner_team_id']
        winner_name = conn.execute('SELECT name FROM teams WHERE id=?', (winner_id,)).fetchone()['name']
        
        # Prevent duplicate championship news
        existing_news = conn.execute(
            'SELECT id FROM news WHERE season_id=? AND category=?',
            (season_id, 'championship')
        ).fetchone()
        if not existing_news:
            conn.execute('''
                INSERT INTO news (season_id, game_day, headline, category, related_team_id)
                VALUES (?, 999, ?, 'championship', ?)
            ''', (season_id, f"🏆 {winner_name} WIN THE WORLD SERIES! 🏆", winner_id))
        
        # Record award (avoid duplicate)
        existing = conn.execute(
            'SELECT id FROM awards WHERE season_id=? AND award_type=?',
            (season_id, 'world_series_champion')
        ).fetchone()
        if not existing:
            conn.execute('''
                INSERT INTO awards (season_id, award_type, team_id)
                VALUES (?, 'world_series_champion', ?)
            ''', (season_id, winner_id))
        
        conn.execute('UPDATE seasons SET phase = ? WHERE id = ?', ('offseason', season_id))
        conn.commit()
        return 'champion'
    
    return None


def _setup_division_series(conn, season_id, seeds_data, wc_series):
    """Create Division Series matchups after Wild Card round."""
    for lid, seeded in seeds_data.items():
        # Get WC winners for this league
        league_wc = [s for s in wc_series if s['league_id'] == lid]
        wc_winners = []
        for s in league_wc:
            winner_id = s['winner_team_id']
            # Figure out the seed of the winner
            if winner_id == s['home_team_id']:
                wc_winners.append({'team_id': winner_id, 'seed': s['home_seed']})
            else:
                wc_winners.append({'team_id': winner_id, 'seed': s['away_seed']})
        
        # Seeds 1 and 2 had byes
        seed1 = seeded[0]
        seed2 = seeded[1]
        
        # #1 plays lowest remaining seed, #2 plays other
        wc_winners.sort(key=lambda w: -w['seed'])  # Higher seed (worse) first
        
        # DS1: #1 vs lowest remaining seed
        conn.execute('''
            INSERT INTO playoff_series (season_id, round, league_id,
                home_team_id, away_team_id, home_seed, away_seed,
                series_length, home_wins, away_wins)
            VALUES (?, 'division_series', ?, ?, ?, ?, ?, 5, 0, 0)
        ''', (season_id, lid, seed1['team_id'], wc_winners[0]['team_id'],
              seed1['seed'], wc_winners[0]['seed']))
        
        # DS2: #2 vs other WC winner
        conn.execute('''
            INSERT INTO playoff_series (season_id, round, league_id,
                home_team_id, away_team_id, home_seed, away_seed,
                series_length, home_wins, away_wins)
            VALUES (?, 'division_series', ?, ?, ?, ?, ?, 5, 0, 0)
        ''', (season_id, lid, seed2['team_id'], wc_winners[1]['team_id'],
              seed2['seed'], wc_winners[1]['seed']))
    
    conn.commit()


def _setup_championship_series(conn, season_id, ds_series):
    """Create Championship Series matchups."""
    # Group DS winners by league
    from collections import defaultdict
    league_winners = defaultdict(list)
    
    for s in ds_series:
        winner_id = s['winner_team_id']
        if winner_id == s['home_team_id']:
            seed = s['home_seed']
        else:
            seed = s['away_seed']
        league_winners[s['league_id']].append({
            'team_id': winner_id, 'seed': seed
        })
    
    for lid, winners in league_winners.items():
        winners.sort(key=lambda w: w['seed'])  # Lower seed = home team
        if len(winners) >= 2:
            conn.execute('''
                INSERT INTO playoff_series (season_id, round, league_id,
                    home_team_id, away_team_id, home_seed, away_seed,
                    series_length, home_wins, away_wins)
                VALUES (?, 'championship_series', ?, ?, ?, ?, ?, 7, 0, 0)
            ''', (season_id, lid, winners[0]['team_id'], winners[1]['team_id'],
                  winners[0]['seed'], winners[1]['seed']))
    
    conn.commit()


def _setup_world_series(conn, season_id, cs_series):
    """Create World Series matchup."""
    winners = []
    for s in cs_series:
        winner_id = s['winner_team_id']
        # Get wins for seeding (better regular season record = home)
        w = conn.execute('SELECT wins FROM standings WHERE team_id=? AND season_id=?',
                        (winner_id, season_id)).fetchone()
        winners.append({
            'team_id': winner_id,
            'league_id': s['league_id'],
            'wins': w['wins'] if w else 0,
        })
    
    winners.sort(key=lambda w: -w['wins'])  # Better record = home
    
    if len(winners) >= 2:
        conn.execute('''
            INSERT INTO playoff_series (season_id, round, league_id,
                home_team_id, away_team_id, home_seed, away_seed,
                series_length, home_wins, away_wins)
            VALUES (?, 'world_series', NULL, ?, ?, 1, 2, 7, 0, 0)
        ''', (season_id, winners[0]['team_id'], winners[1]['team_id']))
    
    conn.commit()


def get_current_active_series(conn, season_id):
    """Get all active (incomplete) series."""
    return conn.execute('''
        SELECT ps.*,
               ht.name as home_name, ht.abbreviation as home_abbr, ht.primary_color as home_color,
               at.name as away_name, at.abbreviation as away_abbr, at.primary_color as away_color,
               l.abbreviation as league_abbr
        FROM playoff_series ps
        JOIN teams ht ON ps.home_team_id = ht.id
        JOIN teams at ON ps.away_team_id = at.id
        LEFT JOIN leagues l ON ps.league_id = l.id
        WHERE ps.season_id = ? AND ps.winner_team_id IS NULL
        ORDER BY ps.id
    ''', (season_id,)).fetchall()


def get_world_series_champion(conn, season_id):
    """Get the World Series champion if exists."""
    ws = conn.execute('''
        SELECT ps.winner_team_id, t.name, t.abbreviation, t.primary_color
        FROM playoff_series ps
        JOIN teams t ON ps.winner_team_id = t.id
        WHERE ps.season_id = ? AND ps.round = 'world_series' AND ps.winner_team_id IS NOT NULL
    ''', (season_id,)).fetchone()
    return ws
