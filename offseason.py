"""
UBL Offseason System
- Contract management with budget constraints
- Free agency respects team cap space
- Roster cuts use loyalty/value score (not just raw OVR)
- Tenure tracking
"""
import random
from collections import defaultdict
from models import get_db
from finance import (calculate_team_payroll, update_all_payrolls, can_afford_player,
                     get_team_cap_space, get_player_value_score, format_money,
                     update_player_tenure, reset_player_loyalty, adjust_budgets_for_new_season,
                     assign_team_budgets)
from player_generator import (FIRST_NAMES, LAST_NAMES, ROSTER_TEMPLATE, BENCH_POSITIONS,
                              PERSONALITIES, generate_ratings, compute_overall, generate_player_id)


# =========================================================================
# CONTRACT MANAGEMENT
# =========================================================================

SALARY_BY_OVERALL = {
    90: 25000000, 85: 18000000, 80: 12000000, 75: 8000000,
    70: 5000000, 65: 3000000, 60: 2000000, 55: 1500000,
    50: 1000000, 45: 750000, 0: 500000,
}

def calculate_salary(overall, age):
    """Calculate a player's market salary based on overall and age."""
    base = 500000
    for threshold, salary in sorted(SALARY_BY_OVERALL.items(), reverse=True):
        if overall >= threshold:
            base = salary
            break
    if age <= 26:
        base = int(base * 0.7)
    elif age >= 37:
        base = int(base * 0.5)
    elif age >= 34:
        base = int(base * 0.8)
    base = int(base * random.uniform(0.85, 1.15))
    return base


def calculate_contract_years(overall, age):
    if age >= 36: return 1
    elif age >= 33: return random.choice([1, 2])
    elif overall >= 85: return random.choice([4, 5, 6])
    elif overall >= 75: return random.choice([3, 4, 5])
    elif overall >= 65: return random.choice([2, 3, 4])
    elif overall >= 55: return random.choice([2, 3])
    else: return random.choice([1, 2])


