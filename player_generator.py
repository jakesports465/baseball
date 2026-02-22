"""
UBL Player Generator
Creates realistic 25-man rosters for all 30 teams with proper position distribution,
varied ratings, and age distribution.
"""
import random
from models import get_db

# =========================================================================
# NAME POOLS (diverse, fictional-feeling names for a sim league)
# =========================================================================
FIRST_NAMES = [
    "Marcus", "Javier", "Kenji", "Dmitri", "Carlos", "Tyrell", "Mateo", "Darius",
    "Kai", "Rafael", "Andre", "Santiago", "Desmond", "Felix", "Omar", "Elijah",
    "Dante", "Luca", "Xavier", "Brennan", "Cedric", "Tomas", "Milo", "Axel",
    "Jasper", "Hugo", "Ezra", "Orion", "Rex", "Blaze", "Drake", "Stone",
    "Cruz", "Jet", "Knox", "Nash", "Zane", "Cole", "Brock", "Trace",
    "Ace", "Ryder", "Maverick", "Gunner", "Cash", "Boone", "Ridge", "Slate",
    "Hawk", "Flint", "Bear", "Wolf", "Buck", "Clay", "Reed", "Heath",
    "Dale", "Wade", "Troy", "Kent", "Grant", "Blake", "Shane", "Bryce",
    "Todd", "Kirk", "Dean", "Vince", "Chad", "Brett", "Derek", "Trent",
    "Lance", "Clint", "Floyd", "Earl", "Roy", "Ray", "Lee", "Jay",
    "Hank", "Walt", "Gus", "Bud", "Sal", "Max", "Lou", "Vic",
    "Art", "Ned", "Gil", "Hal", "Ike", "Mel", "Stu", "Van",
    "Koji", "Reno", "Tito", "Rico", "Nico", "Diego", "Leo", "Rio",
    "Kobe", "Shea", "Cade", "Jett", "Finn", "Bo", "Ty", "JD",
    "Theo", "Nolan", "Parker", "Cooper", "Miles", "River", "Asher", "Silas",
    "Rowan", "Beckett", "Emmett", "Sawyer", "Everett", "Bennett", "Brooks", "Graham",
    "Mack", "Walker", "Hayes", "Tucker", "Brady", "Logan", "Colton", "Wyatt",
    "Easton", "Hunter", "Connor", "Mason", "Carter", "Landon", "Ricky", "Johnny",
    "Tommy", "Billy", "Danny", "Bobby", "Jimmy", "Sammy", "Eddie", "Freddy",
    "Hector", "Miguel", "Pedro", "Pablo", "Jorge", "Sergio", "Raul", "Ramon",
]

LAST_NAMES = [
    "Blackwood", "Steele", "Thunder", "Ironside", "Stormborn", "Wolfe", "Blaze",
    "Hawkins", "Cannon", "Powers", "Stone", "Frost", "Bishop", "Knight", "Castle",
    "Fox", "Crane", "Pike", "Raven", "Colt", "Hammer", "Bolt", "Rocket",
    "Armstrong", "Crawford", "Morrison", "Patterson", "Henderson", "Richardson",
    "Mitchell", "Campbell", "Roberts", "Phillips", "Evans", "Turner", "Baker",
    "Gonzalez", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Garcia", "Ramirez",
    "Sanchez", "Torres", "Rivera", "Flores", "Castillo", "Reyes", "Morales",
    "Nakamura", "Tanaka", "Yamamoto", "Suzuki", "Watanabe", "Takahashi", "Kim",
    "Park", "Chen", "Wang", "Wu", "Liu", "Zhao", "Singh", "Patel",
    "O'Brien", "O'Malley", "Sullivan", "Murphy", "Kelly", "Brennan", "Quinn",
    "Delgado", "Mendez", "Vargas", "Cruz", "Ortiz", "Vega", "Soto", "Diaz",
    "Kowalski", "Petrov", "Schmidt", "Weber", "Fischer", "Rossi", "Bianchi",
    "Duval", "Laurent", "Dubois", "Larson", "Olsen", "Berg", "Lindstrom",
    "Cross", "Holt", "Beck", "Grant", "Webb", "Snow", "Marsh", "Lane",
    "Drake", "Chase", "Hunt", "Field", "Banks", "Wells", "Park", "Dale",
    "Ridge", "Clay", "Ford", "Towne", "Moody", "Sharp", "Quick", "Swift",
    "Long", "Short", "Strong", "Hardy", "Power", "Steel", "Glass", "Moon",
    "Savage", "Noble", "Justice", "Law", "Peace", "Storm", "Cloud", "Ash",
    "Flame", "Ridge", "Peak", "Vale", "Brook", "Meadow", "Forest", "Wolf",
    "Bear", "Eagle", "Falcon", "Hawk", "Viper", "Panther", "Jaguar", "Cobra",
    "Blackburn", "Whitfield", "Greenwood", "Redmond", "Bluford", "Goldberg", "Silver",
    "Copperfield", "Steelman", "Ironclaw", "Thunderbird", "Lightning", "Stonewall",
    "McGraw", "McCoy", "McBride", "McAllister", "MacDougal", "McPherson", "McGee",
]

