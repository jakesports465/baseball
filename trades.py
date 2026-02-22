"""
UBL Trade Engine v2 — Smart Trade AI
Realistic CPU-to-CPU trades driven by:
  - Team record → contender (buyer) vs rebuilder (seller) vs middling (opportunistic)
  - Budget pressure → over-budget teams dump salary, small-market teams sell high-$ players
  - Positional needs → buyers target weaknesses, sellers flip strengths for prospects
  - Contract awareness → expiring deals are sell-high candidates, long deals add value
  - Trade types: standard swap, salary dump, rental acquisition, prospect-for-vet, blockbuster
  - Rich headlines based on context (deadline urgency, salary movement, prospect upside)

Keeps same public API: execute_trade(), run_trade_deadline()
"""
import random
from collections import defaultdict
from models import get_db
from finance import (calculate_team_payroll, get_team_cap_space, format_money,
                     get_player_value_score)


# Position groups for need assessment
POSITION_GROUPS = {
    'C': ['C'],
    'IF': ['1B', '2B', '3B', 'SS'],
    'OF': ['LF', 'CF', 'RF'],
    'DH': ['DH'],
    'SP': ['SP'],
    'RP': ['RP', 'CL'],
}

# Trade types for headline generation
TRADE_TYPE_STANDARD = 'standard'
TRADE_TYPE_SALARY_DUMP = 'salary_dump'
TRADE_TYPE_RENTAL = 'rental'
TRADE_TYPE_REBUILD = 'rebuild'
TRADE_TYPE_BLOCKBUSTER = 'blockbuster'


# =========================================================================
# TEAM ASSESSMENT (budget-aware, standings-aware)
# =========================================================================

def assess_team_needs(conn, team_id, season_id):
    """Evaluate team situation: roster needs, budget pressure, competitive window."""
    roster = [dict(r) for r in conn.execute(
        'SELECT * FROM players WHERE team_id=? AND is_active=1 AND is_retired=0', (team_id,)
    ).fetchall()]

    team = conn.execute('SELECT * FROM teams WHERE id = ?', (team_id,)).fetchone()
    budget = team['budget'] or 85_000_000
    payroll = team['payroll'] or 0
    cap_space = budget - payroll
    budget_pct = payroll / budget if budget > 0 else 1.0

    needs = {}
    strengths = {}

    for group, positions in POSITION_GROUPS.items():
        group_players = [p for p in roster if p['position'] in positions]
        if not group_players:
            needs[group] = 10
        else:
            avg_ovr = sum(p['overall'] for p in group_players) / len(group_players)
            count = len(group_players)

            if avg_ovr < 45:
                needs[group] = 8
            elif avg_ovr < 55:
                needs[group] = 5
            elif avg_ovr < 65:
                needs[group] = 2
            else:
                strengths[group] = avg_ovr
                needs[group] = 0

            if group == 'SP' and count > 5:
                strengths[group] = max(strengths.get(group, 0), avg_ovr)
            elif group == 'RP' and count > 5:
                strengths[group] = max(strengths.get(group, 0), avg_ovr)

    # Check team record
    standings = conn.execute(
        'SELECT wins, losses FROM standings WHERE team_id=? AND season_id=?',
        (team_id, season_id)
    ).fetchone()

    if standings and (standings['wins'] + standings['losses']) > 0:
        wins = standings['wins']
        losses = standings['losses']
        pct = wins / (wins + losses)
        games_played = wins + losses
    else:
        pct = 0.5
        wins = 0
        losses = 0
        games_played = 0

    games_above_500 = wins - losses

    is_strong_contender = pct > 0.560 or (games_played > 40 and games_above_500 >= 10)
    is_contender = pct > 0.520 and budget_pct < 1.10
    is_seller = pct < 0.430 or (games_played > 40 and games_above_500 <= -10)
    is_salary_dump = budget_pct > 1.05
    is_budget_tight = budget_pct > 0.92

    avg_roster_ovr = sum(p['overall'] for p in roster) / len(roster) if roster else 50
    is_rebuilder = is_seller and avg_roster_ovr < 58

    expensive_players = [p for p in roster
                         if (p['contract_salary'] or 0) >= 5_000_000
                         and p['overall'] < 70]

    rental_candidates = [p for p in roster
                         if (p['contract_years'] or 0) <= 1
                         and p['overall'] >= 60
                         and not is_contender]

    tradeable_vets = []
    if is_seller or is_rebuilder:
        current_year = conn.execute('SELECT year FROM seasons WHERE id=?', (season_id,)).fetchone()
        year = current_year['year'] if current_year else 2025
        tradeable_vets = [p for p in roster
                          if (year - p['birth_year']) >= 29
                          and p['overall'] >= 60]

    return {
        'needs': needs,
        'strengths': strengths,
        'win_pct': pct,
        'wins': wins,
        'losses': losses,
        'games_above_500': games_above_500,
        'is_strong_contender': is_strong_contender,
        'is_contender': is_contender or is_strong_contender,
        'is_seller': is_seller,
        'is_salary_dump': is_salary_dump,
        'is_budget_tight': is_budget_tight,
        'is_rebuilder': is_rebuilder,
        'roster': roster,
        'budget': budget,
        'payroll': payroll,
        'cap_space': cap_space,
        'budget_pct': budget_pct,
        'expensive_players': expensive_players,
        'rental_candidates': rental_candidates,
        'tradeable_vets': tradeable_vets,
        'avg_roster_ovr': avg_roster_ovr,
    }


