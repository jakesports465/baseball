"""
UBL Draft System
- Generate draft prospect class with scouting reports
- Draft order based on reverse standings (worst team picks first)
- 5-round draft (150 total picks for 30 teams)
- Drafted players go to team's development pool (minors)
- Development pool players grow toward potential over time
"""
import random
from player_generator import (FIRST_NAMES, LAST_NAMES, PERSONALITIES, PERSONALITY_WEIGHTS,
                              generate_ratings, compute_overall, generate_player_id)

# Scouting report templates
SCOUT_TRAITS = {
    'power': ['raw power', 'plus bat speed', 'strong wrists', 'towering fly balls'],
    'contact': ['sweet swing', 'natural hitter', 'barrel control', 'line-drive approach'],
    'speed': ['blazing speed', 'elite runner', 'base-stealing threat', 'gap-to-gap speed'],
    'eye': ['patient approach', 'elite plate discipline', 'walks a lot', 'selective hitter'],
    'fielding': ['gold glove caliber', 'smooth hands', 'elite range', 'defensive wizard'],
    'velocity': ['mid-90s fastball', 'electric arm', 'high-spin rate', 'overpowering stuff'],
    'control': ['pinpoint command', 'throws strikes', 'attacks the zone', 'plus control'],
    'movement': ['wipeout slider', 'nasty breaking ball', 'elite changeup', 'late movement'],
}

SCOUT_CONCERNS = [
    'swing-and-miss concerns', 'needs to add strength', 'raw defensively',
    'durability questions', 'limited power upside', 'below-average speed',
    'control needs refinement', 'high-effort delivery', 'prone to cold streaks',
    'needs time to develop', 'aggressive approach at the plate',
]

SCOUT_CEILINGS = {
    90: 'Franchise cornerstone', 85: 'Perennial All-Star', 80: 'All-Star caliber',
    75: 'Solid starter', 70: 'Above-average regular', 65: 'Everyday player',
    60: 'Platoon/bench contributor', 55: 'Organizational depth', 0: 'Long-shot prospect',
}


def generate_scouting_report(ratings, position, overall, potential):
    """Generate a text scouting report for a prospect."""
    is_pitcher = position in ('SP', 'RP', 'CL')
    
    # Find top 2 tools
    if is_pitcher:
        tools = [('velocity', ratings.get('velocity', 50)),
                 ('control', ratings.get('control', 50)),
                 ('movement', ratings.get('movement', 50))]
    else:
        tools = [('power', ratings.get('power', 50)),
                 ('contact', ratings.get('contact', 50)),
                 ('speed', ratings.get('speed', 50)),
                 ('eye', ratings.get('eye', 50)),
                 ('fielding', ratings.get('fielding', 50))]
    
    tools.sort(key=lambda x: -x[1])
    
    # Build report
    parts = []
    
    # Ceiling
    ceiling = 'Long-shot prospect'
    for threshold, desc in sorted(SCOUT_CEILINGS.items(), reverse=True):
        if potential >= threshold:
            ceiling = desc
            break
    parts.append(f"Ceiling: {ceiling}.")
    
    # Best tools
    for tool_name, val in tools[:2]:
        if val >= 55:
            trait = random.choice(SCOUT_TRAITS.get(tool_name, ['solid tools']))
            parts.append(f"Shows {trait}.")
    
    # Concern
    if overall < 60 or (potential - overall) > 25:
        parts.append(random.choice(SCOUT_CONCERNS).capitalize() + '.')
    
    return ' '.join(parts)


