"""
UBL Narration Engine — Dramatic Play-by-Play Commentary
Generates pitch-by-pitch sequences, situational color commentary,
and varied announcer-style calls for every plate appearance.
"""
import random

# Import expansion pack
try:
    from narration_expansion import (HR_SOLO_EXTRA, HR_MULTI_EXTRA, GRAND_SLAM_EXTRA,
        STRIKEOUT_EXTRA, SINGLE_EXTRA, DOUBLE_EXTRA, OUT_EXTRA, COLOR_COMMENTARY)
    _HAS_EXPANSION = True
except ImportError:
    _HAS_EXPANSION = False

# =========================================================================
# PITCH DESCRIPTIONS
# =========================================================================

FASTBALL_CALLS = [
    "Fastball, {loc}.", "Heater, {loc}.", "Gas! {loc}.",
    "Four-seamer, {loc}.", "Fires one in, {loc}.", "Brings the heat, {loc}.",
    "Hard one, {loc}.", "Blows it by — {loc}.", "Here's the fastball... {loc}.",
]
BREAKING_CALLS = [
    "Curveball, {loc}.", "Slider, {loc}.", "Breaking ball, {loc}.",
    "Snaps off a curve — {loc}.", "Bender, {loc}.", "Nasty slider, {loc}.",
    "Hooks a breaking ball, {loc}.", "Sharp curve, {loc}.",
]
OFFSPEED_CALLS = [
    "Changeup, {loc}.", "Off-speed, {loc}.", "Change of pace, {loc}.",
    "Takes something off it — {loc}.", "Pulls the string, {loc}.",
    "Changeup dips — {loc}.", "Slow curve, {loc}.",
]

STRIKE_LOCS = [
    "paints the corner", "catches the outside edge", "right down the middle",
    "nips the inside corner", "at the knees", "freezes the batter",
    "on the black", "catches the zone", "punches the corner",
    "right over the plate", "dotted on the outside corner",
]
BALL_LOCS = [
    "just misses outside", "low and away", "high", "in the dirt",
    "sails wide", "off the plate inside", "bounces in front",
    "way outside", "up and in", "just off the outside corner",
    "drifts high", "pulls it just wide",
]
FOUL_DESCS = [
    "fouled back", "fouled off to the right", "fouled straight back",
    "lined foul down the left side", "fouled off — stays alive",
    "fights it off, foul", "gets a piece of it — foul",
    "fouls it back hard", "just foul down the line",
    "tips it back — foul ball", "chops it foul",
]
SWING_MISS = [
    "swings and misses", "whiffs", "swings right through it",
    "can't catch up to that one", "swing and a miss",
    "waves at it", "misses badly", "fooled — swings and misses",
    "fans on the pitch", "comes up empty",
]
CALLED_STRIKE = [
    "called strike", "caught looking", "doesn't swing — strike",
    "just watches it go by — strike", "takes it for a strike",
    "freezes — called strike", "lets it go for a strike",
    "no swing — that's a strike",
]
TAKE_BALL = [
    "takes it", "lays off", "doesn't chase", "watches it go by",
    "holds up — ball", "lets it pass", "good eye — ball",
]

# =========================================================================
# PITCH SEQUENCE GENERATOR
# =========================================================================

def _pick_pitch_type():
    r = random.random()
    if r < 0.50:
        return 'fastball', random.choice(FASTBALL_CALLS)
    elif r < 0.80:
        return 'breaking', random.choice(BREAKING_CALLS)
    else:
        return 'offspeed', random.choice(OFFSPEED_CALLS)