# =========================================================================
# TRADE VALUE (contract + age + context aware)
# =========================================================================

def compute_trade_value(player, context=None):
    """Compute trade value factoring in contract, age, potential, and context."""
    context = context or {}
    season_year = context.get('season_year', 2025)

    base = player['overall'] * 2
    age = season_year - player['birth_year']
    salary = player.get('contract_salary', 0) or 0
    years_left = player.get('contract_years', 0) or 0

    # Potential adds value for young players
    if age <= 26:
        potential_bonus = (player['potential'] - player['overall']) * 0.8
        base += max(0, potential_bonus)
    elif age <= 28:
        potential_bonus = (player['potential'] - player['overall']) * 0.4
        base += max(0, potential_bonus)

    # Age curve
    if age >= 36:
        base -= (age - 35) * 8
    elif age >= 34:
        base -= (age - 33) * 5
    elif age >= 31:
        base -= (age - 30) * 2
    elif age <= 25:
        base += 10

    # Contract value — team-friendly deals are worth more
    if salary > 0 and player['overall'] > 0:
        salary_m = salary / 1_000_000
        expected_salary_m = max(0.5, (player['overall'] - 40) * 0.35)
        if salary_m < expected_salary_m * 0.7:
            base += 15
        elif salary_m > expected_salary_m * 1.5:
            base -= 10

    # Expiring contracts
    if years_left <= 1:
        if context.get('is_contender_acquiring'):
            base -= 5
        else:
            base -= 15

    # Long expensive contracts are liabilities
    if years_left >= 4 and salary >= 10_000_000:
        base -= 10

    # Contenders pay premium for proven talent
    if context.get('is_contender_acquiring') and player['overall'] >= 70:
        base += 15

    # Salary dump context
    if context.get('is_salary_dump') and salary >= 5_000_000:
        overpay = salary / 1_000_000 - (player['overall'] - 40) * 0.3
        if overpay > 0:
            base -= int(overpay * 3)

    # Scarcity premium
    if player['position'] in ('C', 'SS', 'CL'):
        base += 8

    return max(1, int(base))


# =========================================================================
# TRADE MATCHING
# =========================================================================