def retire_unsigned_free_agents(conn, season_year):
    """Aggressively clean up the FA pool each offseason.
    
    Players who've been unsigned free agents are pressured to retire based on:
    - Age + OVR combination (old + bad = definitely retire)
    - Time as FA (longer unsigned = more likely to retire)
    - Pool size management with HARD CAP
    
    Target: FA pool should stay under ~60 players (2 per team).
    Hard cap: After probabilistic pass, force-retire worst FAs until pool ≤ 60.
    """
    fas = conn.execute('''
        SELECT id, first_name, last_name, overall, position, birth_year, 
               debut_season, potential, durability, personality
        FROM players 
        WHERE is_free_agent = 1 AND is_active = 1 AND is_retired = 0
    ''').fetchall()
    
    fa_count = len(fas)
    retirements = []
    
    # Pool pressure: if FA pool > 40, add extra retirement chance
    pool_pressure = max(0, (fa_count - 40) * 0.012)  # +1.2% per FA over 40
    
    for row in fas:
        p = dict(row)
        age = season_year - p['birth_year']
        ovr = p['overall']
        years_in_system = season_year - p['debut_season']
        
        retire_chance = pool_pressure  # Base from pool size
        
        # === AGE + OVR MATRIX ===
        # Much more aggressive for unsigned FAs — if no team wants you, time to retire
        if age >= 38:
            retire_chance += 0.95
        elif age >= 36:
            if ovr < 55: retire_chance += 0.95
            elif ovr < 65: retire_chance += 0.80
            elif ovr < 75: retire_chance += 0.50
            else: retire_chance += 0.20
        elif age >= 34:
            if ovr < 50: retire_chance += 0.90
            elif ovr < 55: retire_chance += 0.75
            elif ovr < 65: retire_chance += 0.55
            elif ovr < 75: retire_chance += 0.25
            else: retire_chance += 0.10
        elif age >= 32:
            if ovr < 45: retire_chance += 0.85
            elif ovr < 50: retire_chance += 0.65
            elif ovr < 55: retire_chance += 0.45
            elif ovr < 65: retire_chance += 0.25
            else: retire_chance += 0.08
        elif age >= 30:
            if ovr < 40: retire_chance += 0.80
            elif ovr < 50: retire_chance += 0.55
            elif ovr < 55: retire_chance += 0.35
            elif ovr < 60: retire_chance += 0.20
            else: retire_chance += 0.05
        elif age >= 28:
            if ovr < 40: retire_chance += 0.75
            elif ovr < 50: retire_chance += 0.45
            elif ovr < 55: retire_chance += 0.25
            elif ovr < 60: retire_chance += 0.12
            else: retire_chance += 0.03
        elif age >= 26:
            if ovr < 35: retire_chance += 0.70
            elif ovr < 45: retire_chance += 0.40
            elif ovr < 50: retire_chance += 0.20
            elif ovr < 55: retire_chance += 0.10
        else:
            # Under 26 — failed prospects
            if ovr < 35: retire_chance += 0.80
            elif ovr < 40: retire_chance += 0.55
            elif ovr < 45: retire_chance += 0.30
            elif ovr < 50: retire_chance += 0.15
        
        # Long-time unsigned FAs give up
        if years_in_system >= 6 and ovr < 65:
            retire_chance += 0.30
        elif years_in_system >= 4 and ovr < 60:
            retire_chance += 0.20
        elif years_in_system >= 3 and ovr < 55:
            retire_chance += 0.15
        
        retire_chance = max(0, min(0.98, retire_chance))
        
        if random.random() < retire_chance:
            conn.execute(
                'UPDATE players SET is_retired = 1, is_active = 0, is_free_agent = 0, retirement_season = ? WHERE id = ?',
                (season_year, p['id'])
            )
            retirements.append(p)
    
    conn.commit()
    
    # === HARD CAP: Force-retire worst FAs until pool ≤ 60 ===
    MAX_FA_POOL = 60
    remaining = conn.execute('''
        SELECT id, overall, birth_year FROM players 
        WHERE is_free_agent = 1 AND is_active = 1 AND is_retired = 0
        ORDER BY overall ASC, birth_year ASC
    ''').fetchall()
    
    if len(remaining) > MAX_FA_POOL:
        excess = len(remaining) - MAX_FA_POOL
        for fa in remaining[:excess]:
            conn.execute(
                'UPDATE players SET is_retired = 1, is_active = 0, is_free_agent = 0, retirement_season = ? WHERE id = ?',
                (season_year, fa['id'])
            )
            retirements.append(dict(fa))
        conn.commit()
    
    return retirements


def decrement_contracts(conn):
    conn.execute('''
        UPDATE players SET contract_years = contract_years - 1
        WHERE is_active = 1 AND is_retired = 0 AND contract_years > 0
    ''')
    expiring = conn.execute('''
        SELECT id, first_name, last_name, team_id, overall, position, loyalty, team_tenure
        FROM players
        WHERE is_active = 1 AND is_retired = 0 AND contract_years <= 0 AND is_free_agent = 0
    ''').fetchall()
    for p in expiring:
        conn.execute('''
            UPDATE players SET is_free_agent = 1, team_id = NULL,
                               loyalty = 0, team_tenure = 0
            WHERE id = ?
        ''', (p['id'],))
    conn.commit()
    return expiring


# =========================================================================
# FREE AGENCY (BUDGET-AWARE)
# =========================================================================

def get_free_agents(conn):
    return conn.execute('''
        SELECT * FROM players 
        WHERE is_free_agent = 1 AND is_active = 1 AND is_retired = 0
        ORDER BY overall DESC
    ''').fetchall()


def get_team_needs(conn, team_id):
    roster = conn.execute('''
        SELECT position FROM players 
        WHERE team_id = ? AND is_active = 1 AND is_retired = 0 AND roster_status = 'active'
    ''', (team_id,)).fetchall()
    position_counts = defaultdict(int)
    for p in roster:
        position_counts[p['position']] += 1
    needs = []
    ideal = {'C': 2, '1B': 1, '2B': 1, 'SS': 1, '3B': 1, 'LF': 1, 'CF': 1, 'RF': 1,
             'DH': 1, 'SP': 5, 'RP': 5, 'CL': 1}
    for pos, count in ideal.items():
        current = position_counts.get(pos, 0)
        if current < count:
            needs.extend([pos] * (count - current))
    total = len(roster)
    if total < 25:
        needs.append('ANY')
    return needs, total