def generate_outcome_pitch(outcome):
    """Generate the pitch description for the final outcome of an at-bat.
    
    Returns a string like 'Fastball, paints the corner —' that gets
    prepended to the outcome call so the viewer sees what pitch was thrown.
    """
    ptype, template = _pick_pitch_type()
    
    if outcome in ('strikeout',):
        # Strike location — batter missed or froze
        loc = random.choice(STRIKE_LOCS)
    elif outcome in ('walk',):
        # Ball location — pitcher missed
        loc = random.choice(BALL_LOCS)
    elif outcome == 'hbp':
        loc = random.choice(["up and in", "inside", "way inside", "tails back in"])
    elif outcome == 'home_run':
        # Pitcher made a mistake — hittable location
        mistake_locs = [
            "right down the middle", "middle-middle", "belt high over the plate",
            "hangs one right there", "up in the zone", "gets too much of the plate",
            "leaves it up", "hangs a breaking ball", "left one over the heart",
        ]
        loc = random.choice(mistake_locs)
    elif outcome in ('double', 'triple', 'single'):
        # Contact locations — mix of strikes and borderline
        contact_locs = [
            "over the plate", "on the outer half", "low in the zone",
            "catches too much plate", "inside corner", "belt high",
            "at the knees", "right there", "on the black",
            "middle-away", "down in the zone", "on the inner half",
        ]
        loc = random.choice(contact_locs)
    elif outcome in ('double_play', 'sac_fly', 'out'):
        # Out locations — pitcher executed
        loc = random.choice(STRIKE_LOCS[:8] + ["low in the zone", "on the outer half"])
    else:
        loc = random.choice(STRIKE_LOCS)
    
    pitch_desc = template.format(loc=loc)
    return pitch_desc


def generate_pitch_sequence(batter, pitcher, outcome, probs):
    """Generate a realistic pitch sequence leading to the given outcome.
    
    Returns list of pitch descriptions (text strings).
    """
    pitches = []
    balls = 0
    strikes = 0
    
    # Determine total pitches before the final outcome pitch
    if outcome == 'strikeout':
        # Need to reach 2 strikes, then outcome is strike 3
        pre_pitches = random.choice([2, 3, 3, 4, 4, 5, 5, 6])
    elif outcome == 'walk':
        # Need to reach 3 balls, then outcome is ball 4
        pre_pitches = random.choice([3, 4, 4, 5, 5, 6])
    elif outcome == 'hbp':
        pre_pitches = random.randint(0, 3)
    elif outcome == 'home_run':
        pre_pitches = random.choice([0, 1, 1, 2, 2, 3])
    elif outcome in ('single', 'double', 'triple'):
        pre_pitches = random.choice([0, 1, 1, 2, 2, 3, 3, 4])
    else:  # out, double_play, sac_fly
        pre_pitches = random.choice([0, 1, 1, 2, 2, 3])
    
    # Generate each pitch maintaining valid count
    for _ in range(pre_pitches):
        # Don't exceed penultimate count for the outcome
        if outcome == 'strikeout' and strikes >= 2:
            # Must throw balls or fouls
            what = 'ball' if balls < 3 else 'foul'
        elif outcome == 'walk' and balls >= 3:
            # Must throw strikes or fouls
            what = random.choice(['strike', 'foul']) if strikes < 2 else 'foul'
        elif balls >= 3 and outcome != 'walk':
            # Can't walk them, throw strike/foul
            what = random.choice(['strike', 'foul']) if strikes < 2 else 'foul'
        elif strikes >= 2:
            # At 2 strikes, can only throw balls or fouls
            what = random.choice(['ball', 'foul', 'foul'])
        else:
            what = random.choice(['ball', 'strike', 'strike', 'foul'])
        
        count_str = f"{balls}-{strikes}"
        ptype, template = _pick_pitch_type()
        
        if what == 'ball':
            loc = random.choice(BALL_LOCS)
            desc = template.format(loc=loc)
            action = random.choice(TAKE_BALL)
            balls += 1
            pitches.append(f"  {count_str}: {desc} {action}. Ball {balls}.")
        elif what == 'strike':
            loc = random.choice(STRIKE_LOCS)
            desc = template.format(loc=loc)
            if random.random() < 0.5:
                action = random.choice(CALLED_STRIKE)
            else:
                action = random.choice(SWING_MISS)
            strikes += 1
            pitches.append(f"  {count_str}: {desc} {action}. Strike {strikes}.")
        elif what == 'foul':
            desc = random.choice(FOUL_DESCS)
            if strikes < 2:
                strikes += 1
                pitches.append(f"  {count_str}: {desc}. {balls}-{strikes}.")
            else:
                pitches.append(f"  {count_str}: {desc}. Still {balls}-2.")
    
    return pitches


# =========================================================================
# SITUATIONAL AWARENESS
# =========================================================================