def find_trade_partners(conn, season_id):
    """Find trade matches considering buyers, sellers, salary dumps, rentals."""
    teams = conn.execute('SELECT id, name, abbreviation, budget, payroll FROM teams').fetchall()

    season_row = conn.execute('SELECT year FROM seasons WHERE id=?', (season_id,)).fetchone()
    season_year = season_row['year'] if season_row else 2025

    assessments = {}
    for team in teams:
        assessments[team['id']] = assess_team_needs(conn, team['id'], season_id)
        assessments[team['id']]['name'] = team['name']
        assessments[team['id']]['abbreviation'] = team['abbreviation']

    potential_trades = []
    team_ids = list(assessments.keys())

    for i in range(len(team_ids)):
        for j in range(i + 1, len(team_ids)):
            t1_id, t2_id = team_ids[i], team_ids[j]
            t1, t2 = assessments[t1_id], assessments[t2_id]

            # === Contender buys from Seller/Rebuilder ===
            for buyer_id, buyer, sell_id, sell in [(t1_id, t1, t2_id, t2), (t2_id, t2, t1_id, t1)]:
                if buyer['is_contender'] and (sell['is_seller'] or sell['is_rebuilder']):
                    for group in POSITION_GROUPS:
                        b_need = buyer['needs'].get(group, 0)
                        s_has = group in sell['strengths'] or any(
                            p['overall'] >= 65 and p['position'] in POSITION_GROUPS[group]
                            for p in sell['tradeable_vets']
                        )
                        if b_need >= 3 and s_has:
                            score = b_need * 2 + (15 if buyer['is_strong_contender'] else 8)
                            if sell['is_rebuilder']:
                                score += 5
                            potential_trades.append({
                                'buyer': buyer_id, 'seller': sell_id,
                                'need_group': group,
                                'score': score,
                                'trade_type': TRADE_TYPE_REBUILD if sell['is_rebuilder'] else TRADE_TYPE_STANDARD,
                            })

            # === Salary Dump ===
            for dump_id, dump, absorb_id, absorb in [(t1_id, t1, t2_id, t2), (t2_id, t2, t1_id, t1)]:
                if dump['is_salary_dump'] and dump['expensive_players'] and absorb['cap_space'] > 3_000_000:
                    potential_trades.append({
                        'buyer': absorb_id, 'seller': dump_id,
                        'need_group': None,
                        'score': 12 + int(dump['budget_pct'] * 5),
                        'trade_type': TRADE_TYPE_SALARY_DUMP,
                    })

            # === Rental Acquisition ===
            for cont_id, cont, rent_id, rent in [(t1_id, t1, t2_id, t2), (t2_id, t2, t1_id, t1)]:
                if cont['is_contender'] and rent['rental_candidates'] and not rent['is_contender']:
                    for group in POSITION_GROUPS:
                        if cont['needs'].get(group, 0) >= 2:
                            rentals = [p for p in rent['rental_candidates']
                                       if p['position'] in POSITION_GROUPS[group]]
                            if rentals:
                                potential_trades.append({
                                    'buyer': cont_id, 'seller': rent_id,
                                    'need_group': group,
                                    'score': 10 + cont['needs'][group],
                                    'trade_type': TRADE_TYPE_RENTAL,
                                })

            # === Standard need-based swap (middling teams, rare) ===
            if not (t1['is_contender'] or t1['is_seller'] or t2['is_contender'] or t2['is_seller']):
                if random.random() < 0.12:
                    for group in POSITION_GROUPS:
                        t1_need = t1['needs'].get(group, 0)
                        t2_strength = group in t2['strengths']
                        if t1_need >= 5 and t2_strength:
                            potential_trades.append({
                                'buyer': t1_id, 'seller': t2_id,
                                'need_group': group,
                                'score': t1_need,
                                'trade_type': TRADE_TYPE_STANDARD,
                            })

    return potential_trades, assessments


# =========================================================================
# PLAYER SELECTION
# =========================================================================