PERSONALITIES = ['normal', 'leader', 'hothead', 'clutch', 'quiet', 'flashy', 'gritty', 'cerebral']
# Weighted distribution — leaders and clutch are rare; normal and quiet are common
# This creates real variance in team chemistry instead of every team being similar
PERSONALITY_WEIGHTS = [30, 4, 12, 5, 15, 12, 12, 10]
# normal=30%, quiet=15%, gritty=12%, flashy=12%, hothead=12%, cerebral=10%, clutch=5%, leader=4%

# Position distribution for a 25-man roster
ROSTER_TEMPLATE = {
    'C': 2, '1B': 1, '2B': 1, '3B': 1, 'SS': 1,
    'LF': 1, 'CF': 1, 'RF': 1, 'DH': 1,
    'SP': 5, 'RP': 5, 'CL': 1,
    'UTIL': 4  # bench players (IF/OF mix)
}

BENCH_POSITIONS = ['C', '1B', '2B', 'SS', '3B', 'LF', 'CF', 'RF']


def generate_player_id(index):
    return f"UBL-{index:04d}"


def generate_ratings(position, tier='average'):
    """Generate player ratings based on position and tier."""
    tier_ranges = {
        'star':    (72, 95),
        'good':    (60, 80),
        'average': (42, 68),
        'below':   (30, 55),
        'rookie':  (35, 60),
    }
    lo, hi = tier_ranges.get(tier, (42, 68))
    
    def r(bonus=0):
        return max(1, min(99, random.randint(lo, hi) + bonus))
    
    is_pitcher = position in ('SP', 'RP', 'CL')
    
    if is_pitcher:
        return {
            'contact': random.randint(15, 35),
            'power': random.randint(10, 25),
            'eye': random.randint(15, 35),
            'speed': random.randint(20, 45),
            'fielding': r(-5),
            'arm': r(10),
            'velocity': r(5 if position == 'CL' else 0),
            'control': r(5 if position == 'SP' else -5),
            'movement': r(),
            'stamina': r(15) if position == 'SP' else r(-10),
        }
    else:
        base = {
            'contact': r(), 'power': r(), 'eye': r(), 'speed': r(),
            'fielding': r(), 'arm': r(),
            'velocity': random.randint(20, 40),
            'control': random.randint(20, 40),
            'movement': random.randint(20, 40),
            'stamina': random.randint(20, 40),
        }
        # Position-specific tendencies
        if position == 'C':
            base['fielding'] = r(10)
            base['arm'] = r(10)
            base['speed'] = r(-15)
        elif position == 'SS':
            base['fielding'] = r(10)
            base['speed'] = r(5)
        elif position == '1B' or position == 'DH':
            base['power'] = r(10)
            base['speed'] = r(-10)
        elif position == 'CF':
            base['speed'] = r(10)
            base['fielding'] = r(5)
        elif position in ('LF', 'RF'):
            base['power'] = r(5)
            if position == 'RF':
                base['arm'] = r(5)
        return base


def compute_overall(ratings, position):
    is_pitcher = position in ('SP', 'RP', 'CL')
    if is_pitcher:
        return int(
            ratings['velocity'] * 0.25 + ratings['control'] * 0.30 +
            ratings['movement'] * 0.25 + ratings['stamina'] * 0.10 +
            ratings['fielding'] * 0.05 + ratings['arm'] * 0.05
        )
    else:
        return int(
            ratings['contact'] * 0.25 + ratings['power'] * 0.20 +
            ratings['eye'] * 0.15 + ratings['speed'] * 0.10 +
            ratings['fielding'] * 0.20 + ratings['arm'] * 0.10
        )


