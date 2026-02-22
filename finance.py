"""
UBL Finance System
- Team budgets (vary by market size)
- Payroll tracking
- Budget-aware signing logic
- Luxury tax for over-budget teams
- Revenue sharing
"""
import random

# =========================================================================
# BUDGET TIERS (simulates market size differences)
# =========================================================================

# Teams get assigned a market tier at league setup
MARKET_TIERS = {
    'large':  {'budget_range': (110_000_000, 140_000_000), 'count': 8},
    'medium': {'budget_range': (80_000_000, 110_000_000), 'count': 14},
    'small':  {'budget_range': (55_000_000, 80_000_000), 'count': 8},
}

LUXURY_TAX_THRESHOLD = 120_000_000  # Teams over this pay a penalty
MIN_PAYROLL = 40_000_000  # Salary floor


def assign_team_budgets(conn):
    """Assign budgets to all teams based on market tiers."""
    teams = conn.execute('SELECT id FROM teams ORDER BY id').fetchall()
    team_ids = [t['id'] for t in teams]
    random.shuffle(team_ids)
    
    idx = 0
    for tier_name, tier in MARKET_TIERS.items():
        for _ in range(tier['count']):
            if idx >= len(team_ids):
                break
            budget = random.randint(*tier['budget_range'])
            conn.execute('UPDATE teams SET budget = ? WHERE id = ?',
                        (budget, team_ids[idx]))
            idx += 1
    
    conn.commit()


def calculate_team_payroll(conn, team_id):
    """Sum all active player salaries for a team."""
    result = conn.execute('''
        SELECT COALESCE(SUM(contract_salary), 0) as total
        FROM players
        WHERE team_id = ? AND is_active = 1 AND is_retired = 0
    ''', (team_id,)).fetchone()
    
    payroll = result['total']
    conn.execute('UPDATE teams SET payroll = ? WHERE id = ?', (payroll, team_id))
    return payroll


def update_all_payrolls(conn):
    """Recalculate payroll for every team."""
    teams = conn.execute('SELECT id FROM teams').fetchall()
    for team in teams:
        calculate_team_payroll(conn, team['id'])
    conn.commit()


def get_team_cap_space(conn, team_id):
    """How much cap space does a team have?"""
    team = conn.execute('SELECT budget, payroll FROM teams WHERE id = ?',
                       (team_id,)).fetchone()
    return team['budget'] - team['payroll']


def can_afford_player(conn, team_id, salary):
    """Check if a team can afford a contract."""
    space = get_team_cap_space(conn, team_id)
    return space >= salary


def adjust_budgets_for_new_season(conn):
    """Slightly adjust team budgets each year (revenue fluctuation)."""
    teams = conn.execute('SELECT id, budget FROM teams').fetchall()
    for team in teams:
        # +/- 5% fluctuation
        change = random.uniform(-0.05, 0.08)
        new_budget = int(team['budget'] * (1 + change))
        # Keep within reasonable bounds
        new_budget = max(50_000_000, min(150_000_000, new_budget))
        conn.execute('UPDATE teams SET budget = ? WHERE id = ?',
                    (new_budget, team['id']))
    conn.commit()


# =========================================================================
# LOYALTY SYSTEM
# =========================================================================

def update_player_tenure(conn):
    """Increment tenure for all active players with a team. 
    Loyalty grows with tenure but also with performance."""
    conn.execute('''
        UPDATE players SET team_tenure = team_tenure + 1
        WHERE team_id IS NOT NULL AND is_active = 1 AND is_retired = 0
    ''')
    
    # Loyalty grows based on tenure
    # 1-2 years: +5 loyalty per year
    # 3-5 years: +10 loyalty per year (established)
    # 6+ years: +15 loyalty per year (franchise player)
    conn.execute('''
        UPDATE players SET loyalty = MIN(100,
            CASE 
                WHEN team_tenure >= 6 THEN loyalty + 15
                WHEN team_tenure >= 3 THEN loyalty + 10
                ELSE loyalty + 5
            END
        )
        WHERE team_id IS NOT NULL AND is_active = 1 AND is_retired = 0
    ''')
    
    conn.commit()


def reset_player_loyalty(conn, player_id):
    """Reset loyalty when a player changes teams."""
    conn.execute('UPDATE players SET loyalty = 0, team_tenure = 0 WHERE id = ?',
                (player_id,))


def get_player_value_score(player):
    """Calculate a player's total value considering overall + loyalty + tenure.
    Used for roster decisions instead of raw overall."""
    ovr = player['overall']
    loyalty = player.get('loyalty', 0) or 0
    tenure = player.get('team_tenure', 0) or 0
    salary = player.get('contract_salary', 0) or 0
    
    # Base value is overall rating
    score = ovr * 2
    
    # Loyalty bonus (up to +30 points at max loyalty)
    score += loyalty * 0.3
    
    # Tenure bonus (franchise veterans are harder to cut)
    if tenure >= 8:
        score += 25  # Legend status
    elif tenure >= 5:
        score += 15  # Established veteran
    elif tenure >= 3:
        score += 8   # Familiar face
    elif tenure >= 1:
        score += 3   # At least spent a year
    
    # Salary efficiency (cheaper players are more valuable to keep)
    if salary > 0 and ovr > 0:
        efficiency = ovr / (salary / 1_000_000)
        score += min(10, efficiency)
    
    return score


def format_money(amount):
    """Format dollar amounts for display."""
    if amount >= 1_000_000:
        return f"${amount / 1_000_000:.1f}M"
    elif amount >= 1_000:
        return f"${amount / 1_000:.0f}K"
    return f"${amount:,}"


def format_money_full(amount):
    """Format with full precision."""
    return f"${amount:,.0f}"