def _pick_player_to_acquire(assessment, needed_positions, trade_type):
    """Select the player the buyer acquires based on trade type."""
    roster = assessment['roster']

    if trade_type == TRADE_TYPE_SALARY_DUMP:
        candidates = sorted(assessment['expensive_players'],
                            key=lambda p: -(p.get('contract_salary', 0) or 0))
        if candidates:
            return candidates[0]

    if trade_type == TRADE_TYPE_RENTAL:
        candidates = [p for p in assessment.get('rental_candidates', [])
                      if p['position'] in needed_positions and p['overall'] >= 55]
        if candidates:
            return max(candidates, key=lambda p: p['overall'])

    if trade_type == TRADE_TYPE_REBUILD:
        candidates = [p for p in assessment.get('tradeable_vets', [])
                      if p['position'] in needed_positions]
        if not candidates:
            candidates = [p for p in roster
                          if p['position'] in needed_positions and p['overall'] >= 55]
        if candidates:
            return max(candidates, key=lambda p: p['overall'])

    # Standard
    candidates = [p for p in roster
                  if p['position'] in needed_positions and p['overall'] >= 45]
    if not candidates:
        return None

    candidates.sort(key=lambda p: -p['overall'])
    if assessment['is_seller'] or assessment['is_rebuilder']:
        return candidates[0]
    else:
        idx = min(1, len(candidates) - 1)
        return candidates[idx]


def _pick_return_player(buyer, seller, player_going, trade_type, season_year):
    """Select what the seller gets back."""
    buyer_roster = buyer['roster']
    seller_needs = seller['needs']

    going_value = compute_trade_value(player_going, {
        'is_contender_acquiring': buyer['is_contender'],
        'season_year': season_year,
    })

    if trade_type == TRADE_TYPE_SALARY_DUMP:
        cheap_players = [p for p in buyer_roster
                         if (p.get('contract_salary', 0) or 0) <= 2_000_000
                         and p['overall'] >= 30]
        if not cheap_players:
            return None
        cheap_players.sort(key=lambda p: -(p.get('potential', 50) + (5 if (season_year - p['birth_year']) <= 26 else 0)))
        return cheap_players[0]

    if trade_type in (TRADE_TYPE_REBUILD, TRADE_TYPE_RENTAL):
        young_players = [p for p in buyer_roster
                         if (season_year - p['birth_year']) <= 27
                         and p.get('potential', 50) >= 55]
        if young_players:
            discount = 0.6 if trade_type == TRADE_TYPE_REBUILD else 0.7
            young_players.sort(key=lambda p: abs(compute_trade_value(p, {'season_year': season_year}) - going_value * discount))
            return young_players[0]

    # Standard: fill seller's biggest need
    seller_top_need = max(seller_needs, key=seller_needs.get) if seller_needs else None
    return_candidates = []

    if seller_top_need:
        return_positions = POSITION_GROUPS.get(seller_top_need, [])
        return_candidates = [p for p in buyer_roster
                             if p['position'] in return_positions and p['overall'] >= 35]

    if not return_candidates:
        return_candidates = [p for p in buyer_roster
                             if p['overall'] < player_going['overall'] - 3
                             and p['overall'] >= 30]

    if not return_candidates:
        return None

    if buyer['is_contender']:
        target_ratio = 0.65
    else:
        target_ratio = 0.80

    return_candidates.sort(key=lambda p: abs(
        compute_trade_value(p, {'season_year': season_year}) - going_value * target_ratio
    ))
    return return_candidates[0]


# =========================================================================
# TRADE EXECUTION
# =========================================================================