def describe_situation(state, inning, half, outs):
    """Brief situational description for color commentary."""
    parts = []
    
    runners = []
    if state.bases[0]:
        runners.append("1st")
    if state.bases[1]:
        runners.append("2nd")
    if state.bases[2]:
        runners.append("3rd")
    
    if runners:
        parts.append(f"Runner{'s' if len(runners) > 1 else ''} on {' and '.join(runners)}")
    else:
        parts.append("Bases empty")
    
    parts.append(f"{outs} out{'s' if outs != 1 else ''}")
    
    return ", ".join(parts) + "."


def is_high_leverage(state, inning):
    """Determine if this is a high-pressure situation."""
    diff = abs(state.home_score - state.away_score)
    late = inning >= 7
    runners_scoring = state.bases[1] is not None or state.bases[2] is not None
    tying_run_on = False
    
    if diff <= 2 and late:
        return True
    if diff <= 1 and runners_scoring:
        return True
    if state.bases[0] and state.bases[1] and state.bases[2]:
        return True
    if inning >= 9:
        return True
    return False


# =========================================================================
# BATTER STEP-IN CALLS
# =========================================================================

STEPIN_NORMAL = [
    "{batter} steps in.", "{batter} digs in at the plate.",
    "Now batting: {batter}.", "Here's {batter}.",
    "{batter} comes to the plate.", "{batter} settles into the box.",
    "Next up, {batter}.", "{batter} takes his stance.",
]
STEPIN_CLUTCH = [
    "Big spot here for {batter}.", "This is a huge at-bat for {batter}.",
    "Pressure on {batter} here.", "All eyes on {batter}.",
    "{batter} in a massive spot.", "Can {batter} deliver here?",
    "The moment belongs to {batter}.", "Clutch time for {batter}.",
]
STEPIN_LEADOFF = [
    "{batter} leads off the inning.", "{batter} steps in to start the frame.",
    "Leading off, {batter}.", "{batter} to get things started.",
]
STEPIN_TWORBI = [
    "{batter} with runners in scoring position.", "{batter} has a chance to do some damage here.",
    "RBI opportunity for {batter}.", "Ducks on the pond for {batter}.",
]

def batter_stepin(batter_name, state, inning, outs, is_leadoff=False):
    """Generate the batter step-in announcement."""
    high_lev = is_high_leverage(state, inning)
    risp = state.bases[1] is not None or state.bases[2] is not None
    
    if high_lev and risp:
        template = random.choice(STEPIN_CLUTCH + STEPIN_TWORBI)
    elif high_lev:
        template = random.choice(STEPIN_CLUTCH)
    elif is_leadoff:
        template = random.choice(STEPIN_LEADOFF)
    elif risp:
        template = random.choice(STEPIN_TWORBI)
    else:
        template = random.choice(STEPIN_NORMAL)
    
    return template.format(batter=batter_name)


# =========================================================================
# OUTCOME DESCRIPTIONS (DRAMATIC)
# =========================================================================

def describe_strikeout(batter_name, pitcher_name, balls, strikes, state, inning):
    """Generate strikeout text."""
    count = f"{balls}-2"
    high_lev = is_high_leverage(state, inning)
    
    if high_lev and state.outs >= 2:
        calls = [
            f"GOT HIM! {pitcher_name} punches out {batter_name} to end the threat!",
            f"STRUCK HIM OUT! {batter_name} goes down swinging in a huge spot!",
            f"K! {pitcher_name} blows it past {batter_name} when it matters most!",
            f"And he RINGS HIM UP! {batter_name} caught looking to end the inning!",
        ]
    elif state.outs >= 2:
        calls = [
            f"{batter_name} strikes out to end the inning.",
            f"Struck out! {batter_name} goes down to end the frame.",
            f"K for {pitcher_name}! {batter_name} strikes out. Side retired.",
            f"{batter_name} whiffs to retire the side.",
        ]
    else:
        calls = [
            f"{batter_name} strikes out.",
            f"K! {batter_name} goes down swinging.",
            f"{batter_name} caught looking — strike three!",
            f"{pitcher_name} gets {batter_name} on strikes.",
            f"Struck him out! {batter_name} punchout.",
            f"Swing and a miss! {batter_name} strikes out.",
        ]
    return random.choice(calls)