def generate_roster(team_id, start_index, season_year=2025):
    """Generate a full 25-man roster for a team."""
    players = []
    idx = start_index
    
    # Determine tier distribution: 2-3 stars, 5-6 good, rest average/below
    tier_counts = {'star': 0, 'good': 0}
    star_budget = random.randint(2, 4)
    good_budget = random.randint(4, 7)
    
    positions_to_fill = []
    for pos, count in ROSTER_TEMPLATE.items():
        if pos == 'UTIL':
            for _ in range(count):
                positions_to_fill.append(random.choice(BENCH_POSITIONS))
        else:
            for _ in range(count):
                positions_to_fill.append(pos)
    
    random.shuffle(positions_to_fill)
    
    for pos in positions_to_fill:
        # Assign tier
        if tier_counts['star'] < star_budget and random.random() < 0.15:
            tier = 'star'
            tier_counts['star'] += 1
        elif tier_counts['good'] < good_budget and random.random() < 0.3:
            tier = 'good'
            tier_counts['good'] += 1
        elif random.random() < 0.15:
            tier = 'below'
        else:
            tier = 'average'
        
        ratings = generate_ratings(pos, tier)
        overall = compute_overall(ratings, pos)
        
        # Age distribution: mostly 24-32, some young prospects, some vets
        age_roll = random.random()
        if age_roll < 0.1:
            age = random.randint(20, 23)  # young prospect
        elif age_roll < 0.75:
            age = random.randint(24, 31)  # prime
        elif age_roll < 0.92:
            age = random.randint(32, 35)  # veteran
        else:
            age = random.randint(36, 40)  # old vet
        
        birth_year = season_year - age
        debut_age = random.randint(20, min(age, 26))
        debut_season = birth_year + debut_age
        
        # Potential based on age
        if age <= 25:
            potential = min(99, overall + random.randint(5, 25))
        elif age <= 30:
            potential = min(99, overall + random.randint(-5, 10))
        else:
            potential = max(20, overall + random.randint(-15, 0))
        
        # Handedness
        bats = random.choices(['R', 'L', 'S'], weights=[55, 30, 15])[0]
        throws = random.choices(['R', 'L'], weights=[70, 30])[0]
        if pos in ('SP', 'RP', 'CL'):
            throws = random.choices(['R', 'L'], weights=[65, 35])[0]
        
        # Secondary position for bench players
        sec_pos = None
        if pos in BENCH_POSITIONS and random.random() < 0.4:
            candidates = [p for p in BENCH_POSITIONS if p != pos]
            sec_pos = random.choice(candidates)
        
        first = random.choice(FIRST_NAMES)
        last = random.choice(LAST_NAMES)
        
        player = {
            'player_id': generate_player_id(idx),
            'first_name': first,
            'last_name': last,
            'team_id': team_id,
            'position': pos,
            'secondary_position': sec_pos,
            'bats': bats,
            'throws': throws,
            'birth_year': birth_year,
            'debut_season': debut_season,
            'overall': overall,
            'potential': potential,
            'durability': random.randint(55, 95),
            'clutch': random.randint(30, 85),
            'personality': random.choices(PERSONALITIES, weights=PERSONALITY_WEIGHTS, k=1)[0],
            'contract_years': random.randint(1, 5) if age <= 30 else random.randint(1, 3),
            'contract_salary': max(500000, int(overall * overall * 30 + random.randint(-500000, 500000))),
            'is_free_agent': 0,
            'loyalty': random.randint(0, 20),
            'team_tenure': random.randint(0, 3),
            **ratings,
        }
        players.append(player)
        idx += 1
    
    return players, idx


def populate_league(season_year=2025):
    """Generate all 30 rosters and insert into database."""
    conn = get_db()
    
    # Check if players already exist
    count = conn.execute('SELECT COUNT(*) FROM players').fetchone()[0]
    if count > 0:
        print(f"Players already exist ({count}). Skipping generation.")
        conn.close()
        return
    
    teams = conn.execute('SELECT id, name FROM teams ORDER BY id').fetchall()
    
    player_index = 1
    total_players = 0
    
    for team in teams:
        players, player_index = generate_roster(team['id'], player_index, season_year)
        
        for p in players:
            conn.execute('''INSERT INTO players (
                player_id, first_name, last_name, team_id, position, secondary_position,
                bats, throws, birth_year, debut_season,
                contact, power, eye, speed, fielding, arm,
                velocity, control, movement, stamina,
                overall, potential, durability, clutch, personality,
                contract_years, contract_salary, is_free_agent, loyalty, team_tenure
            ) VALUES (
                :player_id, :first_name, :last_name, :team_id, :position, :secondary_position,
                :bats, :throws, :birth_year, :debut_season,
                :contact, :power, :eye, :speed, :fielding, :arm,
                :velocity, :control, :movement, :stamina,
                :overall, :potential, :durability, :clutch, :personality,
                :contract_years, :contract_salary, :is_free_agent, :loyalty, :team_tenure
            )''', p)
        
        total_players += len(players)
        print(f"  Generated {len(players)} players for {team['name']}")
    
    conn.commit()
    conn.close()
    print(f"\nTotal players generated: {total_players}")