def execute_trade(conn, season_id, game_day):
    """Attempt to execute one trade. Returns trade details or None."""
    potential_trades, assessments = find_trade_partners(conn, season_id)

    if not potential_trades:
        return None

    potential_trades.sort(key=lambda t: -t['score'])
    candidates = potential_trades[:min(12, len(potential_trades))]

    # Weighted random selection
    weights = [t['score'] for t in candidates]
    total = sum(weights)
    if total == 0:
        return None
    roll = random.uniform(0, total)
    cumulative = 0
    trade = candidates[0]
    for t in candidates:
        cumulative += t['score']
        if cumulative >= roll:
            trade = t
            break

    buyer_id = trade['buyer']
    seller_id = trade['seller']
    buyer = assessments[buyer_id]
    seller = assessments[seller_id]
    trade_type = trade['trade_type']
    needed_group = trade.get('need_group')

    season_row = conn.execute('SELECT year FROM seasons WHERE id=?', (season_id,)).fetchone()
    season_year = season_row['year'] if season_row else 2025

    if needed_group:
        needed_positions = POSITION_GROUPS[needed_group]
    else:
        needed_positions = [pos for positions in POSITION_GROUPS.values() for pos in positions]

    player_going = _pick_player_to_acquire(seller, needed_positions, trade_type)
    if not player_going:
        return None

    player_return = _pick_return_player(buyer, seller, player_going, trade_type, season_year)
    if not player_return:
        return None

    # Sanity checks
    if player_going['id'] == player_return['id']:
        return None

    going_value = compute_trade_value(player_going, {
        'is_contender_acquiring': buyer['is_contender'],
        'season_year': season_year,
    })
    return_value = compute_trade_value(player_return, {'season_year': season_year})

    if trade_type == TRADE_TYPE_SALARY_DUMP:
        if return_value > going_value * 4:
            return None
    elif trade_type in (TRADE_TYPE_REBUILD, TRADE_TYPE_RENTAL):
        if return_value > going_value * 3 or return_value < going_value * 0.1:
            return None
    else:
        if return_value > going_value * 2.5 or return_value < going_value * 0.15:
            return None

    buyer_count = len(buyer['roster'])
    seller_count = len(seller['roster'])
    if buyer_count < 21 or seller_count < 21:
        return None

    # Blockbuster detection
    if player_going['overall'] >= 78 or (player_going['overall'] >= 72 and player_return['overall'] >= 65):
        trade_type = TRADE_TYPE_BLOCKBUSTER

    # === EXECUTE ===
    conn.execute('UPDATE players SET team_id = ? WHERE id = ?', (buyer_id, player_going['id']))
    conn.execute('UPDATE players SET team_id = ? WHERE id = ?', (seller_id, player_return['id']))

    # Reset loyalty for traded players
    conn.execute('UPDATE players SET loyalty = 0, team_tenure = 0 WHERE id IN (?, ?)',
                 (player_going['id'], player_return['id']))

    # Update payrolls
    calculate_team_payroll(conn, buyer_id)
    calculate_team_payroll(conn, seller_id)

    buyer_name = buyer['name']
    seller_name = seller['name']
    p1_name = f"{player_going['first_name']} {player_going['last_name']}"
    p2_name = f"{player_return['first_name']} {player_return['last_name']}"

    conn.execute('''
        INSERT INTO transactions (season_id, game_day, type, player_id, from_team_id, to_team_id, details)
        VALUES (?, ?, 'trade', ?, ?, ?, ?)
    ''', (season_id, game_day, player_going['id'], seller_id, buyer_id,
          f"Traded to {buyer_name} for {p2_name}"))

    conn.execute('''
        INSERT INTO transactions (season_id, game_day, type, player_id, from_team_id, to_team_id, details)
        VALUES (?, ?, 'trade', ?, ?, ?, ?)
    ''', (season_id, game_day, player_return['id'], buyer_id, seller_id,
          f"Traded to {seller_name} for {p1_name}"))

    headline = _generate_trade_headline(
        buyer_name, seller_name, player_going, player_return,
        trade_type, buyer, seller, season_year
    )

    conn.execute('''
        INSERT INTO news (season_id, game_day, headline, category, related_team_id, related_player_id)
        VALUES (?, ?, ?, 'trade', ?, ?)
    ''', (season_id, game_day, headline, buyer_id, player_going['id']))

    conn.commit()

    return {
        'player_acquired': dict(player_going),
        'player_sent': dict(player_return),
        'acquiring_team': buyer_name,
        'sending_team': seller_name,
        'headline': headline,
        'trade_type': trade_type,
    }


# =========================================================================
# TRADE DEADLINE
# =========================================================================