def describe_walk(batter_name, pitcher_name, runs, score_text, state, inning):
    """Generate walk text."""
    if runs > 0:
        calls = [
            f"Ball four! {batter_name} walks and a run scores! {score_text}",
            f"Walk! {batter_name} takes first and forces in a run! {score_text}",
            f"Bases loaded walk! {batter_name} brings in a run. {score_text}",
        ]
    else:
        calls = [
            f"{batter_name} draws a walk.",
            f"Ball four — {batter_name} takes first base.",
            f"Free pass for {batter_name}.",
            f"{pitcher_name} walks {batter_name}.",
            f"{batter_name} works a walk.",
        ]
    return random.choice(calls)


def describe_hbp(batter_name, pitcher_name, runs, score_text):
    """Generate HBP text."""
    if runs > 0:
        calls = [
            f"{batter_name} hit by pitch! Run scores with the bases loaded! {score_text}",
            f"Plunked! {batter_name} takes one for the team and a run comes in. {score_text}",
        ]
    else:
        calls = [
            f"{batter_name} hit by pitch. Takes first base.",
            f"Ouch! {batter_name} gets plunked. First base.",
            f"Hit by pitch — {batter_name} to first.",
            f"{pitcher_name} catches {batter_name} on the elbow. Take your base.",
        ]
    return random.choice(calls)


def describe_home_run(batter_name, runs, score_text, state, inning):
    """Generate home run text."""
    high_lev = is_high_leverage(state, inning)
    
    if runs == 4:
        calls = [
            f"GRAND SLAM!! {batter_name} CLEARS THE BASES! {score_text}",
            f"IT'S A GRAND SLAM! {batter_name} launches one with the bases juiced! {score_text}",
            f"GOODBYE! {batter_name} with a GRAND SLAM! {score_text}",
            f"ARE YOU KIDDING ME?! GRAND SLAM for {batter_name}! {score_text}",
        ]
        if _HAS_EXPANSION:
            calls.extend([t.format(batter=batter_name, score=score_text) for t in GRAND_SLAM_EXTRA])
    elif runs == 3:
        calls = [
            f"THREE-RUN BOMB! {batter_name} crushes one deep! {score_text}",
            f"WAY BACK... GONE! {batter_name} with a 3-run homer! {score_text}",
            f"THREE-RUN SHOT! {batter_name} deposits one in the seats! {score_text}",
        ]
    elif runs == 2:
        calls = [
            f"TWO-RUN HOMER! {batter_name} goes deep! {score_text}",
            f"DEEP DRIVE... GONE! {batter_name} with a 2-run blast! {score_text}",
            f"LAUNCHED! {batter_name} clobbers a 2-run home run! {score_text}",
        ]
    else:
        if high_lev:
            calls = [
                f"GONE!! {batter_name} CRUSHES one in a HUGE spot! Solo homer! {score_text}",
                f"HIGH FLY BALL... FORGET ABOUT IT! {batter_name} goes yard! {score_text}",
                f"BOOM! {batter_name} launches a solo shot when it matters most! {score_text}",
            ]
        else:
            calls = [
                f"HOME RUN! {batter_name} drives one out! Solo shot. {score_text}",
                f"DEEP FLY BALL... GONE! {batter_name} goes yard! {score_text}",
                f"GET UP, GET OUTTA HERE, GONE! {batter_name} homers! {score_text}",
                f"Long ball! {batter_name} deposits a solo homer into the stands. {score_text}",
                f"See ya! {batter_name} crushes one. Solo homer. {score_text}",
                f"That ball is CRUSHED! {batter_name} with a solo home run! {score_text}",
            ]
            if _HAS_EXPANSION:
                calls.extend([t.format(batter=batter_name, score=score_text) for t in HR_SOLO_EXTRA])
    return random.choice(calls)


