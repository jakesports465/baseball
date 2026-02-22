"""
UBL League Setup
Initializes the 30-team league structure with proper divisions.
"""
from models import get_db, init_db

# All 30 UBL teams organized by division
LEAGUE_STRUCTURE = {
    'Gold League': {
        'abbreviation': 'GL',
        'divisions': {
            'GL East': [
                ('Aces', 'ACE', '#c41e3a', '#1a1a2e'),
                ('Phantoms', 'PHN', '#7b68ee', '#1a1a2e'),
                ('Polar Bear', 'PBR', '#e8e8e8', '#2c3e50'),
                ('Frogs', 'FRG', '#2ecc71', '#1a1a2e'),
                ('Mules', 'MUL', '#8b4513', '#f5deb3'),
            ],
            'GL Central': [
                ('Vipers', 'VIP', '#dc143c', '#000000'),
                ('Lumberjacks', 'LBJ', '#8b0000', '#deb887'),
                ('Machine', 'MCH', '#708090', '#c0c0c0'),
                ('No Sox', 'NSX', '#191970', '#ffffff'),
                ('Brewers', 'BRW', '#ffd700', '#00008b'),
            ],
            'GL West': [
                ('Armadillos', 'ARM', '#d2691e', '#f4a460'),
                ('Astronauts', 'AST', '#ff4500', '#000080'),
                ('Kaiju', 'KAI', '#800080', '#00ff00'),
                ('Gamblers', 'GMB', '#ffd700', '#006400'),
                ('Diablos', 'DIA', '#ff0000', '#8b0000'),
            ],
        }
    },
    'Silver League': {
        'abbreviation': 'SL',
        'divisions': {
            'SL East': [
                ('Pilots', 'PLT', '#4169e1', '#f0f0f0'),
                ('Dinos', 'DIN', '#228b22', '#8b4513'),
                ('Moose', 'MOO', '#8b4513', '#2f4f4f'),
                ('Aliens', 'ALN', '#00ff7f', '#191970'),
                ('Gators', 'GAT', '#006400', '#ffd700'),
            ],
            'SL Central': [
                ('Zombies', 'ZMB', '#556b2f', '#8b0000'),
                ('Ironworkers', 'IRN', '#b87333', '#36454f'),
                ('Badgers', 'BDG', '#cc0000', '#ffffff'),
                ('Hillbillies', 'HBL', '#deb887', '#8b4513'),
                ('North Star', 'NRS', '#4682b4', '#ffffff'),
            ],
            'SL West': [
                ('Beavers', 'BVR', '#d2691e', '#000000'),
                ('Sasquatch', 'SAS', '#2f4f4f', '#8b4513'),
                ('Earthquakes', 'EQK', '#ff8c00', '#8b0000'),
                ('Scorpions', 'SCR', '#ffd700', '#000000'),
                ('Yetis', 'YET', '#b0e0e6', '#ffffff'),
            ],
        }
    }
}

# City/ballpark data
TEAM_INFO = {
    'Aces': ('Las Vegas', 'Neon Diamond Stadium'),
    'Phantoms': ('Philadelphia', 'Liberty Bell Park'),
    'Polar Bear': ('Anchorage', 'Arctic Field'),
    'Frogs': ('Bayou City', 'Lily Pad Park'),
    'Mules': ('Kansas City', 'Trailhead Stadium'),
    'Vipers': ('Phoenix', 'Rattlesnake Arena'),
    'Lumberjacks': ('Portland', 'Timber Field'),
    'Machine': ('Detroit', 'Motor City Park'),
    'No Sox': ('Chicago', 'Barefoot Field'),
    'Brewers': ('Milwaukee', 'Barley Park'),
    'Armadillos': ('San Antonio', 'Shell Stadium'),
    'Astronauts': ('Houston', 'Orbit Field'),
    'Kaiju': ('Tokyo', 'Monster Dome'),
    'Gamblers': ('Atlantic City', 'Jackpot Park'),
    'Diablos': ('El Paso', 'Inferno Field'),
    'Pilots': ('Seattle', 'Cloud Nine Stadium'),
    'Dinos': ('Denver', 'Fossil Field'),
    'Moose': ('Minneapolis', 'Antler Park'),
    'Aliens': ('Roswell', 'Area 51 Field'),
    'Gators': ('Jacksonville', 'Swamp Park'),
    'Zombies': ('New Orleans', 'Voodoo Field'),
    'Ironworkers': ('Pittsburgh', 'Steel Yard'),
    'Badgers': ('Madison', 'Burrow Park'),
    'Hillbillies': ('Appalachia', 'Holler Field'),
    'North Star': ('Duluth', 'Aurora Stadium'),
    'Beavers': ('Vancouver', 'Cascadia Park'),
    'Sasquatch': ('Olympia', 'Bigfoot Field'),
    'Earthquakes': ('San Francisco', 'Fault Line Park'),
    'Scorpions': ('Tucson', 'Stinger Stadium'),
    'Yetis': ('Reykjavik', 'Glacier Park'),
}


