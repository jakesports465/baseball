"""
UBL Injuries & Playoff Picture System
- Random injuries during games
- DL stints with recovery tracking
- Emergency callups from minors
- Playoff clinch numbers / wild card race
"""
import random
import math


# =========================================================================
# INJURY TYPES & DURATIONS
# =========================================================================

INJURIES = {
    # (type, min_days, max_days, severity)
    'minor': [
        ("Mild hamstring strain", 3, 7, "day-to-day"),
        ("Bruised hand", 2, 5, "day-to-day"),
        ("Back tightness", 3, 7, "day-to-day"),
        ("Neck stiffness", 2, 5, "day-to-day"),
        ("Mild groin strain", 3, 8, "day-to-day"),
        ("Jammed finger", 2, 6, "day-to-day"),
        ("Mild quad strain", 3, 7, "day-to-day"),
        ("Foot soreness", 3, 6, "day-to-day"),
    ],
    'moderate': [
        ("Hamstring strain", 10, 21, "10-day DL"),
        ("Oblique strain", 12, 25, "10-day DL"),
        ("Calf strain", 10, 20, "10-day DL"),
        ("Shoulder inflammation", 10, 21, "10-day DL"),
        ("Ankle sprain", 10, 18, "10-day DL"),
        ("Wrist sprain", 10, 20, "10-day DL"),
        ("Groin strain", 12, 22, "10-day DL"),
        ("Forearm tightness", 10, 21, "10-day DL"),
        ("Hip flexor strain", 12, 25, "10-day DL"),
        ("Knee inflammation", 10, 20, "10-day DL"),
    ],
    'severe': [
        ("Torn UCL", 45, 60, "60-day DL"),
        ("Broken hand", 30, 50, "60-day DL"),
        ("Torn meniscus", 30, 55, "60-day DL"),
        ("Rotator cuff strain", 35, 60, "60-day DL"),
        ("Fractured rib", 30, 45, "60-day DL"),
        ("High ankle sprain", 25, 45, "60-day DL"),
        ("Stress fracture (foot)", 30, 55, "60-day DL"),
        ("Torn labrum", 40, 60, "60-day DL"),
    ],
}


def roll_injury(player, game_day, season_year=None):
    """Check if a player gets injured during a game. Returns injury dict or None."""
    # Base injury chance per game: ~0.6% per player
    # Durability attribute reduces this significantly
    durability = player.get('durability', 75)
    base_chance = 0.006
    
    # Durability modifier: 100 dur = 0.5x chance, 50 dur = 1.5x, 30 dur = 2x
    dur_mod = 2.0 - (durability / 100) * 1.5
    chance = base_chance * max(0.3, dur_mod)
    
    # Older players get hurt more
    birth_year = player.get('birth_year', 2000)
    if season_year:
        age = season_year - birth_year
    else:
        age = 28  # safe default if year unknown
    if age >= 35:
        chance *= 1.5
    elif age >= 32:
        chance *= 1.2
    
    if random.random() >= chance:
        return None
    
    # Determine severity
    sev_roll = random.random()
    if sev_roll < 0.55:
        severity = 'minor'
    elif sev_roll < 0.90:
        severity = 'moderate'
    else:
        severity = 'severe'
    
    injury_type, min_d, max_d, dl_type = random.choice(INJURIES[severity])
    days = random.randint(min_d, max_d)
    
    return {
        'injury_type': injury_type,
        'days': days,
        'severity': severity,
        'dl_type': dl_type,
        'player_id': player['id'],
        'player_name': f"{player['first_name']} {player['last_name']}",
        'position': player.get('position', '?'),
        'overall': player.get('overall', 50),
    }