def run_free_agency(conn, season_id):
    """Process free agency constrained by team budgets."""
    season = conn.execute('SELECT year FROM seasons WHERE id = ?', (season_id,)).fetchone()
    year = season['year']
    update_all_payrolls(conn)
    signings = []
    teams = conn.execute('SELECT id, name, budget, payroll FROM teams ORDER BY id').fetchall()
    free_agents = list(get_free_agents(conn))
    if not free_agents:
        return signings
    team_list = list(teams)
    
    for signing_round in range(5):
        random.shuffle(team_list)
        for team in team_list:
            needs, roster_size = get_team_needs(conn, team['id'])
            if not needs or roster_size >= 25 or not free_agents:
                continue
            cap_space = get_team_cap_space(conn, team['id'])
            if cap_space <= 500000:
                continue
            
            best_match = None
            best_score = -1
            best_salary = 0
            
            for fa in free_agents:
                if fa['is_retired'] or not fa['is_free_agent']:
                    continue
                fa_age = year - fa['birth_year']
                salary = calculate_salary(fa['overall'], fa_age)
                
                # Budget check — can't sign what you can't afford
                if salary > cap_space:
                    if salary > cap_space * 1.5:
                        continue
                    salary = max(500000, int(cap_space * 0.85))
                
                score = fa['overall']
                if fa['position'] in needs: score += 20
                elif 'ANY' in needs: score += 5
                if fa_age >= 36: score -= 15
                elif fa_age >= 33: score -= 5
                if fa_age <= 26: score += 10
                
                # Tight budget teams prefer cheaper options
                if cap_space < 10_000_000:
                    score += max(0, (5_000_000 - salary) / 500_000)
                
                if score > best_score:
                    best_score = score
                    best_match = fa
                    best_salary = salary
            
            if best_match:
                age = year - best_match['birth_year']
                years = calculate_contract_years(best_match['overall'], age)
                salary = best_salary
                
                conn.execute('''
                    UPDATE players SET 
                        team_id = ?, is_free_agent = 0, 
                        contract_years = ?, contract_salary = ?,
                        loyalty = 0, team_tenure = 0, roster_status = 'active'
                    WHERE id = ?
                ''', (team['id'], years, salary, best_match['id']))
                calculate_team_payroll(conn, team['id'])
                
                signing = {
                    'player_id': best_match['id'],
                    'player_name': f"{best_match['first_name']} {best_match['last_name']}",
                    'position': best_match['position'],
                    'overall': best_match['overall'],
                    'team_id': team['id'],
                    'team_name': team['name'],
                    'years': years,
                    'salary': salary,
                    'age': age,
                }
                signings.append(signing)
                free_agents = [fa for fa in free_agents if fa['id'] != best_match['id']]
                
                sal_str = format_money(salary)
                conn.execute('''
                    INSERT INTO transactions (season_id, type, player_id, to_team_id, details)
                    VALUES (?, 'signing', ?, ?, ?)
                ''', (season_id, best_match['id'], team['id'],
                      f"{years}yr/{sal_str} contract"))
                headline_templates = [
                    f"{signing['player_name']} Signs {years}-Year, {sal_str} Deal with {team['name']}",
                    f"Free Agent {signing['player_name']} ({signing['position']}) Joins {team['name']} — {years}yr/{sal_str}",
                    f"{team['name']} Land {signing['player_name']} on {years}-Year Contract Worth {sal_str}",
                ]
                import random as _r
                conn.execute('''
                    INSERT INTO news (season_id, game_day, headline, category, related_team_id)
                    VALUES (?, 0, ?, 'signing', ?)
                ''', (season_id, _r.choice(headline_templates), team['id']))
    conn.commit()
    return signings


# =========================================================================
# ROSTER MANAGEMENT (LOYALTY-AWARE)
# =========================================================================

