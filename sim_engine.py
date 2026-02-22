"""
UBL Game Simulation Engine
Simulates baseball games at-bat by at-bat using player ratings.
Returns full box scores, play-by-play, and stat lines.
Includes clubhouse chemistry system based on player personalities.
"""
import random
import math
from models import get_db


# =========================================================================
# CLUBHOUSE CHEMISTRY SYSTEM
# =========================================================================

def compute_team_chemistry(roster):
    """Compute a team chemistry modifier from roster personalities.
    
    Returns a float from -0.03 to +0.04 that modifies player performance.
    
    Personality effects:
    - 'leader': +0.5 per leader (capped). Leaders unify the clubhouse.
    - 'cerebral': +0.3 per cerebral. Smart players make everyone better.
    - 'gritty': +0.2 per gritty. Effort is contagious.
    - 'clutch': +0.15 per clutch player. Big-game energy lifts all.
    - 'quiet': +0.05 per quiet. Neutral, stable presence.
    - 'normal': 0. No effect.
    - 'flashy': -0.1 per flashy if >2. One flashy guy is fun; too many = distraction.
    - 'hothead': -0.4 per hothead. Clubhouse cancer. Multiple = toxic.
    
    Additional rules:
    - 2+ leaders cancel out 1 hothead's damage
    - Teams with 0 leaders get a small penalty
    - Star players (OVR 80+) with 'leader' personality get double bonus
    """
    if not roster:
        return 0.0
    
    personality_counts = {}
    star_leaders = 0
    
    for p in roster:
        pers = p.get('personality', 'normal') or 'normal'
        personality_counts[pers] = personality_counts.get(pers, 0) + 1
        if pers == 'leader' and p.get('overall', 50) >= 80:
            star_leaders += 1
    
    leaders = personality_counts.get('leader', 0)
    cerebrals = personality_counts.get('cerebral', 0)
    grittys = personality_counts.get('gritty', 0)
    clutch_guys = personality_counts.get('clutch', 0)
    quiets = personality_counts.get('quiet', 0)
    flashys = personality_counts.get('flashy', 0)
    hotheads = personality_counts.get('hothead', 0)
    
    # Base chemistry score
    score = 0.0
    
    # Positive contributions
    score += min(leaders, 4) * 0.5     # Cap leader bonus at 4
    score += star_leaders * 0.3         # Extra for star leaders
    score += min(cerebrals, 3) * 0.3
    score += min(grittys, 4) * 0.2
    score += min(clutch_guys, 3) * 0.15
    score += min(quiets, 5) * 0.05
    
    # Negative contributions
    if flashys > 2:
        score -= (flashys - 2) * 0.1
    score -= hotheads * 0.4
    
    # Leaders mitigate hotheads
    hothead_mitigation = min(leaders // 2, hotheads)
    score += hothead_mitigation * 0.25  # Partially cancel hothead damage
    
    # No leaders at all = mild penalty
    if leaders == 0:
        score -= 0.3
    
    # Normalize to a per-player modifier
    # Typical roster is 25 players, so divide total by ~30 to get a reasonable modifier
    modifier = score / 30.0
    
    # Clamp to [-0.03, +0.04]
    return max(-0.03, min(0.04, modifier))


# =========================================================================
# LEAGUE STAT ENVIRONMENT — drift protection
# =========================================================================
# Targets: ~4.3 R/team/game, ~.250 BA, ~8.5 K/9, ~3.2% HR rate
# Each season, the sim auto-corrects if league stats drift from targets.
# This is a global modifier read from DB if available.

_league_env = {
    'hit_adj': 0.0,     # added to hit_rate
    'hr_adj': 0.0,      # added to hr_pct
    'walk_adj': 0.0,    # added to walk_rate
    'k_adj': 0.0,       # added to k_rate
}

def calibrate_league_environment(conn, season_id):
    """Read last season's stats and compute corrections for this season.
    Call this once at season start."""
    global _league_env
    _league_env = {'hit_adj': 0.0, 'hr_adj': 0.0, 'walk_adj': 0.0, 'k_adj': 0.0}
    
    try:
        # Find previous season
        prev = conn.execute('''
            SELECT id FROM seasons WHERE year = (SELECT year - 1 FROM seasons WHERE id = ?)
        ''', (season_id,)).fetchone()
        if not prev:
            return _league_env
        
        # League batting totals from last season
        totals = conn.execute('''
            SELECT SUM(at_bats) as ab, SUM(hits) as h, SUM(home_runs) as hr,
                   SUM(walks) as bb, SUM(strikeouts) as so, SUM(runs) as r,
                   SUM(games) as g
            FROM batting_stats WHERE season_id = ? AND games > 0
        ''', (prev['id'],)).fetchone()
        
        if not totals or not totals['ab'] or totals['ab'] < 10000:
            return _league_env
        
        ab = totals['ab']
        pa = ab + (totals['bb'] or 0)  # approximate
        league_avg = (totals['h'] or 0) / ab
        league_hr_rate = (totals['hr'] or 0) / pa
        league_bb_rate = (totals['bb'] or 0) / pa
        league_k_rate = (totals['so'] or 0) / pa
        
        # Number of team-games played
        games = conn.execute('''
            SELECT COUNT(*) as cnt FROM games WHERE season_id = ?
        ''', (prev['id'],)).fetchone()
        team_games = (games['cnt'] or 1) * 2  # each game = 2 team-games
        rpg = (totals['r'] or 0) / team_games  # runs per team per game
        
        # Target values
        target_avg = 0.250
        target_hr_rate = 0.032
        target_bb_rate = 0.082
        target_k_rate = 0.225
        target_rpg = 4.3
        
        # Compute gentle corrections (damped to avoid overcorrection)
        damping = 0.4  # only correct 40% of the gap
        
        avg_gap = target_avg - league_avg
        _league_env['hit_adj'] = avg_gap * damping
        
        hr_gap = target_hr_rate - league_hr_rate
        _league_env['hr_adj'] = hr_gap * damping
        
        bb_gap = target_bb_rate - league_bb_rate
        _league_env['walk_adj'] = bb_gap * damping
        
        k_gap = target_k_rate - league_k_rate
        _league_env['k_adj'] = k_gap * damping
        
        # If runs per game are way off, apply extra correction
        rpg_gap = target_rpg - rpg
        if abs(rpg_gap) > 0.5:
            extra = rpg_gap * 0.005 * damping
            _league_env['hit_adj'] += extra
        
        # Clamp to prevent wild swings
        for k in _league_env:
            _league_env[k] = max(-0.02, min(0.02, _league_env[k]))
        
        if any(v != 0 for v in _league_env.values()):
            print(f"  League environment correction: hit={_league_env['hit_adj']:+.4f}, "
                  f"hr={_league_env['hr_adj']:+.4f}, bb={_league_env['walk_adj']:+.4f}, "
                  f"k={_league_env['k_adj']:+.4f}")
    except Exception as e:
        print(f"  Warning: league calibration failed: {e}")
    
    return _league_env


# =========================================================================
# OUTCOME PROBABILITIES (tuned for realistic MLB-like results)
# =========================================================================

def batting_skill(player, chemistry_bonus=0.0):
    """Compute composite batting ability 0-1."""
    base = (player['contact'] * 0.35 + player['power'] * 0.25 + 
            player['eye'] * 0.25 + player['clutch'] * 0.15) / 100
    return max(0.05, min(0.95, base + chemistry_bonus))

def pitching_skill(player, chemistry_bonus=0.0):
    """Compute composite pitching ability 0-1."""
    base = (player['control'] * 0.30 + player['movement'] * 0.30 + 
            player['velocity'] * 0.25 + player['clutch'] * 0.15) / 100
    return max(0.05, min(0.95, base + chemistry_bonus))

def compute_matchup(batter, pitcher, bat_chem=0.0, pit_chem=0.0, pitcher_bonus=0.0):
    """Returns outcome probabilities for a plate appearance.
    
    pitcher_bonus: per-game "stuff" modifier (set once per game start).
        Applied directly to hit_rate and walk_rate to simulate day-to-day
        variance. Normal(0, 0.025). On elite days (+0.04), hit rate drops
        enough to make no-hitters realistic (~5-8/season).
    """
    bat = batting_skill(batter, bat_chem)
    pit = pitching_skill(pitcher, pit_chem)
    
    # Advantage swings outcome probabilities
    adv = bat - pit  # Range roughly -0.5 to +0.5
    
    # Base rates (MLB averages as baseline)
    walk_rate = 0.082 + adv * 0.05 + (batter['eye'] - 50) * 0.0008
    hbp_rate = 0.010
    k_rate = 0.225 - adv * 0.07 - (batter['contact'] - 50) * 0.0012
    
    # Hit rate per PA (MLB .245 BA ≈ .215 hit rate per PA after removing BB/HBP)
    hit_rate = 0.215 + adv * 0.06 + (batter['contact'] - 50) * 0.0008 + _league_env['hit_adj']
    
    # Apply game-day stuff modifier directly to hit rate
    # pitcher_bonus > 0 = great day → fewer hits; < 0 = off day → more hits
    hit_rate -= pitcher_bonus
    walk_rate -= pitcher_bonus * 0.2  # Great stuff mildly suppresses walks too
    
    # Extra-base hit rates (fraction of PA, resolved within hit block)
    power = batter['power'] / 100
    hr_pct = 0.012 + power * 0.030 + _league_env['hr_adj']
    triple_pct = 0.003 + (batter['speed'] / 100) * 0.004  # ~0.5% avg
    double_pct = 0.030 + power * 0.015     # ~3.8% avg
    
    # Clamp all rates to sane bounds
    walk_rate = max(0.02, min(0.16, walk_rate + _league_env['walk_adj']))
    k_rate = max(0.08, min(0.38, k_rate + _league_env['k_adj']))
    hit_rate = max(0.08, min(0.28, hit_rate))
    hr_pct = max(0.004, min(0.055, hr_pct))
    
    return {
        'walk': walk_rate,
        'hbp': hbp_rate,
        'strikeout': k_rate,
        'hit': hit_rate,
        'hr_pct': hr_pct,
        'triple_pct': triple_pct,
        'double_pct': double_pct,
        'speed': batter['speed'] / 100,
    }


# =========================================================================
# GAME STATE
# =========================================================================

class GameState:
    def __init__(self):
        self.inning = 1
        self.half = 'top'  # 'top' or 'bottom'
        self.outs = 0
        self.bases = [None, None, None]  # 1st, 2nd, 3rd - player objects
        self.home_score = 0
        self.away_score = 0
        self.home_hits = 0
        self.away_hits = 0
        self.home_errors = 0
        self.away_errors = 0
        self.inning_scores = {'home': [], 'away': []}
        self.current_inning_runs = 0
        # Accurate out tracking for IP calculation
        self.home_pitching_outs = 0  # Outs recorded by home pitchers (vs away batters)
        self.away_pitching_outs = 0  # Outs recorded by away pitchers (vs home batters)
        
    @property
    def runners_on(self):
        return sum(1 for b in self.bases if b is not None)
    
    def clear_bases(self):
        self.bases = [None, None, None]
    
    def is_game_over(self):
        """Check if game should end. Called at top of main loop after inning increment.
        
        Walk-offs and 'home leads after top of 9' are handled by explicit breaks
        in the game loop body. This method only handles the loop continuation check
        after a COMPLETE inning (both halves played, inning incremented).
        
        After completing inning 9 (state.inning becomes 10), if scores differ → game over.
        During innings 1-9 (inning <= 9), this always returns False.
        """
        if self.inning <= 9:
            return False
        # After completing 9+ full innings, game ends if scores differ
        return self.home_score != self.away_score


# =========================================================================
# SIMULATION
# =========================================================================

def build_lineup(roster, game_day=0, pitcher_usage=None):
    """Build a batting lineup from a roster with realistic pitcher rotation.
    
    Key MLB realism rules:
      - SPs ONLY pitch on days they start (never in bullpen relief)
      - 5-man rotation: each SP starts every 5th team-game
      - SP cap: ~34 starts/season (HARD ceiling: 36)
      - RPs cap: ~75 games/season, ~80 IP (HARD ceiling: 82 G)
      - CL cap: ~70 games/season (HARD ceiling: 75 G)
      - Bullpen = RPs + CL only (never SPs)
      - When all pitchers approach caps, use PROPORTIONAL SPREADING
        (pick the pitcher with most remaining capacity) rather than
        bypassing caps on one pitcher
    
    Args:
        roster: list of player dicts
        game_day: season day number (drives rotation slot)
        pitcher_usage: dict {player_id: {'games': N, 'games_started': N, 'ip_outs': N}}
                       from season stats — used to enforce realistic usage caps
    """
    if pitcher_usage is None:
        pitcher_usage = {}
    
    batters = [p for p in roster if p['position'] not in ('SP', 'RP', 'CL')]
    pitchers_sp = sorted([p for p in roster if p['position'] == 'SP'], key=lambda p: p['overall'], reverse=True)
    pitchers_rp = [p for p in roster if p['position'] == 'RP']
    pitchers_cl = [p for p in roster if p['position'] == 'CL']
    all_pitchers = pitchers_sp + pitchers_rp + pitchers_cl
    
    # --- USAGE CAPS (realistic MLB limits) ---
    # Soft caps: preferred limits used for normal selection
    # Hard caps: absolute maximum — NEVER exceeded
    SOFT_SP_STARTS = 34     # MLB starters: 30-34 starts/season
    HARD_SP_STARTS = 36     # Absolute max: 36 starts (tiny buffer)
    SOFT_RP_GAMES = 75      # MLB relievers: max ~75 games/season
    HARD_RP_GAMES = 82      # Absolute max: 82 games
    HARD_RP_IP_OUTS = 270   # ~90 IP max for a reliever (270 outs)
    SOFT_CL_GAMES = 70      # Closers: max ~70 games/season
    HARD_CL_GAMES = 75      # Absolute max: 75 games
    MAX_RP_STARTS = 12      # RP "opener" starts: max ~12/season (bullpen days)
    
    def _get_usage(pid):
        """Get pitcher's current usage stats."""
        return pitcher_usage.get(pid, {'games': 0, 'games_started': 0, 'ip_outs': 0})
    
    def _sp_remaining_starts(p):
        """How many starts an SP has left before HARD cap."""
        return max(0, HARD_SP_STARTS - _get_usage(p['id']).get('games_started', 0))
    
    def _rp_remaining_games(p):
        """How many games an RP/CL has left before HARD cap."""
        cap = HARD_CL_GAMES if p['position'] == 'CL' else HARD_RP_GAMES
        return max(0, cap - _get_usage(p['id']).get('games', 0))
    
    def _rp_remaining_ip(p):
        """How many IP outs an RP has left before HARD cap."""
        return max(0, HARD_RP_IP_OUTS - _get_usage(p['id']).get('ip_outs', 0))
    
    # Filter by SOFT caps (preferred pool)
    available_sp = [p for p in pitchers_sp if _get_usage(p['id']).get('games_started', 0) < SOFT_SP_STARTS]
    available_rp = [p for p in pitchers_rp
                    if _get_usage(p['id']).get('games', 0) < SOFT_RP_GAMES
                    and _get_usage(p['id']).get('ip_outs', 0) < HARD_RP_IP_OUTS]
    available_cl = [p for p in pitchers_cl
                    if _get_usage(p['id']).get('games', 0) < SOFT_CL_GAMES]
    
    # HARD cap pools (absolute ceiling — used only when soft pool is empty)
    hard_sp = [p for p in pitchers_sp if _sp_remaining_starts(p) > 0]
    hard_rp = [p for p in pitchers_rp if _rp_remaining_games(p) > 0 and _rp_remaining_ip(p) > 0]
    hard_cl = [p for p in pitchers_cl if _rp_remaining_games(p) > 0]
    
    # Sort batters by overall for lineup order optimization
    batters.sort(key=lambda p: p['overall'], reverse=True)
    
    # Build 9-man lineup
    lineup = []
    if len(batters) >= 9:
        lineup = batters[:9]
    else:
        lineup = batters[:]
        # Fill remaining with pitchers if needed
        for p in pitchers_sp + pitchers_rp:
            if len(lineup) >= 9:
                break
            lineup.append(p)
    
    # Arrange in baseball-style order
    if len(lineup) >= 9:
        by_contact = sorted(lineup, key=lambda p: p['contact'] + p['speed'], reverse=True)
        by_power = sorted(lineup, key=lambda p: p['power'] + p['contact'], reverse=True)
        
        ordered = [None] * 9
        used = set()
        
        # Leadoff: high contact + speed
        for p in by_contact:
            if p['id'] not in used:
                ordered[0] = p; used.add(p['id']); break
        # 2-hole: contact hitter
        for p in by_contact:
            if p['id'] not in used:
                ordered[1] = p; used.add(p['id']); break
        # 3-hole: best overall hitter
        for p in by_power:
            if p['id'] not in used:
                ordered[2] = p; used.add(p['id']); break
        # 4-hole: cleanup (power)
        power_sorted = sorted(lineup, key=lambda p: p['power'], reverse=True)
        for p in power_sorted:
            if p['id'] not in used:
                ordered[3] = p; used.add(p['id']); break
        # Fill rest
        remaining = [p for p in lineup if p['id'] not in used]
        remaining.sort(key=lambda p: p['overall'], reverse=True)
        for i in range(4, 9):
            if remaining:
                ordered[i] = remaining.pop(0)
                used.add(ordered[i]['id'])
        
        lineup = [p for p in ordered if p is not None]
    
    # === SELECT STARTING PITCHER ===
    # Priority order:
    #   1. SP under soft cap (normal 5-man rotation)
    #   2. SP under hard cap (proportional spreading: pick SP with most remaining starts)
    #   3. RP as opener under RP-start cap (bullpen day)
    #   4. ANY pitcher with most remaining capacity (absolute emergency, still capped)
    
    starter = None
    
    if available_sp:
        # Normal 5-man rotation: use team's total GS count to cycle through available SPs
        team_total_gs = sum(_get_usage(p['id']).get('games_started', 0) for p in pitchers_sp)
        rotation_size = min(len(available_sp), 5)
        rotation = available_sp[:rotation_size]
        starter = rotation[team_total_gs % rotation_size]
    elif hard_sp:
        # SPs past soft cap but still under hard cap — use the one with most remaining starts
        starter = max(hard_sp, key=lambda p: (_sp_remaining_starts(p), p['overall']))
    else:
        # All SPs at HARD cap → bullpen day
        # Pick RP with fewest starts (most remaining start capacity)
        rp_can_start = [p for p in (available_rp + hard_rp)
                        if _get_usage(p['id']).get('games_started', 0) < MAX_RP_STARTS
                        and p not in (available_rp if p in hard_rp else [])]  # deduplicate
        # Deduplicate properly
        seen_ids = set()
        rp_can_start_dedup = []
        for p in available_rp + hard_rp:
            if p['id'] not in seen_ids and _get_usage(p['id']).get('games_started', 0) < MAX_RP_STARTS:
                rp_can_start_dedup.append(p)
                seen_ids.add(p['id'])
        rp_can_start = rp_can_start_dedup
        
        cl_can_start = [p for p in (available_cl + hard_cl)
                        if _get_usage(p['id']).get('games_started', 0) < MAX_RP_STARTS]
        # Deduplicate CL
        seen_ids2 = set()
        cl_dedup = []
        for p in cl_can_start:
            if p['id'] not in seen_ids2:
                cl_dedup.append(p)
                seen_ids2.add(p['id'])
        cl_can_start = cl_dedup
        
        if rp_can_start:
            starter = min(rp_can_start, 
                          key=lambda p: (_get_usage(p['id']).get('games_started', 0),
                                        _get_usage(p['id']).get('games', 0),
                                        -(p.get('stamina', 50) + p['overall'])))
        elif cl_can_start:
            starter = min(cl_can_start, key=lambda p: _get_usage(p['id']).get('games_started', 0))
        else:
            # ALL pitchers at all caps — proportional spreading among ALL pitchers
            # Pick whoever has the most remaining game capacity (never None)
            all_with_capacity = [(p, _rp_remaining_games(p) if p['position'] in ('RP', 'CL') 
                                  else _sp_remaining_starts(p)) for p in all_pitchers]
            all_with_capacity.sort(key=lambda x: (-x[1], -x[0]['overall']))
            if all_with_capacity:
                starter = all_with_capacity[0][0]
            elif roster:
                starter = roster[0]  # True emergency: position player pitching
    
    # === BUILD BULLPEN ===
    # CRITICAL: Only RPs and CLs go in the bullpen. SPs NEVER pitch in relief.
    # Use proportional spreading: prioritize pitchers with most remaining capacity.
    bullpen_candidates = []
    
    # First: RPs/CLs under soft caps
    for p in available_rp:
        if p != starter:
            bullpen_candidates.append(p)
    for p in available_cl:
        if p != starter:
            bullpen_candidates.append(p)
    
    # If bullpen is too thin, add RPs/CLs under HARD cap (not at absolute ceiling)
    if len(bullpen_candidates) < 4:
        overflow_pool = hard_rp + hard_cl
        # Deduplicate and exclude starter and existing candidates
        existing_ids = {p['id'] for p in bullpen_candidates} | ({starter['id']} if starter else set())
        for p in overflow_pool:
            if p['id'] not in existing_ids and _rp_remaining_games(p) > 0:
                bullpen_candidates.append(p)
                existing_ids.add(p['id'])
                if len(bullpen_candidates) >= 5:
                    break
    
    # Separate CL from other relievers
    bullpen_rp = [p for p in bullpen_candidates if p['position'] != 'CL']
    bullpen_cl = [p for p in bullpen_candidates if p['position'] == 'CL']
    
    # Sort RPs by remaining capacity (most capacity first) with jitter for variety
    bullpen_rp.sort(key=lambda p: (-_rp_remaining_games(p) + random.random() * 10, -p['overall']))
    bullpen = bullpen_rp + bullpen_cl  # CL always last (reserved for save situations)
    
    closer = available_cl[0] if available_cl else (pitchers_cl[0] if pitchers_cl else (bullpen[-1] if bullpen else starter))
    
    return {
        'lineup': lineup,
        'starter': starter,
        'bullpen': bullpen,
        'closer': closer,
        'current_pitcher': starter,
        'pitcher_pitch_count': 0,
        'batting_index': 0,
        'all_batters': batters,
    }


def _base_state(state):
    """Return runner last names on bases for UI display."""
    def _name(p):
        if p is None:
            return None
        if isinstance(p, dict):
            return p.get('last_name', '?')
        return '?'
    return _name(state.bases[0]), _name(state.bases[1]), _name(state.bases[2])


def simulate_plate_appearance(batter, pitcher, state, play_log, quick=False, bat_chem=0.0, pit_chem=0.0, pitcher_bonus=0.0):
    """Simulate one plate appearance with optional dramatic narration."""
    probs = compute_matchup(batter, pitcher, bat_chem, pit_chem, pitcher_bonus)
    roll = random.random()
    
    batter_name = f"{batter['first_name']} {batter['last_name']}"
    pitcher_name = f"{pitcher['first_name']} {pitcher['last_name']}"
    
    is_away = state.half == 'top'
    
    # Determine outcome first (logic unchanged)
    if roll < probs['walk']:
        outcome = 'walk'
    elif roll < probs['walk'] + probs['hbp']:
        outcome = 'hbp'
    elif roll < probs['walk'] + probs['hbp'] + probs['strikeout']:
        outcome = 'strikeout'
    elif roll < probs['walk'] + probs['hbp'] + probs['strikeout'] + probs['hit']:
        hit_roll = random.random()
        if hit_roll < probs['hr_pct'] / probs['hit']:
            outcome = 'home_run'
        elif hit_roll < (probs['hr_pct'] + probs['triple_pct']) / probs['hit']:
            outcome = 'triple'
        elif hit_roll < (probs['hr_pct'] + probs['triple_pct'] + probs['double_pct']) / probs['hit']:
            outcome = 'double'
        else:
            outcome = 'single'
    else:
        # Out — but check double play and sac fly
        if state.runners_on > 0 and state.outs < 2 and random.random() < 0.12:
            outcome = 'double_play'
        elif state.bases[2] and state.outs < 2 and random.random() < 0.30:
            outcome = 'sac_fly'
        else:
            outcome = 'out'
    
    # === NARRATION (only for full PBP games) ===
    if not quick:
        from narration import (generate_pitch_sequence, batter_stepin,
            describe_situation, describe_strikeout, describe_walk, describe_hbp,
            describe_home_run, describe_triple, describe_double, describe_single,
            describe_out, describe_double_play, describe_sac_fly,
            generate_outcome_pitch)
        
        # Generate the final pitch description for the outcome
        outcome_pitch = generate_outcome_pitch(outcome)
        
        # Batter step-in
        is_leadoff = state.outs == 0 and state.runners_on == 0
        stepin = batter_stepin(batter_name, state, state.inning, state.outs, is_leadoff)
        situation = describe_situation(state, state.inning, state.half, state.outs)
        play_log.append({
            'event': 'at_bat_start', 'inning': state.inning, 'half': state.half,
            'text': f"{stepin} {situation}", 'runs': 0,
            'bn': batter_name, 'pn': pitcher_name,
            'b1': _base_state(state)[0], 'b2': _base_state(state)[1], 'b3': _base_state(state)[2],
        })
        
        # Pitch sequence
        pitches = generate_pitch_sequence(batter, pitcher, outcome, probs)
        for pitch_text in pitches:
            play_log.append({
                'event': 'pitch', 'inning': state.inning, 'half': state.half,
                'text': pitch_text, 'runs': 0,
                'bn': batter_name, 'pn': pitcher_name,
                'b1': _base_state(state)[0], 'b2': _base_state(state)[1], 'b3': _base_state(state)[2],
            })
    
    # === APPLY OUTCOME (logic unchanged) ===
    score_text = ""
    runs_scored = 0
    
    if outcome == 'walk':
        runs_before = state.away_score + state.home_score
        advance_runners_walk(state, batter)
        runs_scored = (state.away_score + state.home_score) - runs_before
        score_text = f"({state.away_score}-{state.home_score})"
        if quick:
            text = f"{batter_name} walks." + (f" Run scores! {score_text}" if runs_scored else "")
        else:
            text = outcome_pitch + " " + describe_walk(batter_name, pitcher_name, runs_scored, score_text, state, state.inning)
        b1, b2, b3 = _base_state(state)
        play_log.append({
            'event': 'walk', 'inning': state.inning, 'half': state.half,
            'text': text, 'runs': runs_scored,
            'batter_id': batter['id'], 'pitcher_id': pitcher['id'],
            'bn': batter_name, 'pn': pitcher_name, 'b1': b1, 'b2': b2, 'b3': b3,
        })
        return 'walk'
    
    elif outcome == 'hbp':
        runs_before = state.away_score + state.home_score
        advance_runners_walk(state, batter)
        runs_scored = (state.away_score + state.home_score) - runs_before
        score_text = f"({state.away_score}-{state.home_score})"
        if quick:
            text = f"{batter_name} hit by pitch." + (f" Run scores! {score_text}" if runs_scored else "")
        else:
            text = outcome_pitch + " " + describe_hbp(batter_name, pitcher_name, runs_scored, score_text)
        b1, b2, b3 = _base_state(state)
        play_log.append({
            'event': 'hbp', 'inning': state.inning, 'half': state.half,
            'text': text, 'runs': runs_scored,
            'batter_id': batter['id'], 'pitcher_id': pitcher['id'],
            'bn': batter_name, 'pn': pitcher_name, 'b1': b1, 'b2': b2, 'b3': b3,
        })
        return 'hbp'
    
    elif outcome == 'strikeout':
        state.outs += 1
        if quick:
            text = f"{batter_name} strikes out."
        else:
            text = outcome_pitch + " " + describe_strikeout(batter_name, pitcher_name, 0, 2, state, state.inning)
        b1, b2, b3 = _base_state(state)
        play_log.append({
            'event': 'strikeout', 'inning': state.inning, 'half': state.half,
            'text': text, 'runs': 0,
            'batter_id': batter['id'], 'pitcher_id': pitcher['id'],
            'bn': batter_name, 'pn': pitcher_name, 'b1': b1, 'b2': b2, 'b3': b3,
        })
        return 'strikeout'
    
    elif outcome == 'home_run':
        runs = 1 + sum(1 for b in state.bases if b is not None)
        if is_away:
            state.away_score += runs; state.away_hits += 1
        else:
            state.home_score += runs; state.home_hits += 1
        state.current_inning_runs += runs
        state.clear_bases()
        score_text = f"({state.away_score}-{state.home_score})"
        if quick:
            runners_text = f" {'Grand slam!' if runs == 4 else str(runs) + '-run homer!' if runs > 1 else 'Solo shot!'}"
            text = f"{batter_name} homers!{runners_text} {score_text}"
        else:
            text = outcome_pitch + " " + describe_home_run(batter_name, runs, score_text, state, state.inning)
        b1, b2, b3 = _base_state(state)
        play_log.append({
            'event': 'home_run', 'inning': state.inning, 'half': state.half,
            'text': text, 'runs': runs, 'rbi': runs,
            'batter_id': batter['id'], 'pitcher_id': pitcher['id'],
            'bn': batter_name, 'pn': pitcher_name, 'b1': b1, 'b2': b2, 'b3': b3,
        })
        return 'home_run'
    
    elif outcome == 'triple':
        runs = sum(1 for b in state.bases if b is not None)
        if is_away:
            state.away_score += runs; state.away_hits += 1
        else:
            state.home_score += runs; state.home_hits += 1
        state.current_inning_runs += runs
        state.clear_bases()
        state.bases[2] = batter
        score_text = f"({state.away_score}-{state.home_score})" if runs else ""
        if quick:
            text = f"{batter_name} triples!" + (f" {runs} run(s) score! {score_text}" if runs else "")
        else:
            text = outcome_pitch + " " + describe_triple(batter_name, runs, score_text, state, state.inning)
        b1, b2, b3 = _base_state(state)
        play_log.append({
            'event': 'triple', 'inning': state.inning, 'half': state.half,
            'text': text, 'runs': runs, 'rbi': runs,
            'batter_id': batter['id'], 'pitcher_id': pitcher['id'],
            'bn': batter_name, 'pn': pitcher_name, 'b1': b1, 'b2': b2, 'b3': b3,
        })
        return 'triple'
    
    elif outcome == 'double':
        runs = advance_runners_hit(state, batter, bases_to_advance=2)
        if is_away:
            state.away_score += runs; state.away_hits += 1
        else:
            state.home_score += runs; state.home_hits += 1
        state.current_inning_runs += runs
        score_text = f"({state.away_score}-{state.home_score})" if runs else ""
        if quick:
            text = f"{batter_name} doubles!" + (f" {runs} run(s) score! {score_text}" if runs else "")
        else:
            text = outcome_pitch + " " + describe_double(batter_name, runs, score_text, state, state.inning)
        b1, b2, b3 = _base_state(state)
        play_log.append({
            'event': 'double', 'inning': state.inning, 'half': state.half,
            'text': text, 'runs': runs, 'rbi': runs,
            'batter_id': batter['id'], 'pitcher_id': pitcher['id'],
            'bn': batter_name, 'pn': pitcher_name, 'b1': b1, 'b2': b2, 'b3': b3,
        })
        return 'double'
    
    elif outcome == 'single':
        runs = advance_runners_hit(state, batter, bases_to_advance=1)
        if is_away:
            state.away_score += runs; state.away_hits += 1
        else:
            state.home_score += runs; state.home_hits += 1
        state.current_inning_runs += runs
        score_text = f"({state.away_score}-{state.home_score})" if runs else ""
        if quick:
            text = f"{batter_name} singles." + (f" {runs} run(s) score! {score_text}" if runs else "")
        else:
            text = outcome_pitch + " " + describe_single(batter_name, runs, score_text, state, state.inning)
        b1, b2, b3 = _base_state(state)
        play_log.append({
            'event': 'single', 'inning': state.inning, 'half': state.half,
            'text': text, 'runs': runs, 'rbi': runs,
            'batter_id': batter['id'], 'pitcher_id': pitcher['id'],
            'bn': batter_name, 'pn': pitcher_name, 'b1': b1, 'b2': b2, 'b3': b3,
        })
        return 'single'
    
    elif outcome == 'double_play':
        state.outs += 2
        if state.bases[0]:
            state.bases[0] = None
        if quick:
            text = f"{batter_name} grounds into a double play."
        else:
            text = outcome_pitch + " " + describe_double_play(batter_name, state, state.inning)
        b1, b2, b3 = _base_state(state)
        play_log.append({
            'event': 'double_play', 'inning': state.inning, 'half': state.half,
            'text': text, 'runs': 0,
            'batter_id': batter['id'], 'pitcher_id': pitcher['id'],
            'bn': batter_name, 'pn': pitcher_name, 'b1': b1, 'b2': b2, 'b3': b3,
        })
        return 'double_play'
    
    elif outcome == 'sac_fly':
        state.outs += 1
        if is_away:
            state.away_score += 1
        else:
            state.home_score += 1
        state.current_inning_runs += 1
        state.bases[2] = None
        score_text = f"({state.away_score}-{state.home_score})"
        if quick:
            text = f"{batter_name} hits a sacrifice fly. Run scores! {score_text}"
        else:
            text = outcome_pitch + " " + describe_sac_fly(batter_name, score_text, state, state.inning)
        b1, b2, b3 = _base_state(state)
        play_log.append({
            'event': 'sac_fly', 'inning': state.inning, 'half': state.half,
            'text': text, 'runs': 1, 'rbi': 1,
            'batter_id': batter['id'], 'pitcher_id': pitcher['id'],
            'bn': batter_name, 'pn': pitcher_name, 'b1': b1, 'b2': b2, 'b3': b3,
        })
        return 'sac_fly'
    
    else:  # Regular out
        state.outs += 1
        if quick:
            out_types = ['grounds out', 'flies out', 'lines out', 'pops out']
            text = f"{batter_name} {random.choice(out_types)}."
        else:
            text = outcome_pitch + " " + describe_out(batter_name, state, state.inning)
        b1, b2, b3 = _base_state(state)
        play_log.append({
            'event': 'out', 'inning': state.inning, 'half': state.half,
            'text': text, 'runs': 0,
            'batter_id': batter['id'], 'pitcher_id': pitcher['id'],
            'bn': batter_name, 'pn': pitcher_name, 'b1': b1, 'b2': b2, 'b3': b3,
        })
        return 'out'


def advance_runners_walk(state, batter):
    """Advance runners on a walk/HBP (forced advancement only)."""
    if state.bases[0] and state.bases[1] and state.bases[2]:
        # Bases loaded - run scores
        is_away = state.half == 'top'
        if is_away:
            state.away_score += 1
        else:
            state.home_score += 1
        state.current_inning_runs += 1
        state.bases[2] = state.bases[1]
        state.bases[1] = state.bases[0]
        state.bases[0] = batter
    elif state.bases[0] and state.bases[1]:
        state.bases[2] = state.bases[1]
        state.bases[1] = state.bases[0]
        state.bases[0] = batter
    elif state.bases[0]:
        state.bases[1] = state.bases[0]
        state.bases[0] = batter
    else:
        state.bases[0] = batter


def advance_runners_hit(state, batter, bases_to_advance):
    """Advance runners on a hit. Returns runs scored."""
    runs = 0
    
    if bases_to_advance >= 2:
        # Double: runners on 2nd and 3rd score, runner on 1st goes to 3rd usually
        if state.bases[2]:
            runs += 1
            state.bases[2] = None
        if state.bases[1]:
            runs += 1
            state.bases[1] = None
        if state.bases[0]:
            # Runner on 1st: goes to 3rd on a double (sometimes scores)
            if random.random() < 0.4:
                runs += 1
                state.bases[0] = None
            else:
                state.bases[2] = state.bases[0]
                state.bases[0] = None
        state.bases[1] = batter  # Batter on 2nd
    else:
        # Single: runner on 3rd scores, 2nd goes to 3rd or scores, 1st goes to 2nd
        if state.bases[2]:
            runs += 1
            state.bases[2] = None
        if state.bases[1]:
            if random.random() < 0.55:
                runs += 1
                state.bases[1] = None
            else:
                state.bases[2] = state.bases[1]
                state.bases[1] = None
        if state.bases[0]:
            state.bases[1] = state.bases[0]
            state.bases[0] = None
        state.bases[0] = batter
    
    return runs


def should_pull_pitcher(team_data, state, pitcher, pitcher_game_stats=None):
    """Decide if the current pitcher should be replaced.
    
    MLB realism targets per season (2430 games, ~4860 starts):
      - Starters avg ~5.2 IP, normally pulled around 95-115 pitches
      - CGs: ~40-60/season (~1% of starts)
      - CGSO: ~25-30/season
      - No-Hitters: ~5-8/season, Perfect Games: 0-1/season
      - Relievers: avg ~1.5 IP, pulled around 25-42 pitches
    
    CG design: at start of each inning (6+), make ONE decision whether to 
    send the pitcher back out. Track via team_data['_cg_decided_inning'].
    Mid-inning, pitcher is protected unless situation deteriorates.
    """
    pitch_count = team_data['pitcher_pitch_count']
    is_starter = pitcher == team_data['starter']
    
    if is_starter:
        stamina = pitcher.get('stamina', 50) if isinstance(pitcher, dict) else 50
        stamina_bonus = max(0, (stamina - 50)) * 0.15
        
        # === BAD INNING: QUICK HOOK (always applies) ===
        if state.current_inning_runs >= 4 and pitch_count > 60:
            return True
        if state.current_inning_runs >= 6 and pitch_count > 40:
            return True
        
        # === CG CANDIDATE LOGIC (inning 5+, ra <= 3) ===
        # In real MLB, a starter dominating through 4 innings always goes back
        # for the 5th. CG protection starts here to prevent normal pitch count
        # check from pulling dominant starters prematurely.
        if pitcher_game_stats and state.inning >= 5:
            ra = pitcher_game_stats.get('ra', 99)
            ha = pitcher_game_stats.get('ha', 99)
            bba = pitcher_game_stats.get('bba', 99)
            hbp = pitcher_game_stats.get('hbp_p', 0)
            
            is_perfect = (ha == 0 and bba == 0 and hbp == 0)
            is_no_hitter = (ha == 0)
            is_shutout = (ra == 0)
            is_gem = (ra <= 1 and ha <= 5)
            is_solid = (ra <= 2)
            is_decent = (ra <= 3)
            
            if is_decent:  # CG-eligible: ra <= 3
                decided_key = team_data.get('_cg_decided_key', None)
                current_key = (state.inning, state.half)
                
                if decided_key != current_key:
                    # === FIRST CHECK THIS HALF-INNING: make the pull decision ===
                    team_data['_cg_decided_key'] = current_key
                    
                    # Pull probabilities calibrated via survival math:
                    # Shutout CG (survive 6→9) ≈ 5% → ~25 CGSO/season
                    # NH CG ≈ 19% → ~7 NH/season (from ~40 bids)
                    # PG CG ≈ 50% → ~1 PG/season (from ~2 bids)
                    pull_pct = 1.0
                    
                    if is_perfect:
                        # PG: near-automatic — managers never pull these
                        if state.inning >= 9: pull_pct = 0.05
                        elif state.inning == 8: pull_pct = 0.10
                        elif state.inning == 7: pull_pct = 0.08
                        elif state.inning == 6: pull_pct = 0.04
                        else: pull_pct = 0.02  # 5th: always go back
                        
                    elif is_no_hitter:
                        # NH: strong push — target ~6-8/season
                        if state.inning >= 9: pull_pct = 0.08
                        elif state.inning == 8: pull_pct = 0.18
                        elif state.inning == 7: pull_pct = 0.12
                        elif state.inning == 6: pull_pct = 0.05
                        else: pull_pct = 0.02  # 5th
                        if bba >= 6: pull_pct += 0.20
                        elif bba >= 4: pull_pct += 0.10
                        
                    elif is_shutout:
                        # SHO: target ~25-35 CGSO/season
                        if state.inning >= 9: pull_pct = 0.35
                        elif state.inning == 8: pull_pct = 0.44
                        elif state.inning == 7: pull_pct = 0.30
                        elif state.inning == 6: pull_pct = 0.10
                        else: pull_pct = 0.04  # 5th
                        
                    elif is_gem:
                        # GEM: target ~10-15 CG/season from gems
                        if state.inning >= 9: pull_pct = 0.48
                        elif state.inning == 8: pull_pct = 0.55
                        elif state.inning == 7: pull_pct = 0.45
                        elif state.inning == 6: pull_pct = 0.22
                        else: pull_pct = 0.08  # 5th
                        
                    elif is_solid:
                        # SOLID: target ~3-5 CG/season
                        if state.inning >= 9: pull_pct = 0.68
                        elif state.inning == 8: pull_pct = 0.76
                        elif state.inning == 7: pull_pct = 0.65
                        elif state.inning == 6: pull_pct = 0.40
                        else: pull_pct = 0.15  # 5th
                        
                    elif is_decent:
                        # DECENT: target ~0-2 CG/season
                        if state.inning >= 9: pull_pct = 0.88
                        elif state.inning == 8: pull_pct = 0.92
                        elif state.inning >= 6: pull_pct = 0.70
                        else: pull_pct = 0.25  # 5th
                    
                    # Stamina bonus (high stamina = ace caliber, gets longer leash)
                    pull_pct -= (stamina - 50) * 0.002  # Max ~7% reduction
                    pull_pct = max(0.02, min(0.99, pull_pct))
                    
                    if random.random() < pull_pct:
                        return True
                    else:
                        team_data['_cg_stay'] = True
                        return False
                
                # === MID-INNING: pitcher was cleared for this inning ===
                if team_data.get('_cg_stay'):
                    # Pitch count ceiling for CG bids
                    # Real MLB CGs average ~110-125 pitches; max ~140
                    if pitch_count > 150:
                        return True
                    if pitch_count > 140 and random.random() < 0.20:
                        return True
                    # If big inning pushes runs too high
                    if state.current_inning_runs >= 3:
                        return True
                    return False
        
        # === NORMAL PULL CHECK (not CG-eligible, or innings 1-5) ===
        base_min = 95 + int(stamina_bonus * 0.5)
        base_max = 115 + int(stamina_bonus)
        
        if pitch_count > random.randint(base_min, base_max):
            return True
        
    else:
        # === RELIEVER ===
        if pitch_count > random.randint(25, 42):
            return True
        if pitch_count > 15 and state.current_inning_runs >= 4:
            return True
    
    return False


def bring_in_reliever(team_data, state, is_leading=False, lead_size=0):
    """Switch to next available reliever. Uses closer in save situations."""
    if team_data['bullpen']:
        closer = team_data.get('closer')
        # Use closer in 8th+ inning with a lead of 1-3 runs (save situation)
        if is_leading and state.inning >= 8 and 1 <= lead_size <= 3 and closer and closer in team_data['bullpen']:
            team_data['bullpen'].remove(closer)
            team_data['current_pitcher'] = closer
            team_data['pitcher_pitch_count'] = 0
            return closer
        
        new_pitcher = team_data['bullpen'].pop(0)
        team_data['current_pitcher'] = new_pitcher
        team_data['pitcher_pitch_count'] = 0
        return new_pitcher
    return team_data['current_pitcher']


# =========================================================================
# MAIN SIMULATION
# =========================================================================

def simulate_game(home_roster, away_roster, quick=False, game_day=0, pitcher_usage=None):
    """
    Simulate a complete baseball game.
    
    Args:
        home_roster: list of player dicts for home team
        away_roster: list of player dicts for away team
        quick: if True, minimal play-by-play
        game_day: used for pitcher rotation
        pitcher_usage: dict {player_id: {games, games_started, ip_outs}} for usage caps
    
    Returns: dict with full game results
    """
    if pitcher_usage is None:
        pitcher_usage = {}
    
    state = GameState()
    play_log = []
    
    # Build lineups (game_day drives pitcher rotation, pitcher_usage enforces caps)
    home = build_lineup(home_roster, game_day=game_day, pitcher_usage=pitcher_usage)
    away = build_lineup(away_roster, game_day=game_day, pitcher_usage=pitcher_usage)
    
    # Compute clubhouse chemistry for each team
    home_chemistry = compute_team_chemistry(home_roster)
    away_chemistry = compute_team_chemistry(away_roster)
    
    # Track individual game stats
    player_stats = {}  # player_id -> stats dict
    
    def init_player_stats(player):
        if player['id'] not in player_stats:
            player_stats[player['id']] = {
                'player': player,
                'ab': 0, 'r': 0, 'h': 0, '2b': 0, '3b': 0, 'hr': 0,
                'rbi': 0, 'bb': 0, 'so': 0, 'sb': 0, 'cs': 0,
                'hbp': 0, 'sf': 0, 'gidp': 0, 'e': 0,
                # Pitching
                'ip_outs': 0, 'ha': 0, 'ra': 0, 'er': 0, 'bba': 0,
                'soa': 0, 'hra': 0, 'pitches': 0, 'is_starter': False,
                'decision': None, 'hbp_p': 0,
            }
    
    # Init all lineup players
    for p in home['lineup']:
        init_player_stats(p)
    for p in away['lineup']:
        init_player_stats(p)
    init_player_stats(home['starter'])
    init_player_stats(away['starter'])
    player_stats[home['starter']['id']]['is_starter'] = True
    player_stats[away['starter']['id']]['is_starter'] = True
    
    # Track pitchers for W/L/S decisions
    home_pitchers = [home['starter']['id']]
    away_pitchers = [away['starter']['id']]
    
    # Pitcher of record tracking
    away_por = away['starter']['id']  # Pitcher of record for away team
    home_por = home['starter']['id']
    
    # Per-game "stuff" modifier for starters (simulates day-to-day variance)
    # Right-skewed: small symmetric base variance + occasional elite days.
    # Math: at hit_rate=0.15, P(NH over 35 batters) ≈ 0.3%
    # Need ~15% of starts to have hit_rate ~0.14-0.16 for ~5-8 NH/season.
    def _game_day_stuff():
        base = random.gauss(0, 0.010)  # Small day-to-day variance
        if random.random() < 0.15:     # ~15% of starts: pitcher has elite stuff
            base += random.uniform(0.04, 0.10)  # Major hit suppression
        return base
    home_starter_stuff = _game_day_stuff()
    away_starter_stuff = _game_day_stuff()
    
    max_innings = 18  # Safety cap for extra innings
    
    while not state.is_game_over() and state.inning <= max_innings:
        # === TOP OF INNING (Away bats) ===
        state.half = 'top'
        state.outs = 0
        state.clear_bases()
        state.current_inning_runs = 0
        home['_cg_stay'] = False  # Reset CG mid-inning protection
        
        if not quick:
            from narration import describe_inning_start, maybe_stolen_base, maybe_color_commentary, describe_pitching_change, describe_walkoff
            pitcher_name = f"{home['current_pitcher']['first_name']} {home['current_pitcher']['last_name']}"
            play_log.append({
                'event': 'inning_start', 'inning': state.inning, 'half': 'top',
                'text': describe_inning_start(state.inning, 'top', state, pitcher_name),
                'runs': 0,
                'pn': pitcher_name, 'bn': None, 'b1': None, 'b2': None, 'b3': None,
            })
        
        batting_team = away
        pitching_team = home
        
        while state.outs < 3:
            batter = batting_team['lineup'][batting_team['batting_index'] % len(batting_team['lineup'])]
            pitcher = pitching_team['current_pitcher']
            init_player_stats(batter)
            init_player_stats(pitcher)
            
            # Stolen base attempt (runs for ALL games, not just non-quick)
            if state.outs < 3:
                for base_idx in [0, 1]:
                    runner = state.bases[base_idx]
                    if runner is None:
                        continue
                    next_base = base_idx + 1
                    if next_base <= 2 and state.bases[next_base] is not None:
                        continue
                    speed = runner.get('speed', 50)
                    steal_chance = (speed - 40) * 0.003
                    if steal_chance > 0 and random.random() < steal_chance:
                        init_player_stats(runner)
                        base_names = ['first', 'second', 'third']
                        runner_name = f"{runner['first_name']} {runner['last_name']}"
                        if random.random() < (0.55 + speed * 0.003):
                            state.bases[next_base] = runner
                            state.bases[base_idx] = None
                            player_stats[runner['id']]['sb'] += 1
                            if not quick:
                                play_log.append({
                                    'event': 'stolen_base', 'inning': state.inning, 'half': state.half,
                                    'text': f"{runner_name} steals {base_names[next_base]}!", 'runs': 0,
                                })
                        else:
                            state.bases[base_idx] = None
                            state.outs += 1
                            player_stats[runner['id']]['cs'] += 1
                            if not quick:
                                play_log.append({
                                    'event': 'caught_stealing', 'inning': state.inning, 'half': state.half,
                                    'text': f"{runner_name} caught stealing {base_names[next_base]}!", 'runs': 0,
                                })
                        break  # One SB attempt per PA gap
                if state.outs >= 3:
                    break
            
            if not quick:
                maybe_color_commentary(state, state.inning, 0, play_log, quick)
            
            _top_score_before = state.away_score  # Capture before PA for run attribution
            _stuff = home_starter_stuff if pitcher == home['starter'] else 0.0
            event = simulate_plate_appearance(batter, pitcher, state, play_log, quick,
                                                bat_chem=away_chemistry, pit_chem=home_chemistry,
                                                pitcher_bonus=_stuff)
            pa_pitches = random.randint(3, 7)
            pitching_team['pitcher_pitch_count'] += pa_pitches
            player_stats[pitcher['id']]['pitches'] += pa_pitches
            
            # Update batter stats
            bs = player_stats[batter['id']]
            ps = player_stats[pitcher['id']]
            
            # Attribute runs scored this PA to the pitcher (for in-game CG/pull decisions)
            score_after_top = state.away_score
            ps['ra'] = ps.get('ra', 0) + (score_after_top - _top_score_before)
            ps['er'] = ps['ra']
            
            if event in ('single', 'double', 'triple', 'home_run'):
                bs['ab'] += 1
                bs['h'] += 1
                ps['ha'] += 1
                if event == 'double': bs['2b'] += 1
                elif event == 'triple': bs['3b'] += 1
                elif event == 'home_run': 
                    bs['hr'] += 1
                    ps['hra'] += 1
                rbi = play_log[-1].get('rbi', 0)
                bs['rbi'] += rbi
            elif event == 'walk':
                bs['bb'] += 1
                ps['bba'] += 1
            elif event == 'hbp':
                bs['hbp'] += 1
                ps['hbp_p'] += 1
            elif event == 'strikeout':
                bs['ab'] += 1
                bs['so'] += 1
                ps['soa'] += 1
            elif event in ('out', 'sac_fly'):
                if event == 'sac_fly':
                    bs['sf'] += 1
                    bs['rbi'] += 1
                else:
                    bs['ab'] += 1
            elif event == 'double_play':
                bs['ab'] += 1
                bs['gidp'] += 1
            
            batting_team['batting_index'] += 1
            
            # Check if should pull pitcher
            if state.outs < 3 and should_pull_pitcher(pitching_team, state, pitcher,
                                                       pitcher_game_stats=player_stats.get(pitcher['id'])):
                old_pitcher = pitcher
                home_lead = state.home_score - state.away_score
                new_pitcher = bring_in_reliever(pitching_team, state, is_leading=(home_lead > 0), lead_size=home_lead)
                if new_pitcher != old_pitcher:
                    init_player_stats(new_pitcher)
                    home_pitchers.append(new_pitcher['id'])
                    if not quick:
                        old_name = f"{old_pitcher['first_name']} {old_pitcher['last_name']}"
                        new_name = f"{new_pitcher['first_name']} {new_pitcher['last_name']}"
                        b1, b2, b3 = _base_state(state)
                        play_log.append({
                            'event': 'pitching_change', 'inning': state.inning, 'half': state.half,
                            'text': describe_pitching_change(old_name, new_name, state, state.inning),
                            'runs': 0,
                            'pn': new_name, 'bn': None, 'b1': b1, 'b2': b2, 'b3': b3,
                        })
            
            # Walk-off check (bottom of 9+)
            if state.half == 'bottom' and state.inning >= 9 and state.home_score > state.away_score:
                break
        
        # Record inning pitching outs for pitcher
        away_inning_runs = state.current_inning_runs
        
        # Track actual outs recorded by home pitchers this half
        state.home_pitching_outs += min(state.outs, 3)
        
        # End of top: record runs
        state.inning_scores['away'].append(state.current_inning_runs)
        
        # Check if game over after top (home already leads in 9th+)
        if state.inning >= 9 and state.home_score > state.away_score:
            # Bottom not played — leave home array shorter for "X" display
            break
        
        # === BOTTOM OF INNING (Home bats) ===
        state.half = 'bottom'
        state.outs = 0
        state.clear_bases()
        state.current_inning_runs = 0
        away['_cg_stay'] = False  # Reset CG mid-inning protection
        
        if not quick:
            pitcher_name = f"{away['current_pitcher']['first_name']} {away['current_pitcher']['last_name']}"
            play_log.append({
                'event': 'inning_start', 'inning': state.inning, 'half': 'bottom',
                'text': describe_inning_start(state.inning, 'bottom', state, pitcher_name),
                'runs': 0,
                'pn': pitcher_name, 'bn': None, 'b1': None, 'b2': None, 'b3': None,
            })
        
        batting_team = home
        pitching_team = away
        
        while state.outs < 3:
            batter = batting_team['lineup'][batting_team['batting_index'] % len(batting_team['lineup'])]
            pitcher = pitching_team['current_pitcher']
            init_player_stats(batter)
            init_player_stats(pitcher)
            
            # Stolen base attempt (runs for ALL games)
            if state.outs < 3:
                for base_idx in [0, 1]:
                    runner = state.bases[base_idx]
                    if runner is None:
                        continue
                    next_base = base_idx + 1
                    if next_base <= 2 and state.bases[next_base] is not None:
                        continue
                    speed = runner.get('speed', 50)
                    steal_chance = (speed - 40) * 0.003
                    if steal_chance > 0 and random.random() < steal_chance:
                        init_player_stats(runner)
                        base_names = ['first', 'second', 'third']
                        runner_name = f"{runner['first_name']} {runner['last_name']}"
                        if random.random() < (0.55 + speed * 0.003):
                            state.bases[next_base] = runner
                            state.bases[base_idx] = None
                            player_stats[runner['id']]['sb'] += 1
                            if not quick:
                                play_log.append({
                                    'event': 'stolen_base', 'inning': state.inning, 'half': state.half,
                                    'text': f"{runner_name} steals {base_names[next_base]}!", 'runs': 0,
                                })
                        else:
                            state.bases[base_idx] = None
                            state.outs += 1
                            player_stats[runner['id']]['cs'] += 1
                            if not quick:
                                play_log.append({
                                    'event': 'caught_stealing', 'inning': state.inning, 'half': state.half,
                                    'text': f"{runner_name} caught stealing {base_names[next_base]}!", 'runs': 0,
                                })
                        break
                if state.outs >= 3:
                    break
            
            if not quick:
                maybe_color_commentary(state, state.inning, 0, play_log, quick)
            
            _bot_score_before = state.home_score  # Capture before PA for run attribution
            _stuff = away_starter_stuff if pitcher == away['starter'] else 0.0
            event = simulate_plate_appearance(batter, pitcher, state, play_log, quick,
                                                bat_chem=home_chemistry, pit_chem=away_chemistry,
                                                pitcher_bonus=_stuff)
            pa_pitches = random.randint(3, 7)
            pitching_team['pitcher_pitch_count'] += pa_pitches
            player_stats[pitcher['id']]['pitches'] += pa_pitches
            
            # Update stats (same as above)
            bs = player_stats[batter['id']]
            ps = player_stats[pitcher['id']]
            
            # Attribute runs scored this PA to the pitcher (for in-game CG/pull decisions)
            score_after_bot = state.home_score
            ps['ra'] = ps.get('ra', 0) + (score_after_bot - _bot_score_before)
            ps['er'] = ps['ra']
            
            if event in ('single', 'double', 'triple', 'home_run'):
                bs['ab'] += 1
                bs['h'] += 1
                ps['ha'] += 1
                if event == 'double': bs['2b'] += 1
                elif event == 'triple': bs['3b'] += 1
                elif event == 'home_run':
                    bs['hr'] += 1
                    ps['hra'] += 1
                rbi = play_log[-1].get('rbi', 0)
                bs['rbi'] += rbi
            elif event == 'walk':
                bs['bb'] += 1
                ps['bba'] += 1
            elif event == 'hbp':
                bs['hbp'] += 1
                ps['hbp_p'] += 1
            elif event == 'strikeout':
                bs['ab'] += 1
                bs['so'] += 1
                ps['soa'] += 1
            elif event in ('out', 'sac_fly'):
                if event == 'sac_fly':
                    bs['sf'] += 1
                    bs['rbi'] += 1
                else:
                    bs['ab'] += 1
            elif event == 'double_play':
                bs['ab'] += 1
                bs['gidp'] += 1
            
            batting_team['batting_index'] += 1
            
            # Walk-off check
            if state.inning >= 9 and state.home_score > state.away_score:
                if not quick:
                    batter_name = f"{batter['first_name']} {batter['last_name']}"
                    # Get home team name if available
                    home_name = "the home team"
                    b1, b2, b3 = _base_state(state)
                    play_log.append({
                        'event': 'walkoff', 'inning': state.inning, 'half': 'bottom',
                        'text': describe_walkoff(batter_name, event, state.home_score, state.away_score, home_name),
                        'runs': 0,
                        'bn': batter_name, 'pn': pitcher_name if 'pitcher_name' in dir() else None,
                        'b1': b1, 'b2': b2, 'b3': b3,
                    })
                break
            
            if state.outs < 3 and should_pull_pitcher(pitching_team, state, pitcher,
                                                       pitcher_game_stats=player_stats.get(pitcher['id'])):
                old_pitcher = pitcher
                away_lead = state.away_score - state.home_score
                new_pitcher = bring_in_reliever(pitching_team, state, is_leading=(away_lead > 0), lead_size=away_lead)
                if new_pitcher != old_pitcher:
                    init_player_stats(new_pitcher)
                    away_pitchers.append(new_pitcher['id'])
                    if not quick:
                        old_name = f"{old_pitcher['first_name']} {old_pitcher['last_name']}"
                        new_name = f"{new_pitcher['first_name']} {new_pitcher['last_name']}"
                        b1, b2, b3 = _base_state(state)
                        play_log.append({
                            'event': 'pitching_change', 'inning': state.inning, 'half': state.half,
                            'text': describe_pitching_change(old_name, new_name, state, state.inning),
                            'runs': 0,
                            'pn': new_name, 'bn': None, 'b1': b1, 'b2': b2, 'b3': b3,
                        })
        
        # Track actual outs recorded by away pitchers this half
        # (For walkoffs, state.outs is 0-2; for complete halves, it's 3)
        state.away_pitching_outs += min(state.outs, 3)
        
        state.inning_scores['home'].append(state.current_inning_runs)
        state.inning += 1
    
    # === ASSIGN RUNS TO PLAYERS ===
    for pid, ps in player_stats.items():
        # Count runs scored from play_log
        pass  # Runs already tracked via score
    
    # Calculate runs scored per player (approximate from lineup position and events)
    # For simplicity, distribute runs among players who got on base
    for side in ['home', 'away']:
        lineup = home['lineup'] if side == 'home' else away['lineup']
        total_runs = state.home_score if side == 'home' else state.away_score
        on_base_players = [p for p in lineup if player_stats.get(p['id'], {}).get('h', 0) + player_stats.get(p['id'], {}).get('bb', 0) + player_stats.get(p['id'], {}).get('hbp', 0) > 0]
        
        runs_to_assign = total_runs
        for p in on_base_players:
            if runs_to_assign <= 0:
                break
            if random.random() < 0.5:
                player_stats[p['id']]['r'] += 1
                runs_to_assign -= 1
        # Assign remaining runs randomly
        while runs_to_assign > 0 and on_base_players:
            p = random.choice(on_base_players)
            player_stats[p['id']]['r'] += 1
            runs_to_assign -= 1
    
    # === PITCHING IP CALCULATION ===
    # Use accurately tracked outs per side
    total_away_outs = state.home_pitching_outs  # Outs recorded vs away batters
    total_home_outs = state.away_pitching_outs  # Outs recorded vs home batters
    
    # Distribute outs among pitchers proportionally to pitches thrown
    # Uses largest-remainder method to ensure total outs assigned == actual total
    for side, pitcher_ids, total_outs in [
        ('home', home_pitchers, total_away_outs),
        ('away', away_pitchers, total_home_outs)
    ]:
        total_pitches = sum(player_stats.get(pid, {}).get('pitches', 0) for pid in pitcher_ids)
        if total_pitches == 0:
            total_pitches = 1
        
        # Calculate exact proportions and integer floors
        proportions = []
        for pid in pitcher_ids:
            ps = player_stats.get(pid)
            if ps:
                exact = total_outs * (ps['pitches'] / total_pitches)
                proportions.append((pid, exact, int(exact)))
        
        # Assign floor values first
        assigned = sum(floor for _, _, floor in proportions)
        remainder = total_outs - assigned
        
        # Distribute remaining outs to pitchers with largest fractional parts
        remainders = [(pid, exact - floor) for pid, exact, floor in proportions]
        remainders.sort(key=lambda x: -x[1])
        
        for i, (pid, _) in enumerate(remainders):
            ps = player_stats.get(pid)
            if ps:
                base_outs = next(floor for p, _, floor in proportions if p == pid)
                ps['ip_outs'] = base_outs + (1 if i < remainder else 0)
                
                # RA is now tracked per-pitcher during gameplay (not overwritten)
                # er = ra for simplicity (no unearned run tracking)
                ps['er'] = ps.get('ra', 0)
    
    # === W/L/S DECISIONS (MLB-realistic rules) ===
    # W: Starter gets W if pitched 5+ IP (15 outs) and team won.
    #    If starter doesn't qualify, W goes to the reliever who was "pitcher of record"
    #    when the winning team took the lead. Simplified: first reliever gets credit
    #    (most common in real MLB — the middle reliever who bridges to the closer).
    # L: Goes to the pitcher who gave up the go-ahead run (simplified: most ER allowed).
    # S: Last pitcher if he's not the winner, entered with lead of <=3, recorded 1+ out.
    home_won = state.home_score > state.away_score
    
    def _assign_decisions(win_pitchers, lose_pitchers, win_score, lose_score):
        """Assign W/L/S for one side."""
        # --- WINNING PITCHER ---
        if len(win_pitchers) == 1:
            player_stats[win_pitchers[0]]['decision'] = 'W'
        else:
            starter_stats = player_stats[win_pitchers[0]]
            if starter_stats['ip_outs'] >= 15:  # 5+ IP → starter gets W
                starter_stats['decision'] = 'W'
            else:
                # W goes to first reliever (pitcher of record heuristic)
                # In real MLB, it's the reliever pitching when lead was taken.
                # First reliever is the most common recipient.
                relievers = win_pitchers[1:]
                if relievers:
                    # Give to first reliever who recorded at least 1 out
                    given = False
                    for rpid in relievers:
                        if player_stats[rpid].get('ip_outs', 0) >= 1:
                            player_stats[rpid]['decision'] = 'W'
                            given = True
                            break
                    if not given:
                        player_stats[relievers[0]]['decision'] = 'W'
        
        # --- LOSING PITCHER ---
        if len(lose_pitchers) == 1:
            player_stats[lose_pitchers[0]]['decision'] = 'L'
        else:
            # L goes to the pitcher who allowed the most earned runs
            # Tie-break: pitcher who entered earliest (first in list)
            worst_er = -1
            worst_pid = lose_pitchers[0]
            for pid in lose_pitchers:
                er = player_stats[pid].get('er', 0)
                if er > worst_er:
                    worst_er = er
                    worst_pid = pid
            player_stats[worst_pid]['decision'] = 'L'
        
        # --- SAVE ---
        if len(win_pitchers) > 1:
            last_pid = win_pitchers[-1]
            wp_id = [pid for pid in win_pitchers if player_stats[pid].get('decision') == 'W']
            lead = win_score - lose_score
            if (wp_id and last_pid != wp_id[0] and 
                player_stats[last_pid]['ip_outs'] >= 1 and lead <= 3):
                player_stats[last_pid]['decision'] = 'S'
    
    if home_won:
        _assign_decisions(home_pitchers, away_pitchers, state.home_score, state.away_score)
    else:
        _assign_decisions(away_pitchers, home_pitchers, state.away_score, state.home_score)
    
    # Calculate innings played (away always has the most entries)
    num_innings = len(state.inning_scores['away'])
    
    return {
        'home_score': state.home_score,
        'away_score': state.away_score,
        'home_hits': state.home_hits,
        'away_hits': state.away_hits,
        'innings': num_innings,
        'inning_scores': state.inning_scores,
        'play_log': play_log if not quick else [],
        'player_stats': player_stats,
        'home_lineup': [p['id'] for p in home['lineup']],
        'away_lineup': [p['id'] for p in away['lineup']],
        'home_pitchers': home_pitchers,
        'away_pitchers': away_pitchers,
    }


def generate_headline(home_name, away_name, home_score, away_score, player_stats, home_won):
    """Generate a newspaper-style headline for the game."""
    diff = abs(home_score - away_score)
    winner = home_name if home_won else away_name
    loser = away_name if home_won else home_name
    w_score = home_score if home_won else away_score
    l_score = away_score if home_won else home_score
    
    # Find top performer
    best_batter = None
    best_hr = 0
    best_hits = 0
    for pid, s in player_stats.items():
        if s['hr'] > best_hr or (s['hr'] == best_hr and s['h'] > best_hits):
            best_hr = s['hr']
            best_hits = s['h']
            best_batter = s['player']
    
    templates = []
    
    if diff >= 7:
        templates = [
            f"{winner} Demolish {loser} {w_score}-{l_score}",
            f"{winner} Cruise Past {loser} in Blowout, {w_score}-{l_score}",
            f"{loser} Humbled as {winner} Roll, {w_score}-{l_score}",
        ]
    elif diff >= 4:
        templates = [
            f"{winner} Dominate {loser}, {w_score}-{l_score}",
            f"{winner} Pull Away from {loser}, {w_score}-{l_score}",
        ]
    elif diff == 1:
        templates = [
            f"{winner} Edge {loser} in Thriller, {w_score}-{l_score}",
            f"{winner} Survive {loser} Scare, {w_score}-{l_score}",
            f"Nail-Biter: {winner} Top {loser} {w_score}-{l_score}",
        ]
    else:
        templates = [
            f"{winner} Top {loser}, {w_score}-{l_score}",
            f"{winner} Beat {loser} {w_score}-{l_score}",
            f"{winner} Down {loser}, {w_score}-{l_score}",
        ]
    
    if best_batter and best_hr >= 2:
        name = f"{best_batter['first_name'][0]}. {best_batter['last_name']}"
        templates.append(f"{name} Belts {best_hr} Homers as {winner} Win {w_score}-{l_score}")
    
    return random.choice(templates)


if __name__ == '__main__':
    # Quick test
    from models import init_db, get_db
    from league_setup import setup_league, create_season
    from player_generator import populate_league
    
    init_db()
    setup_league()
    populate_league()
    
    conn = get_db()
    home_roster = conn.execute('SELECT * FROM players WHERE team_id=1 AND is_active=1').fetchall()
    away_roster = conn.execute('SELECT * FROM players WHERE team_id=2 AND is_active=1').fetchall()
    conn.close()
    
    result = simulate_game([dict(r) for r in home_roster], [dict(r) for r in away_roster])
    print(f"Score: {result['away_score']} - {result['home_score']}")
    print(f"Innings: {result['innings']}")
    print(f"Hits: {result['away_hits']} - {result['home_hits']}")
    print(f"Play-by-play entries: {len(result['play_log'])}")