def age_players(conn, season_year):
    """Age all players by one year. Handle retirements.
    
    Career longevity factors:
    - Elite players (high OVR) can play into their 40s
    - High durability reduces retirement chance
    - 'Gritty' and 'leader' personalities hang on longer
    - Iron man trait: players who've played 15+ seasons get a small bonus
    - Realistic spread: most retire 33-37, stars 38-42, legends 42+
    """
    players = conn.execute(
        'SELECT * FROM players WHERE is_active = 1 AND is_retired = 0'
    ).fetchall()
    
    retirements = []
    
    for row in players:
        p = dict(row)  # Convert sqlite3.Row to dict for .get() support
        age = season_year - p['birth_year']
        years_active = season_year - p['debut_season']
        ovr = p['overall']
        durability = p.get('durability', 75) or 75
        personality = p.get('personality', 'normal') or 'normal'
        
        # Base retirement probability by age
        retire_chance = 0
        if age >= 43:
            retire_chance = 0.85
        elif age >= 41:
            retire_chance = 0.50
        elif age >= 39:
            retire_chance = 0.25
        elif age >= 37:
            retire_chance = 0.12
        elif age >= 35:
            retire_chance = 0.05
        elif age >= 33:
            retire_chance = 0.015
        elif age >= 31:
            retire_chance = 0.005
        
        # === MODIFIERS THAT REDUCE RETIREMENT ===
        
        # Elite players hang on (this is the big one for 20+ year careers)
        if ovr >= 80:
            retire_chance -= 0.18
        elif ovr >= 72:
            retire_chance -= 0.10
        elif ovr >= 65:
            retire_chance -= 0.05
        elif ovr >= 55:
            retire_chance -= 0.02
        
        # High durability = iron constitution
        if durability >= 90:
            retire_chance -= 0.08
        elif durability >= 80:
            retire_chance -= 0.04
        elif durability >= 70:
            retire_chance -= 0.02
        
        # Certain personalities fight through
        if personality in ('gritty', 'leader'):
            retire_chance -= 0.03
        elif personality == 'cerebral':
            retire_chance -= 0.02  # Adapts their game as they age
        
        # Iron man bonus: long careers build momentum
        if years_active >= 18:
            retire_chance -= 0.05  # This close to records, keep going
        elif years_active >= 15:
            retire_chance -= 0.03
        
        # === MODIFIERS THAT INCREASE RETIREMENT ===
        
        # Low overall = no team wants them
        if ovr < 25:
            retire_chance += 0.35
        elif ovr < 35:
            retire_chance += 0.12
        elif ovr < 45:
            retire_chance += 0.04
        
        # Low durability = body gives out
        if durability < 40:
            retire_chance += 0.10
        elif durability < 55:
            retire_chance += 0.05
        
        # Hotheads burn out faster
        if personality == 'hothead' and age >= 34:
            retire_chance += 0.03
        
        # Free agents with no team retire faster
        if p.get('is_free_agent'):
            if age >= 36:
                retire_chance += 0.50  # Old FAs almost certainly retire
            elif age >= 33:
                retire_chance += 0.30
            elif age >= 30:
                retire_chance += 0.15
            elif age >= 28:
                retire_chance += 0.05
            # Low-rated FAs give up sooner
            if ovr < 40:
                retire_chance += 0.35
            elif ovr < 50:
                retire_chance += 0.15
            elif ovr < 55:
                retire_chance += 0.05
        
        # Clamp between 0 and 0.95 (never 100% forced)
        retire_chance = max(0, min(0.95, retire_chance))
        
        if random.random() < retire_chance:
            conn.execute(
                'UPDATE players SET is_retired = 1, is_active = 0, retirement_season = ? WHERE id = ?',
                (season_year, p['id'])
            )
            retirements.append(p)
        else:
            # Age-based rating decline (gentler for high durability)
            decline = 0
            if age >= 38:
                decline = random.randint(2, 6)
                if durability >= 80:
                    decline = max(1, decline - 1)
            elif age >= 35:
                decline = random.randint(1, 4)
                if durability >= 80:
                    decline = max(0, decline - 1)
            elif age >= 32:
                decline = random.randint(1, 3)
            elif age >= 30:
                decline = random.randint(0, 2)
            
            # Cerebral players decline slower (adapt their game)
            if personality == 'cerebral' and decline > 0:
                decline = max(0, decline - 1)
            
            # Young players can improve (unchanged)
            improve = 0
            if age <= 26 and p['overall'] < p['potential']:
                improve = random.randint(1, 4)
            elif age <= 29 and p['overall'] < p['potential']:
                improve = random.randint(0, 2)
            
            net_change = improve - decline
            if net_change != 0:
                is_pitcher = p['position'] in ('SP', 'RP', 'CL')
                if is_pitcher:
                    # Pitchers lose velocity but can maintain control
                    for attr in ['velocity', 'control', 'movement', 'stamina']:
                        adj = random.randint(net_change - 1, net_change + 1)
                        # Control declines slower for cerebral pitchers
                        if attr == 'control' and personality == 'cerebral' and adj < 0:
                            adj = min(0, adj + 1)
                        # Velocity drops faster after 35
                        if attr == 'velocity' and age >= 35 and net_change < 0:
                            adj = min(adj, adj - 1)
                        new_val = max(1, min(99, p[attr] + adj))
                        conn.execute(f'UPDATE players SET {attr} = ? WHERE id = ?', 
                                   (new_val, p['id']))
                else:
                    for attr in ['contact', 'power', 'eye', 'speed', 'fielding']:
                        adj = random.randint(net_change - 1, net_change + 1)
                        # Speed declines fastest with age (dramatic, like real baseball)
                        if attr == 'speed' and net_change < 0:
                            if age >= 39:
                                adj -= 3  # Almost no speed left
                            elif age >= 36:
                                adj -= 2  # Major speed loss
                            elif age >= 33:
                                adj -= 1  # Noticeable decline
                        # Eye can actually improve with age
                        if attr == 'eye' and age >= 30 and personality == 'cerebral':
                            adj = max(0, adj)
                        new_val = max(1, min(99, p[attr] + adj))
                        conn.execute(f'UPDATE players SET {attr} = ? WHERE id = ?',
                                   (new_val, p['id']))
                
                # Recalculate overall
                p_dict = dict(p)
                new_ovr = compute_overall(p_dict, p['position'])
                conn.execute('UPDATE players SET overall = ? WHERE id = ?',
                           (new_ovr, p['id']))
    
    return retirements