def trim_rosters(conn, max_roster=25):
    """Trim using VALUE SCORE (overall + loyalty + tenure), not just OVR."""
    teams = conn.execute('SELECT id, name FROM teams').fetchall()
    released = []
    for team in teams:
        roster = conn.execute('''
            SELECT id, first_name, last_name, overall, position,
                   loyalty, team_tenure, contract_salary
            FROM players 
            WHERE team_id = ? AND is_active = 1 AND is_retired = 0 AND roster_status = 'active'
        ''', (team['id'],)).fetchall()
        if len(roster) <= max_roster:
            continue
        roster_scored = [(get_player_value_score(p), p) for p in roster]
        roster_scored.sort(key=lambda x: x[0])
        while len(roster_scored) > max_roster:
            _, worst = roster_scored.pop(0)
            conn.execute('''
                UPDATE players SET team_id = NULL, is_free_agent = 1, 
                    contract_years = 0, loyalty = 0, team_tenure = 0
                WHERE id = ?
            ''', (worst['id'],))
            released.append({
                'player': f"{worst['first_name']} {worst['last_name']}",
                'team': team['name'],
                'overall': worst['overall'],
                'loyalty': worst['loyalty'] or 0,
                'tenure': worst['team_tenure'] or 0,
            })
        calculate_team_payroll(conn, team['id'])
    conn.commit()
    return released


def fill_rosters(conn, season_year, min_roster=25):
    """Fill roster gaps with position-aware replacement players.
    
    Ensures each team has enough pitchers (5 SP, 4+ RP, 1 CL minimum)
    and fills to 25 total players.
    """
    from player_generator import generate_replacement_players
    teams = conn.execute('SELECT id, name FROM teams').fetchall()
    for team in teams:
        roster = conn.execute('''
            SELECT id, position FROM players 
            WHERE team_id = ? AND is_active = 1 AND is_retired = 0 AND roster_status = 'active'
        ''', (team['id'],)).fetchall()
        count = len(roster)
        
        # Count positions
        pos_counts = defaultdict(int)
        for p in roster:
            pos_counts[p['position']] += 1
        
        # Determine specific position needs (minimum pitcher requirements)
        needed_positions = []
        sp_deficit = max(0, 5 - pos_counts.get('SP', 0))
        rp_deficit = max(0, 4 - pos_counts.get('RP', 0))
        cl_deficit = max(0, 1 - pos_counts.get('CL', 0))
        
        needed_positions.extend(['SP'] * sp_deficit)
        needed_positions.extend(['RP'] * rp_deficit)
        needed_positions.extend(['CL'] * cl_deficit)
        
        # Fill remaining slots to reach 25 (general needs)
        total_needed = max(0, min_roster - count)
        position_fills = total_needed
        
        # Generate position-specific replacements first
        for pos in needed_positions:
            if position_fills <= 0:
                break
            new_players = generate_replacement_players(conn, season_year, 1, position=pos)
            for np in new_players:
                conn.execute('''
                    UPDATE players SET team_id = ?, is_active = 1, roster_status = 'active',
                        loyalty = 0, team_tenure = 0
                    WHERE player_id = ?
                ''', (team['id'], np['player_id']))
            position_fills -= 1
        
        # Fill any remaining deficit with general players
        if position_fills > 0:
            new_players = generate_replacement_players(conn, season_year, position_fills)
            for np in new_players:
                conn.execute('''
                    UPDATE players SET team_id = ?, is_active = 1, roster_status = 'active',
                        loyalty = 0, team_tenure = 0
                    WHERE player_id = ?
                ''', (team['id'], np['player_id']))
    conn.commit()