def process_injuries_for_game(conn, season_id, game_day, home_team_id, away_team_id):
    """Check for injuries in both teams after a game. Returns list of injury events."""
    injuries = []
    
    # Get current season year for accurate age calculation
    season_row = conn.execute('SELECT year FROM seasons WHERE id = ?', (season_id,)).fetchone()
    season_year = season_row['year'] if season_row else None
    
    for team_id in [home_team_id, away_team_id]:
        # Get active (non-injured) players who played
        players = conn.execute('''
            SELECT * FROM players 
            WHERE team_id = ? AND is_active = 1 AND is_retired = 0 
            AND roster_status = 'active' AND (injury_days IS NULL OR injury_days <= 0)
        ''', (team_id,)).fetchall()
        
        team_name = conn.execute('SELECT name FROM teams WHERE id = ?', (team_id,)).fetchone()['name']
        
        for p in players:
            inj = roll_injury(dict(p), game_day, season_year=season_year)
            if inj:
                inj['team_id'] = team_id
                inj['team_name'] = team_name
                
                if inj['severity'] == 'minor':
                    # Day-to-day: just track days, don't change roster status
                    conn.execute('''
                        UPDATE players SET injury_type = ?, injury_days = ?
                        WHERE id = ?
                    ''', (inj['injury_type'], inj['days'], inj['player_id']))
                else:
                    # Moderate/Severe: put on DL
                    conn.execute('''
                        UPDATE players SET injury_type = ?, injury_days = ?, 
                        roster_status = 'injured'
                        WHERE id = ?
                    ''', (inj['injury_type'], inj['days'], inj['player_id']))
                
                injuries.append(inj)
    
    return injuries


def recover_injuries(conn, game_day):
    """Reduce injury days by 1 for all injured players. Return list of recovered."""
    recovered = []
    
    # Decrement injury days for DL players
    conn.execute('UPDATE players SET injury_days = injury_days - 1 WHERE injury_days > 0 AND roster_status = "injured"')
    
    # Also decrement day-to-day injuries (active players with injury_days > 0)
    conn.execute('UPDATE players SET injury_days = injury_days - 1 WHERE injury_days > 0 AND roster_status = "active" AND injury_type IS NOT NULL')
    
    # Find DL players who are done
    healed = conn.execute('''
        SELECT p.*, t.name as team_name FROM players p
        LEFT JOIN teams t ON p.team_id = t.id
        WHERE p.injury_days <= 0 AND p.roster_status = 'injured'
    ''').fetchall()
    
    for p in healed:
        conn.execute('''
            UPDATE players SET injury_type = NULL, injury_days = 0,
            roster_status = 'active'
            WHERE id = ?
        ''', (p['id'],))
        recovered.append({
            'player_name': f"{p['first_name']} {p['last_name']}",
            'position': p['position'],
            'overall': p['overall'],
            'team_name': p['team_name'] or 'Free Agent',
            'team_id': p['team_id'],
        })
    
    # Clear day-to-day injuries that have healed
    conn.execute('''
        UPDATE players SET injury_type = NULL, injury_days = 0
        WHERE injury_days <= 0 AND roster_status = 'active' AND injury_type IS NOT NULL
    ''')
    
    return recovered


def emergency_callup(conn, team_id, position_needed=None):
    """Call up best available minor leaguer for a team. Returns callup info or None."""
    # Get minor league players for this team
    if position_needed:
        is_pitcher_pos = position_needed in ('SP', 'RP', 'CL')
        if is_pitcher_pos:
            minors = conn.execute('''
                SELECT * FROM players 
                WHERE team_id = ? AND roster_status = 'minors' 
                AND is_active = 1 AND is_retired = 0
                AND position IN ('SP', 'RP', 'CL')
                ORDER BY overall DESC LIMIT 1
            ''', (team_id,)).fetchone()
        else:
            minors = conn.execute('''
                SELECT * FROM players 
                WHERE team_id = ? AND roster_status = 'minors' 
                AND is_active = 1 AND is_retired = 0
                AND position NOT IN ('SP', 'RP', 'CL')
                ORDER BY overall DESC LIMIT 1
            ''', (team_id,)).fetchone()
    
    if not minors:
        # Try any minor leaguer
        minors = conn.execute('''
            SELECT * FROM players 
            WHERE team_id = ? AND roster_status = 'minors' 
            AND is_active = 1 AND is_retired = 0
            ORDER BY overall DESC LIMIT 1
        ''', (team_id,)).fetchone()
    
    if not minors:
        return None
    
    conn.execute("UPDATE players SET roster_status = 'active' WHERE id = ?", (minors['id'],))
    
    team_name_row = conn.execute('SELECT name FROM teams WHERE id = ?', (team_id,)).fetchone()
    
    return {
        'player_name': f"{minors['first_name']} {minors['last_name']}",
        'position': minors['position'],
        'overall': minors['overall'],
        'player_id': minors['id'],
        'team_id': team_id,
        'team_name': team_name_row['name'] if team_name_row else '',
    }