def describe_triple(batter_name, runs, score_text, state, inning):
    """Generate triple text."""
    if runs > 0:
        calls = [
            f"TRIPLE! {batter_name} rips one to the gap and legs out a three-bagger! {runs} run(s) score! {score_text}",
            f"Off the wall! {batter_name} races into third with a triple! {runs} come around to score! {score_text}",
            f"TRIPLE for {batter_name}! Ball rolls to the wall and {runs} run(s) come in! {score_text}",
        ]
    else:
        calls = [
            f"TRIPLE! {batter_name} splits the gap and motors into third!",
            f"Three-bagger! {batter_name} rips one to the wall!",
            f"A TRIPLE for {batter_name}! That ball flew to the gap!",
            f"Into the corner — {batter_name} hustles all the way to third!",
        ]
    return random.choice(calls)


def describe_double(batter_name, runs, score_text, state, inning):
    """Generate double text."""
    if runs > 0:
        calls = [
            f"DOUBLE! {batter_name} rips one off the wall! {runs} run(s) score! {score_text}",
            f"Line drive into the gap! {batter_name} in with a double — {runs} come around! {score_text}",
            f"Smoked into the corner — {batter_name} doubles and drives in {runs}! {score_text}",
            f"RBI double! {batter_name} sends it into the gap! {score_text}",
        ]
    else:
        calls = [
            f"Double! {batter_name} rips one into the gap.",
            f"Off the wall! {batter_name} slides into second with a double.",
            f"Line drive! {batter_name} doubles to the left-center gap.",
            f"Hard shot down the line — {batter_name} in with a stand-up double.",
        ]
    return random.choice(calls)


def describe_single(batter_name, runs, score_text, state, inning):
    """Generate single text."""
    high_lev = is_high_leverage(state, inning)
    
    if runs > 0 and high_lev:
        calls = [
            f"BASE HIT! {batter_name} comes through in the clutch! {runs} run(s) score! {score_text}",
            f"CLUTCH single by {batter_name}! A run comes around! {score_text}",
            f"DELIVERS! {batter_name} lines one into the outfield — {runs} score! {score_text}",
            f"Single up the middle! {batter_name} with the BIG hit! {runs} come in! {score_text}",
        ]
    elif runs > 0:
        calls = [
            f"Single! {batter_name} lines one and {runs} run(s) score! {score_text}",
            f"RBI single for {batter_name}! {score_text}",
            f"Base hit! {batter_name} gets one through and a run comes home. {score_text}",
            f"Into the outfield — {batter_name} singles and drives in {runs}. {score_text}",
        ]
    else:
        calls = [
            f"{batter_name} singles.",
            f"Line drive single for {batter_name}.",
            f"Base hit — {batter_name} lines one through the infield.",
            f"{batter_name} slaps one into right for a single.",
            f"Ground ball finds a hole — {batter_name} singles.",
            f"{batter_name} bloops one into shallow center — single.",
            f"Clean single for {batter_name}.",
        ]
    return random.choice(calls)


def describe_out(batter_name, state, inning):
    """Generate out text with variety."""
    high_lev = is_high_leverage(state, inning)
    
    fielders_ground = [
        "to short", "to second", "to the pitcher", "to third", "to first",
    ]
    fielders_fly = [
        "to center", "to left", "to right", "to shallow center",
        "to deep left", "to the warning track in right",
    ]
    
    out_type = random.random()
    if out_type < 0.35:
        # Groundout
        to = random.choice(fielders_ground)
        if high_lev and state.outs >= 2:
            calls = [
                f"Grounds out {to}. And that'll end the threat!",
                f"Bouncer {to} — that's the third out.",
                f"Tapper {to} — the side is retired.",
            ]
        else:
            calls = [
                f"{batter_name} grounds out {to}.",
                f"Groundball {to} — {batter_name} is retired.",
                f"Routine grounder {to}. {batter_name} out.",
                f"Bouncer {to} for the out.",
            ]
    elif out_type < 0.65:
        # Flyout
        to = random.choice(fielders_fly)
        if high_lev and state.outs >= 2:
            calls = [
                f"Fly ball {to}... and it's caught! Inning over!",
                f"High fly {to}... camped under it... GOT IT! Side retired.",
            ]
        else:
            calls = [
                f"{batter_name} flies out {to}.",
                f"Fly ball {to} — caught for the out.",
                f"Routine fly {to}. {batter_name} retired.",
                f"Can of corn {to}. Easy out.",
            ]
    elif out_type < 0.85:
        # Lineout
        to = random.choice(fielders_ground + fielders_fly[:3])
        calls = [
            f"{batter_name} lines out {to}.",
            f"Hard-hit ball — but right at {to.replace('to ', '')}. Out.",
            f"Liner {to} — nice snag for the out.",
        ]
    else:
        # Popup
        calls = [
            f"{batter_name} pops out to the infield.",
            f"Pop fly — easy out.",
            f"Sky-high popup — caught for the out.",
            f"{batter_name} pops it up. Infielder settles under it.",
        ]
    
    return random.choice(calls)