def generate_draft_class(conn, season_id, num_prospects=210):
    """Generate a draft class of prospects for the upcoming draft."""
    season = conn.execute('SELECT year FROM seasons WHERE id = ?', (season_id,)).fetchone()
    year = season['year']
    
    # Clear existing prospects for this season
    conn.execute('DELETE FROM draft_prospects WHERE season_id = ?', (season_id,))
    
    # Position distribution for 210 prospects
    positions = (['SP'] * 50 + ['RP'] * 20 + ['CL'] * 8 +
                 ['C'] * 14 + ['1B'] * 14 + ['2B'] * 16 + ['SS'] * 18 +
                 ['3B'] * 14 + ['LF'] * 14 + ['CF'] * 16 + ['RF'] * 14 + ['DH'] * 12)
    random.shuffle(positions)
    positions = positions[:num_prospects]
    
    # Generate prospects with tiered quality
    # Round 1 picks (1-30): mostly good/star prospects
    # Round 2-3 (31-90): average/good mix
    # Round 4-5 (91-150): below/average mix
    prospects = []
    
    for i in range(num_prospects):
        pos = positions[i]
        
        # Prospects are RAW — lower starting tier than full players
        if i < 30:
            tier = random.choices(['average', 'good', 'star'], weights=[30, 50, 20])[0]
        elif i < 90:
            tier = random.choices(['below', 'average', 'good'], weights=[35, 45, 20])[0]
        else:
            tier = random.choices(['rookie', 'below', 'average'], weights=[40, 45, 15])[0]
        
        ratings = generate_ratings(pos, tier)
        
        # Reduce raw ratings further for prospect feel (they're unpolished)
        raw_penalty = random.randint(3, 10)
        for key in ratings:
            ratings[key] = max(15, ratings[key] - raw_penalty)
        
        overall = compute_overall(ratings, pos)
        
        age = random.randint(18, 22)
        birth_year = year - age
        
        # Potential: the key differentiator — some prospects are diamonds in the rough
        if i < 10:
            # Top picks: can be stars
            potential = min(99, overall + random.randint(20, 40))
        elif i < 30 and tier in ('good', 'star'):
            potential = min(99, overall + random.randint(18, 35))
        elif tier == 'good':
            potential = min(95, overall + random.randint(15, 28))
        elif tier == 'average':
            potential = min(90, overall + random.randint(10, 22))
        else:
            potential = min(80, overall + random.randint(5, 18))
        
        # Surprise factor: ~5% of late-round picks have elite hidden potential
        if i >= 90 and random.random() < 0.05:
            potential = min(99, overall + random.randint(30, 45))
        
        report = generate_scouting_report(ratings, pos, overall, potential)
        
        prospect = {
            'season_id': season_id,
            'first_name': random.choice(FIRST_NAMES),
            'last_name': random.choice(LAST_NAMES),
            'position': pos,
            'bats': random.choices(['R', 'L', 'S'], weights=[55, 30, 15])[0],
            'throws': random.choices(['R', 'L'], weights=[70, 30])[0],
            'birth_year': birth_year,
            'overall': overall,
            'potential': potential,
            'durability': random.randint(55, 95),
            'clutch': random.randint(25, 85),
            'personality': random.choices(PERSONALITIES, weights=PERSONALITY_WEIGHTS, k=1)[0],
            'scouting_report': report,
            **ratings,
        }
        
        conn.execute('''INSERT INTO draft_prospects (
            season_id, first_name, last_name, position, bats, throws, birth_year,
            overall, potential, contact, power, eye, speed, fielding, arm,
            velocity, control, movement, stamina, durability, clutch,
            personality, scouting_report
        ) VALUES (
            :season_id, :first_name, :last_name, :position, :bats, :throws, :birth_year,
            :overall, :potential, :contact, :power, :eye, :speed, :fielding, :arm,
            :velocity, :control, :movement, :stamina, :durability, :clutch,
            :personality, :scouting_report
        )''', prospect)
        
        prospects.append(prospect)
    
    conn.commit()
    return prospects


def get_draft_order(conn, season_id):
    """Determine draft order based on reverse standings (worst record picks first).
    For the very first season, randomize.
    """
    # Check if there's a previous season with standings
    season = conn.execute('SELECT year FROM seasons WHERE id = ?', (season_id,)).fetchone()
    prev = conn.execute('SELECT id FROM seasons WHERE year = ? AND phase = "offseason"',
                       (season['year'] - 1,)).fetchone()
    
    if prev:
        # Reverse standings order (worst first)
        teams = conn.execute('''
            SELECT s.team_id, t.name, t.abbreviation, s.wins, s.losses
            FROM standings s
            JOIN teams t ON s.team_id = t.id
            WHERE s.season_id = ?
            ORDER BY s.wins ASC, s.losses DESC
        ''', (prev['id'],)).fetchall()
    else:
        # Random order for first draft
        teams = conn.execute('SELECT id as team_id, name, abbreviation FROM teams ORDER BY RANDOM()').fetchall()
    
    return [dict(t) for t in teams]