def _cleanup_fa_pool(conn, season_year):
    """Retire marginal free agents who won't get signed.
    
    After free agency signing, anyone still unsigned with low OVR 
    should retire — they're organizational filler, not real prospects.
    Keeps the FA pool lean and meaningful (target: 50-120 quality FAs).
    """
    fas = conn.execute('''
        SELECT id, birth_year, overall, potential, is_free_agent
        FROM players WHERE is_free_agent = 1 AND is_active = 1 AND is_retired = 0
    ''').fetchall()
    
    retired_count = 0
    for fa in fas:
        age = season_year - fa['birth_year']
        ovr = fa['overall']
        pot = fa['potential']
        
        should_retire = False
        
        # Failed prospects: young + low ceiling = never going to make it
        if age <= 25 and ovr < 40 and pot < 55:
            should_retire = True
        elif age <= 25 and ovr < 35:
            should_retire = True
        
        # Marginal players: not good enough for any team
        if ovr < 40 and age >= 26:
            should_retire = True
        elif ovr < 45 and age >= 30:
            should_retire = True
        elif ovr < 50 and age >= 33:
            should_retire = True
        elif ovr < 55 and age >= 36:
            should_retire = True
        
        # Old FAs: if you're 38+ and still unsigned, it's over
        if age >= 38:
            if random.random() < 0.80:
                should_retire = True
        elif age >= 35:
            if ovr < 60 and random.random() < 0.50:
                should_retire = True
        
        if should_retire:
            conn.execute(
                'UPDATE players SET is_retired = 1, is_active = 0, retirement_season = ? WHERE id = ?',
                (season_year, fa['id']))
            retired_count += 1
    
    conn.commit()
    return retired_count


def cleanup_dev_pools(conn, season_year, max_dev=125, target_open_slots=7):
    """Release only true busts and age-outs from development pools.
    
    With 125-man dev pools, there's plenty of room. Only release:
    - True busts: OVR < 30 and 3+ years in system
    - Age-outs: 28+ years old and still in minors with OVR < 50
    - Stalled prospects: 5+ years in system with OVR barely improving
    
    Released prospects become free agents (decent ones) or retire (low OVR).
    Prospects STAY on their drafted team and develop — this isn't aggressive pruning.
    """
    from draft import MAX_DEV_POOL
    max_dev = MAX_DEV_POOL
    
    teams = conn.execute('SELECT id, name FROM teams').fetchall()
    released = []
    
    for team in teams:
        dev_players = conn.execute('''
            SELECT id, first_name, last_name, birth_year, overall, potential, 
                   position, debut_season, dev_level
            FROM players 
            WHERE team_id = ? AND roster_status = 'minors' AND is_active = 1 AND is_retired = 0
            ORDER BY 
                (potential * 2 + overall) ASC,
                overall ASC
        ''', (team['id'],)).fetchall()
        
        current_count = len(dev_players)
        
        for p in dev_players:
            age = season_year - p['birth_year']
            ovr = p['overall']
            years_in = season_year - p['debut_season']
            
            should_release = False
            
            # True busts — very low OVR after real development time
            if ovr < 28 and years_in >= 3:
                should_release = True
            
            # Age-outs — too old for minors and not good enough
            if age >= 29 and ovr < 50:
                should_release = True
            elif age >= 27 and ovr < 40:
                should_release = True
            
            # Stalled prospects — 6+ years, still in low minors
            if years_in >= 6 and ovr < 45 and (p['dev_level'] or 'rookie') in ('rookie', 'A'):
                should_release = True
            
            # Pool overflow (shouldn't happen often with 125 cap)
            if current_count > max_dev:
                if ovr < 35:
                    should_release = True
                    current_count -= 1
            
            if should_release:
                if ovr < 35 or age >= 32:
                    # Too bad or too old — retire from organized ball
                    conn.execute(
                        'UPDATE players SET is_retired = 1, is_active = 0, roster_status = NULL, dev_level = NULL, retirement_season = ? WHERE id = ?',
                        (season_year, p['id'])
                    )
                else:
                    # Release to free agency — they might get picked up
                    conn.execute('''
                        UPDATE players SET team_id = NULL, is_free_agent = 1, 
                        roster_status = NULL, dev_level = NULL WHERE id = ?
                    ''', (p['id'],))
                released.append(dict(p))
                current_count -= 1
    
    conn.commit()
    return released


# =========================================================================
# FULL OFFSEASON FLOW
# =========================================================================