def run_trade_deadline(conn, season_id, game_day, num_trades=None):
    """Run the trade deadline. Volume scales with contender/seller disparity."""

    if num_trades is None:
        teams = conn.execute('SELECT id FROM teams').fetchall()
        contenders = 0
        sellers = 0
        for t in teams:
            a = assess_team_needs(conn, t['id'], season_id)
            if a['is_contender']:
                contenders += 1
            if a['is_seller']:
                sellers += 1

        activity_level = min(contenders, sellers)
        base = max(3, activity_level)
        num_trades = random.randint(base, base + 6)

    trades = []
    attempts = 0
    max_attempts = num_trades * 3

    while len(trades) < num_trades and attempts < max_attempts:
        trade = execute_trade(conn, season_id, game_day)
        if trade:
            trades.append(trade)
        attempts += 1

    if trades:
        blockbusters = sum(1 for t in trades if t.get('trade_type') == TRADE_TYPE_BLOCKBUSTER)
        salary_dumps = sum(1 for t in trades if t.get('trade_type') == TRADE_TYPE_SALARY_DUMP)

        if blockbusters >= 2:
            recap = f"WILD Deadline Day: {len(trades)} Deals Including {blockbusters} Blockbusters"
        elif salary_dumps >= 2:
            recap = f"Budget Crunch Deadline: {len(trades)} Deals, {salary_dumps} Salary Dumps"
        elif len(trades) >= 7:
            recap = f"Frantic Deadline: {len(trades)} Trades Shake Up Playoff Race"
        elif len(trades) >= 4:
            recap = f"Active Deadline: {len(trades)} Deals Completed Before Buzzer"
        elif len(trades) >= 2:
            recap = f"Trade Deadline Recap: {len(trades)} Deals Go Down"
        else:
            recap = f"Quiet Deadline: Just {len(trades)} Trade{'s' if len(trades) != 1 else ''} Before Cutoff"

        conn.execute('''
            INSERT INTO news (season_id, game_day, headline, category)
            VALUES (?, ?, ?, 'trade')
        ''', (season_id, game_day, recap))
        conn.commit()

    return trades


# =========================================================================
# HEADLINE GENERATION
# =========================================================================