def get_available_prospects(conn, season_id, limit=None):
    """Get undrafted prospects sorted by overall/potential."""
    q = '''
        SELECT * FROM draft_prospects 
        WHERE season_id = ? AND is_drafted = 0
        ORDER BY potential DESC, overall DESC
    '''
    if limit:
        q += f' LIMIT {limit}'
    return conn.execute(q, (season_id,)).fetchall()


def make_pick(conn, season_id, team_id, prospect_id, round_num, pick_num):
    """Execute a single draft pick."""
    prospect = conn.execute('SELECT * FROM draft_prospects WHERE id = ?', (prospect_id,)).fetchone()
    if not prospect or prospect['is_drafted']:
        return None
    
    # Check dev pool capacity
    dev_count = conn.execute('''
        SELECT COUNT(*) FROM players 
        WHERE team_id = ? AND roster_status = 'minors' AND is_active = 1 AND is_retired = 0
    ''', (team_id,)).fetchone()[0]
    if dev_count >= MAX_DEV_POOL:
        return None  # Dev pool full
    
    # Mark prospect as drafted
    conn.execute('''
        UPDATE draft_prospects SET is_drafted = 1, drafted_by_team_id = ?,
        draft_round = ?, draft_pick = ? WHERE id = ?
    ''', (team_id, round_num, pick_num, prospect_id))
    
    # Create the actual player record in development pool
    max_id = conn.execute('SELECT MAX(CAST(SUBSTR(player_id, 5) AS INTEGER)) FROM players').fetchone()[0] or 0
    pid = generate_player_id(max_id + 1)
    season = conn.execute('SELECT year FROM seasons WHERE id = ?', (season_id,)).fetchone()
    
    conn.execute('''INSERT INTO players (
        player_id, first_name, last_name, team_id, position,
        bats, throws, birth_year, debut_season,
        contact, power, eye, speed, fielding, arm,
        velocity, control, movement, stamina,
        overall, potential, durability, clutch, personality,
        contract_years, contract_salary, is_free_agent, roster_status, is_active, dev_level
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'minors', 1, 'rookie')
    ''', (pid, prospect['first_name'], prospect['last_name'], team_id, prospect['position'],
          prospect['bats'], prospect['throws'], prospect['birth_year'], season['year'],
          prospect['contact'], prospect['power'], prospect['eye'], prospect['speed'],
          prospect['fielding'], prospect['arm'], prospect['velocity'], prospect['control'],
          prospect['movement'], prospect['stamina'], prospect['overall'], prospect['potential'],
          prospect['durability'], prospect['clutch'], prospect['personality'],
          6, 500000, 0))
    
    player_id = conn.execute('SELECT id FROM players WHERE player_id = ?', (pid,)).fetchone()['id']
    
    # Record draft pick
    conn.execute('''
        INSERT INTO draft_picks (season_id, round, pick, team_id, prospect_id, player_id)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (season_id, round_num, pick_num, team_id, prospect_id, player_id))
    
    # Transaction
    team_name = conn.execute('SELECT name FROM teams WHERE id = ?', (team_id,)).fetchone()['name']
    conn.execute('''
        INSERT INTO transactions (season_id, type, player_id, to_team_id, details)
        VALUES (?, 'draft', ?, ?, ?)
    ''', (season_id, player_id, team_id,
          f"Round {round_num}, Pick {pick_num} — {prospect['position']}, OVR {prospect['overall']}, POT {prospect['potential']}"))
    
    conn.commit()
    
    return {
        'player_id': player_id,
        'name': f"{prospect['first_name']} {prospect['last_name']}",
        'position': prospect['position'],
        'overall': prospect['overall'],
        'potential': prospect['potential'],
        'team_name': team_name,
        'team_id': team_id,
        'round': round_num,
        'pick': pick_num,
        'scouting_report': prospect['scouting_report'],
    }


MAX_DEV_POOL = 125  # Maximum development pool (minors) players per team


def auto_pick_for_team(conn, season_id, team_id, round_num, pick_num):
    """AI picks the best available prospect considering team needs."""
    available = get_available_prospects(conn, season_id)
    if not available:
        return None
    
    # Check dev pool capacity — skip pick if full
    dev_count = conn.execute('''
        SELECT COUNT(*) FROM players 
        WHERE team_id = ? AND roster_status = 'minors' AND is_active = 1 AND is_retired = 0
    ''', (team_id,)).fetchone()[0]
    if dev_count >= MAX_DEV_POOL:
        return None  # Dev pool full, skip pick
    
    # Get team roster positions
    roster = conn.execute('''
        SELECT position FROM players 
        WHERE team_id = ? AND is_active = 1 AND is_retired = 0
    ''', (team_id,)).fetchall()
    pos_counts = {}
    for r in roster:
        pos_counts[r['position']] = pos_counts.get(r['position'], 0) + 1
    
    # Score each prospect
    best = None
    best_score = -999
    
    for p in available:
        score = p['potential'] * 2 + p['overall']
        
        # Positional need bonus
        current = pos_counts.get(p['position'], 0)
        ideal = {'C': 2, '1B': 1, '2B': 1, 'SS': 1, '3B': 1, 'LF': 1, 'CF': 1, 'RF': 1,
                 'DH': 1, 'SP': 5, 'RP': 5, 'CL': 1}
        if current < ideal.get(p['position'], 1):
            score += 15
        
        # Later rounds: more need-based
        if round_num >= 3:
            score += (ideal.get(p['position'], 1) - current) * 10
        
        if score > best_score:
            best_score = score
            best = p
    
    if best:
        return make_pick(conn, season_id, team_id, best['id'], round_num, pick_num)
    return None


def run_full_draft(conn, season_id, num_rounds=7):
    """Run the complete draft and return all picks."""
    order = get_draft_order(conn, season_id)
    all_picks = []
    
    overall_pick = 1
    for round_num in range(1, num_rounds + 1):
        for team in order:
            pick = auto_pick_for_team(conn, season_id, team['team_id'], round_num, overall_pick)
            if pick:
                all_picks.append(pick)
            overall_pick += 1
    
    # Generate news for top picks
    for pick in all_picks[:5]:
        conn.execute('''
            INSERT INTO news (season_id, game_day, headline, category, related_team_id)
            VALUES (?, 0, ?, 'draft', ?)
        ''', (season_id,
              f"With pick #{pick['pick']}, {pick['team_name']} select {pick['name']} ({pick['position']}) — POT {pick['potential']}",
              pick['team_id']))
    
    conn.commit()
    return all_picks


def get_draft_results(conn, season_id):
    """Get all draft picks for a season."""
    return conn.execute('''
        SELECT dp.round, dp.pick, dp.team_id,
               t.name as team_name, t.abbreviation as team_abbr, t.primary_color,
               p.id as player_id, p.first_name, p.last_name, p.position,
               p.overall, p.potential,
               pr.scouting_report
        FROM draft_picks dp
        JOIN teams t ON dp.team_id = t.id
        JOIN players p ON dp.player_id = p.id
        LEFT JOIN draft_prospects pr ON dp.prospect_id = pr.id
        WHERE dp.season_id = ?
        ORDER BY dp.round, dp.pick
    ''', (season_id,)).fetchall()


# =========================================================================
# DEVELOPMENT POOL
# =========================================================================

def get_team_dev_pool(conn, team_id):
    """Get a team's development pool (minor league) players."""
    return conn.execute('''
        SELECT * FROM players 
        WHERE team_id = ? AND roster_status = 'minors' AND is_active = 1 AND is_retired = 0
        ORDER BY potential DESC, overall DESC
    ''', (team_id,)).fetchall()


def develop_minor_leaguers(conn, season_year):
    """Develop minor league players with realistic multi-tier progression.
    
    Development tiers:
        rookie → A → AA → AAA → MLB-ready
    
    Players progress through levels based on age, performance growth, and time.
    Younger players develop faster. Each tier takes 1-3 years typically.
    Players don't just leave — they stay and develop until they're ready,
    bust out, or age out of the system.
    """
    minors = conn.execute('''
        SELECT * FROM players 
        WHERE roster_status = 'minors' AND is_active = 1 AND is_retired = 0
    ''').fetchall()
    
    promoted = []
    
    # Dev level progression thresholds
    # To advance: need minimum overall + some time at current level
    LEVEL_ORDER = ['rookie', 'A', 'AA', 'AAA']
    LEVEL_OVR_THRESHOLDS = {
        'rookie': 30,  # Need 30+ OVR to advance from rookie to A
        'A': 38,       # Need 38+ OVR to advance from A to AA
        'AA': 48,      # Need 48+ OVR to advance from AA to AAA
        'AAA': 58,     # Need 58+ OVR to be MLB-ready
    }
    
    for p in minors:
        age = season_year - p['birth_year']
        gap = max(0, p['potential'] - p['overall'])
        dev_level = p['dev_level'] or 'rookie'
        years_in_system = season_year - p['debut_season']
        
        # === GROWTH CALCULATION ===
        # Growth rate depends on age, gap to potential, and dev level
        # Younger players with more upside grow faster
        # Higher levels = more polished, slower raw growth
        
        if gap <= 0:
            # Already at or above potential — maintenance only
            growth = 0
        else:
            # Base growth by age bracket
            if age <= 20:
                base_growth = random.uniform(2.5, 5.5)
            elif age <= 22:
                base_growth = random.uniform(2.0, 4.5)
            elif age <= 24:
                base_growth = random.uniform(1.5, 3.5)
            elif age <= 26:
                base_growth = random.uniform(1.0, 2.5)
            elif age <= 28:
                base_growth = random.uniform(0.5, 1.5)
            else:
                base_growth = random.uniform(0.0, 0.8)
            
            # Dev level modifier — lower levels see more raw growth
            level_mult = {
                'rookie': 1.2,
                'A': 1.0,
                'AA': 0.85,
                'AAA': 0.7,
            }.get(dev_level, 0.8)
            
            # Gap modifier — bigger gap = faster growth (catching up to potential)
            gap_mult = min(1.5, 1.0 + gap / 60.0)
            
            # Random variance: some years a prospect clicks, others they stall
            variance = random.choice([0.6, 0.8, 1.0, 1.0, 1.0, 1.2, 1.4, 1.8])
            
            growth = int(round(base_growth * level_mult * gap_mult * variance))
            growth = min(growth, gap)  # Never exceed potential
        
        # === APPLY GROWTH ===
        if growth > 0:
            is_pitcher = p['position'] in ('SP', 'RP', 'CL')
            if is_pitcher:
                attrs = ['velocity', 'control', 'movement', 'stamina']
            else:
                attrs = ['contact', 'power', 'eye', 'speed', 'fielding']
            
            for attr in attrs:
                # Each attribute gets a random portion of total growth
                bump = random.randint(0, max(1, growth))
                new_val = min(99, p[attr] + bump)
                conn.execute(f'UPDATE players SET {attr} = ? WHERE id = ?', (new_val, p['id']))
            
            # Recalculate overall
            updated = conn.execute('SELECT * FROM players WHERE id = ?', (p['id'],)).fetchone()
            new_ovr = compute_overall(dict(updated), p['position'])
            conn.execute('UPDATE players SET overall = ? WHERE id = ?', (new_ovr, p['id']))
        else:
            new_ovr = p['overall']
        
        # === LEVEL PROGRESSION ===
        # Check if player should advance to next dev level
        level_idx = LEVEL_ORDER.index(dev_level) if dev_level in LEVEL_ORDER else 0
        threshold = LEVEL_OVR_THRESHOLDS.get(dev_level, 30)
        
        if new_ovr >= threshold and level_idx < len(LEVEL_ORDER) - 1:
            # Advance with some probability (not instant — need to prove it)
            advance_chance = 0.5 + (new_ovr - threshold) * 0.05  # Higher OVR = more likely
            advance_chance = min(0.9, advance_chance)
            
            if random.random() < advance_chance:
                new_level = LEVEL_ORDER[level_idx + 1]
                conn.execute('UPDATE players SET dev_level = ? WHERE id = ?', (new_level, p['id']))
        
        # === MLB PROMOTION CHECK ===
        # Only promote from AAA if they're truly ready
        updated = conn.execute('SELECT overall, potential, dev_level FROM players WHERE id = ?', 
                              (p['id'],)).fetchone()
        
        should_promote = False
        if updated['dev_level'] == 'AAA':
            if updated['overall'] >= 60 and updated['overall'] >= updated['potential'] - 3:
                should_promote = True  # Reached potential, ready
            elif updated['overall'] >= 65:
                should_promote = True  # High enough OVR regardless
            elif age >= 27 and updated['overall'] >= 55:
                should_promote = True  # Running out of time, give them a shot
        
        if should_promote:
            active_count = conn.execute('''
                SELECT COUNT(*) FROM players 
                WHERE team_id = ? AND roster_status = 'active' AND is_active = 1 AND is_retired = 0
            ''', (p['team_id'],)).fetchone()[0]
            
            if active_count < 25:
                conn.execute("UPDATE players SET roster_status = 'active', dev_level = NULL WHERE id = ?", 
                           (p['id'],))
                promoted.append(p)
    
    conn.commit()
    return promoted


def develop_free_agents(conn, season_year):
    """Develop free agents — they still train independently, just slower than org players.
    Young FAs can still grow meaningfully. Mid-career FAs maintain or slightly improve.
    Older FAs may decline. Keeps them viable for re-signing."""
    free_agents = conn.execute('''
        SELECT * FROM players 
        WHERE is_free_agent = 1 AND is_active = 1 AND is_retired = 0
    ''').fetchall()
    
    developed = []
    
    for p in free_agents:
        age = season_year - p['birth_year']
        gap = max(0, p['potential'] - p['overall'])
        
        # Free agents develop slower than org players (no coaching staff, facilities)
        # but young ones can still improve meaningfully
        if gap > 0 and age <= 24:
            # Young FAs — still developing, ~60% of org rate
            growth = random.randint(1, max(1, min(4, gap)))
        elif gap > 0 and age <= 27:
            # Prime-age FAs — moderate growth still possible
            growth = random.randint(0, max(0, min(3, gap)))
        elif gap > 0 and age <= 30:
            # Late-prime FAs — slight improvement
            growth = random.randint(0, max(0, min(2, gap)))
        else:
            growth = 0
        
        # Older FAs decline (no team structure to maintain conditioning)
        decline = 0
        if age >= 37:
            decline = random.randint(2, 4)
        elif age >= 35:
            decline = random.randint(1, 3)
        elif age >= 33:
            decline = random.randint(0, 2)
        elif age >= 31:
            decline = random.randint(0, 1)
        
        net = growth - decline
        if net != 0:
            is_pitcher = p['position'] in ('SP', 'RP', 'CL')
            attrs = ['velocity', 'control', 'movement', 'stamina'] if is_pitcher else ['contact', 'power', 'eye', 'speed', 'fielding']
            for attr in attrs:
                adj = random.randint(min(0, net), max(0, net))
                new_val = max(15, min(99, p[attr] + adj))
                conn.execute(f'UPDATE players SET {attr} = ? WHERE id = ?', (new_val, p['id']))
            
            updated = conn.execute('SELECT * FROM players WHERE id = ?', (p['id'],)).fetchone()
            new_ovr = compute_overall(dict(updated), p['position'])
            conn.execute('UPDATE players SET overall = ? WHERE id = ?', (new_ovr, p['id']))
            developed.append(p)
    
    conn.commit()
    return developed