def generate_replacement_players(conn, season_year, count=1, position=None):
    """Generate replacement players for retired ones (rookies coming up).
    
    Args:
        conn: database connection
        season_year: current year
        count: how many players to generate
        position: if specified, force this position (e.g. 'SP', 'RP', 'CL')
    """
    max_id = conn.execute('SELECT MAX(CAST(SUBSTR(player_id, 5) AS INTEGER)) FROM players').fetchone()[0] or 0
    idx = max_id + 1
    
    new_players = []
    for _ in range(count):
        if position:
            pos = position
        else:
            pos = random.choice(list(ROSTER_TEMPLATE.keys()))
            if pos == 'UTIL':
                pos = random.choice(BENCH_POSITIONS)
        
        tier = random.choices(['rookie', 'below', 'average'], weights=[50, 30, 20])[0]
        ratings = generate_ratings(pos, tier)
        overall = compute_overall(ratings, pos)
        
        age = random.randint(20, 24)
        birth_year = season_year - age
        
        player = {
            'player_id': generate_player_id(idx),
            'first_name': random.choice(FIRST_NAMES),
            'last_name': random.choice(LAST_NAMES),
            'team_id': None,  # Free agent
            'position': pos,
            'secondary_position': None,
            'bats': random.choices(['R', 'L', 'S'], weights=[55, 30, 15])[0],
            'throws': random.choices(['R', 'L'], weights=[70, 30])[0],
            'birth_year': birth_year,
            'debut_season': season_year,
            'overall': overall,
            'potential': min(99, overall + random.randint(10, 30)),
            'durability': random.randint(60, 90),
            'clutch': random.randint(35, 75),
            'personality': random.choices(PERSONALITIES, weights=PERSONALITY_WEIGHTS, k=1)[0],
            **ratings,
        }
        
        conn.execute('''INSERT INTO players (
            player_id, first_name, last_name, team_id, position, secondary_position,
            bats, throws, birth_year, debut_season,
            contact, power, eye, speed, fielding, arm,
            velocity, control, movement, stamina,
            overall, potential, durability, clutch, personality
        ) VALUES (
            :player_id, :first_name, :last_name, :team_id, :position, :secondary_position,
            :bats, :throws, :birth_year, :debut_season,
            :contact, :power, :eye, :speed, :fielding, :arm,
            :velocity, :control, :movement, :stamina,
            :overall, :potential, :durability, :clutch, :personality
        )''', player)
        
        new_players.append(player)
        idx += 1
    
    return new_players


if __name__ == '__main__':
    populate_league()