def setup_league():
    """Create the full league structure in the database."""
    conn = get_db()
    
    # Check if already set up
    existing = conn.execute('SELECT COUNT(*) FROM teams').fetchone()[0]
    if existing > 0:
        print(f"League already set up ({existing} teams). Skipping.")
        conn.close()
        return
    
    for league_name, league_data in LEAGUE_STRUCTURE.items():
        # Create league
        conn.execute(
            'INSERT INTO leagues (name, abbreviation) VALUES (?, ?)',
            (league_name, league_data['abbreviation'])
        )
        league_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        
        for div_name, teams in league_data['divisions'].items():
            # Create division
            conn.execute(
                'INSERT INTO divisions (name, league_id) VALUES (?, ?)',
                (div_name, league_id)
            )
            div_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
            
            for team_name, abbr, primary, secondary in teams:
                city, ballpark = TEAM_INFO.get(team_name, ('', ''))
                conn.execute('''
                    INSERT INTO teams (name, abbreviation, division_id, 
                                      primary_color, secondary_color, city, ballpark)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (team_name, abbr, div_id, primary, secondary, city, ballpark))
                
                print(f"  Created {team_name} ({abbr}) in {div_name}")
    
    conn.commit()
    
    # Assign market-size budgets
    from finance import assign_team_budgets
    conn2 = get_db()
    assign_team_budgets(conn2)
    conn2.close()
    
    conn.close()
    print(f"\nLeague setup complete: 2 leagues, 6 divisions, 30 teams (budgets assigned)")


def create_season(year=2025):
    """Create a new season and initialize standings."""
    conn = get_db()
    
    existing = conn.execute('SELECT * FROM seasons WHERE year = ?', (year,)).fetchone()
    if existing:
        print(f"Season {year} already exists.")
        conn.close()
        return
    
    # Mark previous seasons as not current
    conn.execute('UPDATE seasons SET is_current = 0')
    
    conn.execute(
        'INSERT INTO seasons (year, phase, current_day, is_current) VALUES (?, ?, ?, ?)',
        (year, 'preseason', 0, 1)
    )
    season_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
    
    # Initialize standings for all 30 teams
    teams = conn.execute('SELECT id FROM teams').fetchall()
    for team in teams:
        conn.execute(
            'INSERT INTO standings (season_id, team_id) VALUES (?, ?)',
            (season_id, team['id'])
        )
    
    # Initialize batting and pitching stats for all active players
    players = conn.execute(
        'SELECT id, team_id FROM players WHERE is_active = 1 AND is_retired = 0 AND team_id IS NOT NULL'
    ).fetchall()
    for p in players:
        conn.execute(
            'INSERT OR IGNORE INTO batting_stats (player_id, season_id, team_id) VALUES (?, ?, ?)',
            (p['id'], season_id, p['team_id'])
        )
        conn.execute(
            'INSERT OR IGNORE INTO pitching_stats (player_id, season_id, team_id) VALUES (?, ?, ?)',
            (p['id'], season_id, p['team_id'])
        )
    
    conn.commit()
    
    # Calibrate league stat environment based on previous season
    try:
        from sim_engine import calibrate_league_environment
        calibrate_league_environment(conn, season_id)
    except Exception as e:
        print(f"  Note: league calibration skipped ({e})")
    
    conn.close()
    print(f"Season {year} created with standings initialized.")


if __name__ == '__main__':
    init_db()
    setup_league()
    create_season(2025)