def _injury_position_label(pos):
    """Human-readable position group for headlines."""
    labels = {
        'SP': 'ace', 'RP': 'reliever', 'CL': 'closer',
        'C': 'catcher', '1B': 'first baseman', '2B': 'second baseman',
        '3B': 'third baseman', 'SS': 'shortstop',
        'LF': 'outfielder', 'CF': 'center fielder', 'RF': 'outfielder',
        'DH': 'designated hitter',
    }
    return labels.get(pos, 'player')

def _is_pitcher(pos):
    return pos in ('SP', 'RP', 'CL')


def generate_injury_news(conn, season_id, game_day, injuries, recoveries, callups):
    """Generate news headlines for injuries, recoveries, and callups."""
    
    for inj in injuries:
        severity = inj.get('severity', 'minor')
        name = inj['player_name']
        team = inj['team_name']
        injury = inj['injury_type']
        days = inj['days']
        pos = inj.get('position', '')
        ovr = inj.get('overall', 50)
        pos_label = _injury_position_label(pos)
        pitcher = _is_pitcher(pos)
        star = ovr >= 75
        
        if severity == 'minor':
            # Minor injuries now make news sometimes (star players, pitchers)
            if star or (pitcher and random.random() < 0.4):
                minor_star_templates = [
                    f"Concern: {name} Exits Game with {injury}, Listed Day-to-Day",
                    f"{team} Hold Breath as {name} Leaves with {injury}",
                    f"Day-to-Day: {name} Dealing with {injury}, Could Miss Time",
                    f"{name} Pulled from Lineup — {injury} Being Evaluated",
                    f"Scare for {team}: {name} Day-to-Day ({injury})",
                ]
                conn.execute('''
                    INSERT INTO news (season_id, game_day, headline, category, related_team_id)
                    VALUES (?, ?, ?, 'injury', ?)
                ''', (season_id, game_day, random.choice(minor_star_templates), inj.get('team_id')))
            continue
        
        if severity == 'severe':
            base_templates = [
                f"BREAKING: {name} Placed on 60-Day DL — {injury}",
                f"Devastating Blow: {team} Lose {name} ({injury}) for {days} Days",
                f"Season in Jeopardy: {name} Suffers {injury}",
                f"DISASTER: {name} Out Long-Term with {injury}",
                f"Crushing News: {name} Headed to 60-Day DL ({injury})",
                f"{name} Facing Extended Absence After {injury} Diagnosis",
                f"{team} Dealt Major Blow as {name} Goes Down with {injury}",
                f"Gut Punch for {team}: {name} Out {days}+ Days ({injury})",
                f"REPORT: {name} Expected to Miss Rest of Season ({injury})",
                f"{team}'s Worst Nightmare — {name} Suffers {injury}",
            ]
            if star:
                base_templates.extend([
                    f"BREAKING: Star {pos_label} {name} Done for Extended Period — {injury}",
                    f"Franchise Shaken: {name} to Miss Significant Time with {injury}",
                    f"{team} Face Uphill Battle Without {name} ({injury})",
                    f"All-Star {name} Lands on 60-Day DL; {team} in Scramble Mode",
                    f"'{team} Will Rally' — Club Reacts to {name}'s {injury}",
                ])
            if pitcher:
                base_templates.extend([
                    f"Rotation Gutted: {name} Out with {injury}, {team} Seek Replacement",
                    f"Pitching Staff Takes Massive Hit as {name} Suffers {injury}",
                    f"{team} Scramble for Arms After {name}'s {injury} Diagnosis",
                    f"Mound Emergency: {name} ({injury}) Leaves Huge Void in {team} Staff",
                ])
            else:
                base_templates.extend([
                    f"Lineup Blow: {team} Lose {pos_label} {name} to {injury}",
                    f"{team}'s Offense Takes Hit — {name} Shelved with {injury}",
                    f"Gaping Hole: {team} Must Replace {name} at {pos} After {injury}",
                ])
            templates = base_templates
            
        elif severity == 'moderate':
            base_templates = [
                f"{name} Headed to 10-Day DL with {injury}",
                f"{team}'s {name} Out {days} Days ({injury})",
                f"Injury Update: {name} to Miss Time with {injury}",
                f"{name} Placed on Injured List — {injury} ({days} Days)",
                f"{team} Place {name} on 10-Day DL ({injury})",
                f"IL Stint: {name} Sidelined {days} Days with {injury}",
                f"{name} ({pos}) Headed to IL; {team} Roster Move Incoming",
                f"Setback for {team}: {name} Out with {injury}",
                f"{name} to Miss {days} Days After {injury} Flares Up",
                f"DL Move: {team} Shelve {name} ({injury})",
            ]
            if star:
                base_templates.extend([
                    f"Concern in {team} Camp: {name} to DL with {injury}",
                    f"{team} Anxious as {name} Hits Injured List ({injury})",
                    f"Key Loss: {name} Out {days} Days, {team} Must Adjust",
                    f"Report: {team} 'Optimistic' About {name}'s {injury} Recovery Timeline",
                ])
            if pitcher:
                base_templates.extend([
                    f"{team} Down an Arm: {name} to IL with {injury}",
                    f"Rotation Shuffle as {name} Hits DL ({injury}, ~{days} Days)",
                    f"Bullpen Adjustment: {name} Out {days} Days with {injury}",
                ])
            else:
                base_templates.extend([
                    f"Lineup Shakeup: {team} Lose {name} ({injury}, {days} Days)",
                    f"{team} Without {pos_label} {name} for ~{days} Days",
                ])
            templates = base_templates
        else:
            templates = [
                f"{name} Day-to-Day with {injury}",
                f"Minor Setback: {name} Dealing with {injury}",
                f"{name} ({pos}) Listed Day-to-Day: {injury}",
                f"{team}: {name} Expected Back Soon ({injury})",
                f"Not Serious: {name}'s {injury} Considered Minor",
                f"{name} Held Out of Lineup — {injury}",
            ]
        
        conn.execute('''
            INSERT INTO news (season_id, game_day, headline, category, related_team_id)
            VALUES (?, ?, ?, 'injury', ?)
        ''', (season_id, game_day, random.choice(templates), inj.get('team_id')))
    
    # ---- RECOVERY HEADLINES ----
    for rec in recoveries:
        name = rec['player_name']
        team = rec['team_name']
        pos = rec.get('position', '')
        ovr = rec.get('overall', 50)
        pos_label = _injury_position_label(pos)
        pitcher = _is_pitcher(pos)
        star = ovr >= 75
        
        base_templates = [
            f"{name} Activated from Injured List — Returns to {team}",
            f"Welcome Back: {name} Cleared to Play for {team}",
            f"{name} ({pos}) Off the DL, Rejoins {team}",
            f"Green Light: {name} Returns to {team} Lineup",
            f"{name} Back in Action After IL Stint",
            f"{team} Get {name} Back — Activated from Injured List",
            f"Healthy Again: {name} Rejoins {team} Roster",
            f"ROSTER MOVE: {team} Activate {name} from DL",
            f"{name} Ready to Roll — Returns to {team} After Recovery",
            f"Reinforcements: {team} Welcome Back {name}",
        ]
        if star:
            base_templates.extend([
                f"Boost for {team}: Star {pos_label} {name} Returns from DL",
                f"Just What {team} Needed — {name} Back and Healthy",
                f"Cavalry Arrives: {name} Cleared, {team} Get Major Reinforcement",
                f"'{name} Looks Great' — Star Clears Rehab, Returns to {team}",
                f"Big Return: {name} Activated, {team} Back at Full Strength",
            ])
        if pitcher:
            base_templates.extend([
                f"{team} Rotation Gets Boost as {name} Returns from IL",
                f"Pitching Reinforcement: {name} Activated, Rejoins {team} Staff",
                f"Arm Strength: {name} Back on the Mound for {team}",
            ])
        else:
            base_templates.extend([
                f"{team} Lineup Gets Deeper with {name}'s Return",
                f"Bat Returns: {name} Back in {team} Order After DL Stint",
            ])
        
        conn.execute('''
            INSERT INTO news (season_id, game_day, headline, category, related_team_id)
            VALUES (?, ?, ?, 'injury', ?)
        ''', (season_id, game_day, random.choice(base_templates), rec.get('team_id')))
    
    # ---- CALLUP HEADLINES ----
    for cu in callups:
        name = cu['player_name']
        team_name = cu.get('team_name', '')
        pos = cu.get('position', '')
        ovr = cu.get('overall', 50)
        pos_label = _injury_position_label(pos)
        
        base_templates = [
            f"Emergency Callup: {name} ({pos}, {ovr} OVR) Promoted from Minors",
            f"{name} Gets the Call — Promoted to Fill Roster Spot",
            f"CALLUP: {name} ({pos}) Joins {team_name} from Development Pool",
            f"Fresh Face: {name} Earns Promotion to {team_name}",
            f"{team_name} Promote {name} ({pos}) to Active Roster",
            f"Roster Move: {name} Called Up by {team_name} ({ovr} OVR)",
            f"Opportunity Knocks: {name} Gets Shot with {team_name}",
            f"Next Man Up: {name} ({pos}) Promoted After Injury Opens Spot",
        ]
        if ovr >= 65:
            base_templates.extend([
                f"Top Prospect {name} ({ovr} OVR) Gets Long-Awaited Callup to {team_name}",
                f"The Future is Now: {team_name} Promote Highly-Rated {name}",
                f"Can't-Miss Prospect {name} Arrives — {team_name} Fans Buzzing",
            ])
        elif ovr < 45:
            base_templates.extend([
                f"Depth Move: {team_name} Call Up {name} ({pos}) to Plug Roster Hole",
                f"{team_name} Reaching Deep — {name} Gets Emergency Nod",
            ])
        
        conn.execute('''
            INSERT INTO news (season_id, game_day, headline, category, related_team_id)
            VALUES (?, ?, ?, 'promotion', ?)
        ''', (season_id, game_day, random.choice(base_templates), cu.get('team_id')))