def describe_double_play(batter_name, state, inning):
    """Generate double play text."""
    high_lev = is_high_leverage(state, inning)
    
    if high_lev:
        calls = [
            f"DOUBLE PLAY! {batter_name} grounds into the twin killing! What a play to end the threat!",
            f"TURNED TWO! {batter_name} hits into a huge double play! Inning over!",
            f"6-4-3! {batter_name} grounds into a rally-killing double play!",
        ]
    else:
        calls = [
            f"{batter_name} grounds into a double play. 6-4-3.",
            f"Double play ball! {batter_name} hits into the 4-6-3.",
            f"Twin killing — {batter_name} grounds into a DP.",
            f"Around the horn — double play. {batter_name} retired along with the runner.",
            f"Tailor-made DP ball from {batter_name}. Two outs.",
        ]
    return random.choice(calls)


def describe_sac_fly(batter_name, score_text, state, inning):
    """Generate sacrifice fly text."""
    high_lev = is_high_leverage(state, inning)
    
    if high_lev:
        calls = [
            f"Deep enough! {batter_name} lifts a sac fly and the run scores! {score_text}",
            f"Fly ball — the runner tags and SCORES! Sacrifice fly for {batter_name}! {score_text}",
            f"Sac fly! {batter_name} gets the run home in a big spot! {score_text}",
        ]
    else:
        calls = [
            f"{batter_name} hits a sacrifice fly. Run scores. {score_text}",
            f"Fly ball to the outfield — runner tags and scores. Sac fly for {batter_name}. {score_text}",
            f"Deep fly — {batter_name} drives in a run with a sacrifice fly. {score_text}",
        ]
    return random.choice(calls)


def describe_pitching_change(old_name, new_name, state, inning):
    """Generate pitching change text."""
    calls = [
        f"Pitching change: {new_name} coming in to replace {old_name}.",
        f"Here comes {new_name} out of the bullpen. {old_name}'s day is done.",
        f"Warm-up tosses for {new_name}. {old_name} exits.",
        f"The manager makes the call — {new_name} enters the game for {old_name}.",
        f"New arm: {new_name} jogs in from the bullpen.",
    ]
    return random.choice(calls)


def describe_walkoff(batter_name, event, home_score, away_score, home_name):
    """Generate walkoff text."""
    calls = [
        f"WALK-OFF!! {batter_name} wins it for {home_name}! Final: {home_score}-{away_score}!",
        f"BALLGAME!! {batter_name} with the WALK-OFF {event.replace('_', ' ')}! {home_name} win, {home_score}-{away_score}!",
        f"IT'S OVER! {batter_name} does it! {home_name} walk it off, {home_score}-{away_score}!",
        f"THE CROWD GOES WILD! Walk-off for {batter_name}! {home_name} take it {home_score}-{away_score}!",
    ]
    return random.choice(calls)


# =========================================================================
# INNING START DESCRIPTIONS
# =========================================================================

def describe_inning_start(inning, half, state, pitcher_name=None):
    """Generate inning start text with context."""
    arrow = "▲" if half == 'top' else "▼"
    half_text = "Top" if half == 'top' else "Bottom"
    
    ordinals = {1: '1st', 2: '2nd', 3: '3rd'}
    ord_text = ordinals.get(inning, f"{inning}th")
    
    score_text = f"({state.away_score}-{state.home_score})"
    
    base = f"{arrow} {half_text} of the {ord_text}"
    
    if inning == 1 and half == 'top':
        return f"{base} — Let's play ball! {score_text}"
    elif inning >= 9 and half == 'bottom' and state.home_score < state.away_score:
        diff = state.away_score - state.home_score
        return f"{base} — Home team trails by {diff}. Last chance! {score_text}"
    elif inning >= 9 and half == 'bottom' and state.home_score == state.away_score:
        return f"{base} — Tied up! Walk-off opportunity! {score_text}"
    elif inning >= 10:
        return f"{base} — Extra innings! {score_text}"
    elif inning >= 7 and abs(state.home_score - state.away_score) <= 2:
        return f"{base} — Tight ballgame heading into the stretch. {score_text}"
    else:
        return f"{base} {score_text}"