def _generate_trade_headline(buyer_name, seller_name, player_going, player_return,
                              trade_type, buyer, seller, season_year):
    """Generate a contextual headline based on trade type and players involved."""

    p1 = f"{player_going['first_name']} {player_going['last_name']}"
    p2 = f"{player_return['first_name']} {player_return['last_name']}"
    p1_pos = player_going['position']
    p1_ovr = player_going['overall']
    p2_ovr = player_return['overall']
    p1_salary = player_going.get('contract_salary', 0) or 0
    p2_salary = player_return.get('contract_salary', 0) or 0
    p1_age = season_year - player_going['birth_year']
    p2_age = season_year - player_return['birth_year']
    salary_diff = p1_salary - p2_salary

    # === BLOCKBUSTER ===
    if trade_type == TRADE_TYPE_BLOCKBUSTER:
        templates = [
            f"BLOCKBUSTER: {buyer_name} Land Star {p1_pos} {p1}, Send {p2} to {seller_name}",
            f"MASSIVE DEAL: {p1} Headed to {buyer_name} in Franchise-Altering Trade",
            f"BREAKING: {buyer_name} Go All-In, Acquire {p1} from {seller_name}",
            f"STUNNER: {p1} ({p1_ovr} OVR) Traded to {buyer_name} for {p2}",
            f"Seismic Shift: {buyer_name} Swing Blockbuster for {p1}",
            f"League on Notice: {buyer_name} Acquire {p1} in Monster Deal",
            f"The Big One: {buyer_name} Land {p1}, Emerge as Title Favorites",
        ]
        if buyer['is_strong_contender']:
            templates.extend([
                f"Arms Race: League-Best {buyer_name} Add {p1} for Playoff Push",
                f"Loaded Up: {buyer_name} Acquire {p1}, Now Clear Favorites",
            ])
        return random.choice(templates)

    # === SALARY DUMP ===
    if trade_type == TRADE_TYPE_SALARY_DUMP:
        salary_str = format_money(p1_salary)
        saved_str = format_money(salary_diff) if salary_diff > 0 else format_money(p1_salary)
        templates = [
            f"Salary Dump: {seller_name} Ship {p1} ({salary_str}) to {buyer_name} for {p2}",
            f"Budget Move: {seller_name} Shed {saved_str} by Trading {p1} to {buyer_name}",
            f"Cap Relief: {seller_name} Move {p1}'s {salary_str} Contract to {buyer_name}",
            f"{seller_name} Cut Payroll, Send {p1} to {buyer_name} in Salary Swap",
            f"Money Ball: {seller_name} Dump {p1}'s Contract, Save {saved_str}",
            f"Payroll Purge: {seller_name} Trade {p1} ({salary_str}/yr) to Free Up Space",
            f"Financial Flexibility: {seller_name} Move {p1} to {buyer_name}, Clear Cap Room",
        ]
        if seller['budget_pct'] > 1.15:
            templates.append(f"FIRE SALE: Cash-Strapped {seller_name} Forced to Move {p1} ({salary_str})")
        return random.choice(templates)

    # === REBUILD ===
    if trade_type == TRADE_TYPE_REBUILD:
        templates = [
            f"Rebuild Mode: {seller_name} Deal {p1} to {buyer_name} for Young {p2}",
            f"Seller's Market: {seller_name} Flip Vet {p1} for Prospect {p2}",
            f"Future First: {seller_name} Trade {p1} to {buyer_name}, Invest in Youth",
            f"{seller_name} Sell Off: {p1} Headed to {buyer_name}; {p2} ({p2_age}) Comes Back",
            f"Retool: {seller_name} Move {p1} ({p1_pos}, {p1_ovr} OVR) to Contending {buyer_name}",
            f"Building Blocks: {seller_name} Acquire {p2_age}-Year-Old {p2} in {p1} Deal",
        ]
        if seller['is_rebuilder'] and seller['games_above_500'] <= -15:
            templates.extend([
                f"White Flag: {seller_name} ({seller['wins']}-{seller['losses']}) Ship Out {p1}",
                f"Tank Mode: Cellar-Dwelling {seller_name} Deal {p1} for Prospect {p2}",
            ])
        if buyer['is_strong_contender']:
            templates.append(f"Contender Gets Stronger: {buyer_name} Add {p1} from Rebuilding {seller_name}")
        return random.choice(templates)

    # === RENTAL ===
    if trade_type == TRADE_TYPE_RENTAL:
        templates = [
            f"Rental: {buyer_name} Add {p1} for Playoff Push, Contract Expires After Season",
            f"Short-Term Fix: {buyer_name} Acquire {p1} on Expiring Deal",
            f"Playoff Rental: {buyer_name} Grab {p1} ({p1_pos}) from {seller_name}",
            f"{buyer_name} Rent {p1} for Stretch Run, Send {p2} to {seller_name}",
            f"Win-Now Move: {buyer_name} Acquire Expiring {p1} for Postseason",
            f"Deadline Pickup: {buyer_name} Add {p1} ({p1_ovr} OVR, Expiring) for {p2}",
        ]
        return random.choice(templates)

    # === STANDARD ===
    templates = [
        f"TRADE: {buyer_name} Acquire {p1} from {seller_name} for {p2}",
        f"DEAL DONE: {p1} Headed to {buyer_name} in Swap for {p2}",
        f"{buyer_name} Land {p1}, Send {p2} to {seller_name}",
        f"Swap: {p1} ({p1_pos}, {p1_ovr} OVR) to {buyer_name}; {p2} ({p2_ovr} OVR) to {seller_name}",
        f"{buyer_name} Acquire {p1_pos} {p1} from {seller_name} in Even Swap",
    ]

    if p1_ovr >= 75:
        templates.append(f"BIG MOVE: {buyer_name} Swing Deal for {p1_ovr}-OVR {p1_pos} {p1}")
    if abs(p1_ovr - p2_ovr) <= 5:
        templates.append(f"Straight Swap: {buyer_name} and {seller_name} Exchange {p1} and {p2}")
    if buyer['is_contender']:
        templates.append(f"Upgrade: Contending {buyer_name} Add {p1} ({p1_pos}) in Trade with {seller_name}")

    return random.choice(templates)