# =========================================================================
# PLAYOFF PICTURE CALCULATIONS
# =========================================================================

def compute_playoff_picture(conn, season_id):
    """Compute magic numbers, clinch status, and wild card race.
    
    Returns dict with:
        - divisions: {div_id: {leader, teams, magic_numbers}}
        - wild_cards: {league_name: [teams ranked by WC position]}
        - clinched: [team_ids that have clinched]
        - eliminated: [team_ids that are eliminated]
    """
    standings = conn.execute('''
        SELECT s.*, t.name as team_name, t.abbreviation as team_abbr,
               t.id as team_id, t.primary_color,
               d.name as division_name, d.id as division_id,
               l.name as league_name, l.id as league_id, l.abbreviation as league_abbr
        FROM standings s
        JOIN teams t ON s.team_id = t.id
        JOIN divisions d ON t.division_id = d.id
        JOIN leagues l ON d.league_id = l.id
        WHERE s.season_id = ?
        ORDER BY l.id, d.id, s.wins DESC
    ''', (season_id,)).fetchall()
    
    season = conn.execute('SELECT * FROM seasons WHERE id = ?', (season_id,)).fetchone()
    total_games = 162  # standard
    
    # Organize by division and league
    divisions = {}  # div_id -> list of teams
    leagues = {}    # league_id -> list of teams
    
    for t in standings:
        div_id = t['division_id']
        league_id = t['league_id']
        team_data = dict(t)
        team_data['games_played'] = t['wins'] + t['losses']
        team_data['games_remaining'] = max(0, total_games - team_data['games_played'])
        team_data['win_pct'] = t['wins'] / max(1, team_data['games_played'])
        
        if div_id not in divisions:
            divisions[div_id] = {
                'name': t['division_name'],
                'league_id': league_id,
                'league_name': t['league_name'],
                'league_abbr': t['league_abbr'],
                'teams': [],
            }
        divisions[div_id]['teams'].append(team_data)
        
        if league_id not in leagues:
            leagues[league_id] = {
                'name': t['league_name'],
                'abbr': t['league_abbr'],
                'teams': [],
            }
        leagues[league_id]['teams'].append(team_data)
    
    # Sort each division by wins desc
    for div_id in divisions:
        divisions[div_id]['teams'].sort(key=lambda x: (-x['wins'], x['losses']))
    
    # Compute magic numbers for division leaders
    clinched_div = set()
    eliminated = set()
    
    for div_id, div_data in divisions.items():
        teams = div_data['teams']
        if len(teams) < 2:
            continue
        
        leader = teams[0]
        div_data['leader'] = leader
        
        # Magic number = games remaining for leader + 1 - lead over each team
        for i, t in enumerate(teams):
            if i == 0:
                t['magic_number'] = None  # Leader
                t['games_back'] = 0
            else:
                lead = leader['wins'] - t['wins']
                t['games_back'] = lead + (t['losses'] - leader['losses'])
                gb = (t['games_back']) / 2.0
                t['games_back'] = gb
                
                # Magic number: leader needs this many (wins + opponent losses) to clinch
                magic = t['games_remaining'] + 1 - (leader['wins'] - t['wins'])
                t['magic_number'] = max(0, magic)
                
                # Check if eliminated: can't catch leader even winning all remaining
                max_possible_wins = t['wins'] + t['games_remaining']
                if max_possible_wins < leader['wins']:
                    eliminated.add(t['team_id'])
                    t['eliminated'] = True
                else:
                    t['eliminated'] = False
        
        # Check if leader has clinched (magic number = 0 for all)
        all_clinched = all(
            t.get('magic_number', 1) == 0 or t.get('magic_number') is None
            for t in teams[1:]
        )
        if all_clinched and leader['wins'] > 0:
            clinched_div.add(leader['team_id'])
            leader['clinched'] = 'division'
    
    # Wild card race (top 3 non-division-winners per league)
    wild_cards = {}
    for league_id, league_data in leagues.items():
        # Get division winners for this league
        div_winners = set()
        for div_id, div_data in divisions.items():
            if div_data['league_id'] == league_id and div_data['teams']:
                div_winners.add(div_data['teams'][0]['team_id'])
        
        # Non-division-winners sorted by wins
        wc_teams = [t for t in league_data['teams'] if t['team_id'] not in div_winners]
        wc_teams.sort(key=lambda x: (-x['wins'], x['losses']))
        
        # Top 3 are WC spots
        for i, t in enumerate(wc_teams):
            if i < 3:
                t['wc_position'] = i + 1
                t['wc_games_back'] = 0 if i == 0 else (
                    (wc_teams[0]['wins'] - t['wins'] + t['losses'] - wc_teams[0]['losses']) / 2.0
                )
            else:
                t['wc_position'] = None
                t['wc_games_back'] = (
                    (wc_teams[2]['wins'] - t['wins'] + t['losses'] - wc_teams[2]['losses']) / 2.0
                ) if len(wc_teams) > 2 else 999
        
        wild_cards[league_id] = {
            'name': league_data['name'],
            'abbr': league_data['abbr'],
            'teams': wc_teams,
            'div_winners': list(div_winners),
        }
    
    return {
        'divisions': divisions,
        'wild_cards': wild_cards,
        'clinched': clinched_div,
        'eliminated': eliminated,
        'leagues': leagues,
    }