# =========================================================================
# STOLEN BASE ATTEMPT (adds variety between PAs)
# =========================================================================

def maybe_stolen_base(state, play_log, inning, quick=False):
    """Chance for a stolen base attempt between PAs. Returns True if event occurred."""
    if quick:
        return False
    
    # Only if runner on 1st or 2nd, less than 2 outs
    if state.outs >= 2:
        return False
    
    for base_idx in [0, 1]:  # Check 1st and 2nd
        runner = state.bases[base_idx]
        if runner is None:
            continue
        next_base = base_idx + 1
        if next_base <= 2 and state.bases[next_base] is not None:
            continue  # Next base occupied
        
        speed = runner.get('speed', 50)
        steal_chance = (speed - 40) * 0.003  # Only fast guys attempt
        if steal_chance <= 0:
            continue
        
        if random.random() < steal_chance:
            runner_name = f"{runner['first_name']} {runner['last_name']}"
            base_names = ['first', 'second', 'third']
            
            # Success rate based on speed
            success = random.random() < (0.55 + speed * 0.003)
            
            if success:
                state.bases[next_base] = runner
                state.bases[base_idx] = None
                text = random.choice([
                    f"{runner_name} STEALS {base_names[next_base]}!",
                    f"There he goes! {runner_name} swipes {base_names[next_base]}!",
                    f"Safe! {runner_name} steals {base_names[next_base]} base.",
                    f"STOLEN BASE! {runner_name} takes {base_names[next_base]}.",
                ])
                play_log.append({
                    'event': 'stolen_base', 'inning': inning, 'half': state.half,
                    'text': text, 'runs': 0,
                })
            else:
                state.bases[base_idx] = None
                state.outs += 1
                text = random.choice([
                    f"{runner_name} caught stealing {base_names[next_base]}!",
                    f"THROWN OUT! {runner_name} nailed trying to steal.",
                    f"Caught! {runner_name} out at {base_names[next_base]}.",
                ])
                play_log.append({
                    'event': 'caught_stealing', 'inning': inning, 'half': state.half,
                    'text': text, 'runs': 0,
                })
            return True
    return False


# =========================================================================
# COLOR COMMENTARY (between-PA flavor)
# =========================================================================

def maybe_color_commentary(state, inning, game_day, play_log, quick=False):
    """Occasional color commentary for atmosphere."""
    if quick or random.random() > 0.08:
        return
    
    diff = abs(state.home_score - state.away_score)
    total = state.home_score + state.away_score
    
    comments = []
    
    if inning == 7 and state.half == 'top':
        comments.append("Time for the 7th inning stretch!")
    if total == 0 and inning >= 5:
        comments.append("Still scoreless through {0} innings. A real pitcher's duel.".format(inning))
    if total >= 15:
        comments.append("What a wild, high-scoring affair this has been.")
    if diff == 0 and inning >= 7:
        comments.append("All knotted up here in the late innings. Someone's got to blink.")
    if diff >= 8:
        comments.append("This one's getting out of hand.")
    if inning >= 10:
        comments.append("Free baseball, folks. Extra innings!")
    
    # Generic atmosphere
    generic = [
        "Beautiful night for baseball.",
        "The crowd is into this one.",
        "You can feel the tension in the stadium.",
        "Great atmosphere here tonight.",
        "The fans are on their feet.",
    ]
    if _HAS_EXPANSION:
        generic.extend(COLOR_COMMENTARY)
    
    if comments:
        text = random.choice(comments)
    elif random.random() < 0.3:
        text = random.choice(generic)
    else:
        return
    
    play_log.append({
        'event': 'commentary', 'inning': inning, 'half': state.half,
        'text': f"💬 {text}", 'runs': 0,
    })