def run_full_offseason(conn, season_id, new_year):
    """Complete offseason with budget constraints, loyalty, extensions, and rich headlines."""
    from draft import develop_minor_leaguers, generate_draft_class, develop_free_agents, run_full_draft
    from player_generator import age_players
    from news_generator import (negotiate_extensions, generate_retirement_headlines,
                                generate_promotion_headlines, generate_cut_headlines,
                                generate_offseason_recap)
    
    summary = {
        'expired_contracts': [],
        'retirements': [],
        'promoted': [],
        'signings': [],
        'released': [],
        'extensions': [],
    }
    
    # 1. Update tenure & loyalty for all players
    update_player_tenure(conn)
    
    # 1b. Clear all injuries for new season
    conn.execute('''
        UPDATE players SET injury_type = NULL, injury_days = 0, 
        roster_status = 'active' 
        WHERE roster_status = 'injured'
    ''')
    conn.execute('''
        UPDATE players SET injury_type = NULL, injury_days = 0
        WHERE injury_type IS NOT NULL
    ''')
    
    # 2. Adjust team budgets for new year
    adjust_budgets_for_new_season(conn)
    
    # 3. Contract extensions BEFORE expiration — stars may re-sign
    extensions, ext_stories = negotiate_extensions(conn, season_id)
    summary['extensions'] = extensions
    
    # 4. Expire remaining contracts (those who didn't extend)
    expired = decrement_contracts(conn)
    summary['expired_contracts'] = expired
    
    # 5. Age + retirements
    retirements = age_players(conn, new_year)
    summary['retirements'] = retirements
    conn.commit()
    
    # 5b. Retirement headlines
    generate_retirement_headlines(conn, season_id, retirements)
    
    # 6. Develop minor leaguers
    try:
        promoted = develop_minor_leaguers(conn, new_year)
        summary['promoted'] = promoted
        # 6b. Promotion headlines
        generate_promotion_headlines(conn, season_id, promoted)
    except Exception as e:
        print(f"  Warning: minor league development error: {e}")
        summary['promoted'] = []
    
    # 6c. Develop free agents (they still train, just slower)
    try:
        fa_developed = develop_free_agents(conn, new_year)
        summary['fa_developed'] = len(fa_developed)
    except Exception as e:
        print(f"  Warning: FA development error: {e}")
        summary['fa_developed'] = 0
    
    # 7. Free agency (budget-constrained)
    signings = run_free_agency(conn, season_id)
    summary['signings'] = signings
    
    # 7b. FA pool cleanup — aggressively retire unsigned FAs
    fa_cleanup = retire_unsigned_free_agents(conn, new_year)
    summary['fa_retired'] = len(fa_cleanup)
    
    # 8. Fill roster holes
    fill_rosters(conn, new_year)
    
    # 9. Trim rosters (loyalty-aware)
    released = trim_rosters(conn)
    summary['released'] = released
    
    # 9b. Cut headlines
    generate_cut_headlines(conn, season_id, released)
    
    # 10. Final payroll recalc
    update_all_payrolls(conn)
    
    # 11. Dev pool cleanup — release worst prospects to make room for draft picks
    try:
        cleanup_dev_pools(conn, new_year)
    except Exception as e:
        print(f"  Warning: dev pool cleanup error: {e}")
    
    # 12. Draft class — generate for the NEXT season so it's ready when user visits /draft
    # Try to find new season; if not created yet, use current season_id
    try:
        new_season = conn.execute('SELECT id FROM seasons WHERE year = ?', (new_year,)).fetchone()
        draft_season_id = new_season['id'] if new_season else season_id
        generate_draft_class(conn, draft_season_id)
        
        # 12b. Auto-draft if no picks have been made yet (AI handles all picks)
        existing_picks = conn.execute('SELECT COUNT(*) FROM draft_picks WHERE season_id=?', (draft_season_id,)).fetchone()[0]
        if existing_picks == 0:
            draft_picks = run_full_draft(conn, draft_season_id)
            summary['draft_picks'] = len(draft_picks)
        
        # 12c. Post-draft FA cleanup — retire failed prospects who washed out
        fa_cleanup2 = retire_unsigned_free_agents(conn, new_year)
        summary['fa_retired'] = summary.get('fa_retired', 0) + len(fa_cleanup2)
    except Exception as e:
        print(f"  Warning: draft/cleanup error: {e}")
    
    # 13. Offseason recap headline
    generate_offseason_recap(conn, season_id, summary)
    
    conn.commit()
    return summary
