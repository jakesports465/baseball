"""
UBL Narration Expansion Pack
Additional commentary and headline templates to prevent recycling.
Import this module to patch narration.py with expanded templates.
"""
import random


# =========================================================================
# EXPANDED HOME RUN CALLS
# =========================================================================
HR_SOLO_EXTRA = [
    "SWING AND A DRIVE! Deep left field... that ball is GONE! {batter} with a solo shot. {score}",
    "Hammered to right! {batter} gets all of it — solo home run! {score}",
    "LAUNCHED! {batter} absolutely destroys that pitch. Solo homer. {score}",
    "Touch 'em all, {batter}! Solo jack over the wall. {score}",
    "{batter} unloads on a hanging curve — solo blast! {score}",
    "There it goes! {batter} with the power stroke — solo homer. {score}",
    "Whoa! {batter} got every bit of that one. Solo home run. {score}",
    "Upper deck! {batter} absolutely obliterates that ball. Solo HR. {score}",
    "OFF THE SCOREBOARD! {batter} demolishes one for a solo homer. {score}",
    "You can ring it up! {batter} parks one in the bleachers. {score}",
    "Back, back, back... GONE! {batter} hits a moonshot. Solo HR. {score}",
    "HIT IT A TON! {batter} with a no-doubt solo homer. {score}",
    "That one's not coming back. {batter} goes yard. {score}",
    "Opposite field power! {batter} muscles one out for a solo home run. {score}",
    "First-pitch ambush! {batter} jumps on it and sends it into orbit. {score}",
]

HR_MULTI_EXTRA = [
    "{batter} drives one into the gap — NO, it's GONE! {runs}-run homer! {score}",
    "CRUSHED to straightaway center! {batter} with a {runs}-run bomb! {score}",
    "Cleared the wall by a mile! {batter} uncorks a {runs}-run blast! {score}",
    "{batter} muscles up and UNLOADS — {runs}-run homer! {score}",
    "MOONSHOT! {batter} sends it into the second deck — {runs}-run HR! {score}",
    "This place is ROCKING! {batter} connects for a {runs}-run homer! {score}",
]

GRAND_SLAM_EXTRA = [
    "SALAMI TIME! {batter} CLEARS THE BASES with a GRAND SLAM!! {score}",
    "THE GRAND SALAMI! {batter} empties the bases with one swing! {score}",
    "BASES LOADED AND {batter} DELIVERS! GRAND SLAM! The crowd erupts! {score}",
    "FOUR RUNS SCORE! {batter} with the GRAND SLAM! Pandemonium! {score}",
    "ABSOLUTE MAMMOTH SLAM! {batter} crushes a grand slam to blow this open! {score}",
]


# =========================================================================
# EXPANDED STRIKEOUT CALLS
# =========================================================================
STRIKEOUT_EXTRA = [
    "Nasty slider — {batter} goes down swinging. K! {pitcher} is dealing.",
    "FROZEN! {batter} caught looking at a backdoor curve. Strikeout!",
    "Three up, three down in the dirt. {batter} whiffs. {pitcher} punches him out.",
    "Overmatched. {batter} swings through the high heat. Punchout!",
    "Change-up fools {batter} completely. Strike three, he's outta there!",
    "{pitcher} blows it past {batter}! Sat him right down.",
    "Filthy. Just filthy. {pitcher} buckles {batter} with the breaking ball. K!",
    "That fastball was UNHITTABLE! {batter} goes down on strikes.",
    "Paints the corner — strike three! {batter} can only walk away.",
    "98 on the outside corner! {batter} waves at it. Strikeout!",
    "Splitter drops off the table — {batter} chases it. Strike three!",
    "Called strike three on the inside edge. {batter} argues... but he's out.",
    "Incredible pitch! {pitcher} carves up {batter} with a cutter. K!",
    "Nothing but air on that swing. {batter} K's on three pitches.",
    "{pitcher} is LOCKED IN! Another strikeout — {batter} sits down.",
]


# =========================================================================
# EXPANDED SINGLE CALLS
# =========================================================================
SINGLE_EXTRA = [
    "Line drive into left! {batter} rips a single. {extra}",
    "Shoots one through the right side. {batter} with a base hit. {extra}",
    "Grounds one through the hole at short. {batter} aboard with a single. {extra}",
    "Softly into center field. {batter} drops one in for a single. {extra}",
    "Fights off a tough pitch... bloops it over short. {batter} with a single! {extra}",
    "Laces one into the gap — fielder cuts it off. {batter} with a single. {extra}",
    "Up the middle! {batter} pokes a single through. {extra}",
    "Chopper to the left side... not in time! Infield single for {batter}. {extra}",
    "Bounces one past the diving third baseman. {batter} singles! {extra}",
    "Smoked up the middle! {batter} tattoos a single. {extra}",
    "Flared into shallow right. {batter} finds a hole for a base hit. {extra}",
    "Opposite-field single for {batter}. Nice piece of hitting. {extra}",
]


# =========================================================================
# EXPANDED DOUBLE CALLS
# =========================================================================
DOUBLE_EXTRA = [
    "OFF THE WALL! {batter} doubles into the gap! {extra}",
    "Ripped down the left field line! {batter} with a stand-up double! {extra}",
    "Splits the outfielders! {batter} races into second with a double! {extra}",
    "Rockets one into the corner — {batter} pulls in with a double! {extra}",
    "One-hop off the wall in right-center! {batter} doubles! {extra}",
    "Gap shot! {batter} legs out a double. {extra}",
    "Drills one into the left-field corner — {batter} with an RBI double! {extra}",
    "Ground-rule double for {batter} — one hop into the stands! {extra}",
]


# =========================================================================
# EXPANDED OUT CALLS
# =========================================================================
OUT_EXTRA = [
    "Routine grounder to short — toss to first, that's an out.",
    "Pop-up to the infield. {batter} skies one and it's caught.",
    "Fly ball to center field. Camped under it — out.",
    "Chopper to third — fires to first in time. {batter} retired.",
    "Hard grounder to second — scooped and thrown — out!",
    "Line drive right at the shortstop! Snagged. {batter}'s out.",
    "Lazy fly ball to left. Easy play. One away.",
    "Grounds out 4-3. {batter} didn't get good wood on that one.",
    "Soft liner to second base. Gloved for the out.",
    "Hit sharply — but RIGHT AT the third baseman! Out.",
    "Tapper in front of the plate — catcher pounces. Out at first.",
    "Flies out to deep center. Nice catch on the warning track.",
    "Bouncer to first — unassisted. Quick out.",
    "Foul pop on the first-base side — first baseman makes the catch.",
]


# =========================================================================
# EXPANDED COLOR COMMENTARY
# =========================================================================
COLOR_COMMENTARY = [
    "The crowd does the wave as we head to a break.",
    "Beautiful evening for baseball. You couldn't script this better.",
    "The bullpen is getting active — manager keeping a close eye.",
    "Fan in the front row just snagged a foul ball! Great grab.",
    "You can feel the tension building here.",
    "The pitch clock is keeping things moving along nicely tonight.",
    "Let's check in on the other scores around the league...",
    "The home crowd is on their feet for every pitch now.",
    "What a game this is turning into. Edge-of-your-seat stuff.",
    "They're showing the replay on the big screen — what a play that was.",
    "Dugout camera shows the manager pacing. He's feeling it.",
    "The starting pitcher tips his cap as he heads to the dugout.",
    "Some shuffling in the batting order coming next inning.",
    "Hot dog vendor doing brisk business in the upper deck tonight.",
    "The shadows are creeping across the infield now. Tough for hitters.",
    "Mascot's out there on the dugout roof, keeping the crowd fired up.",
    "You can hear the organist playing between pitches. Classic ballpark stuff.",
    "Third base coach is doing some animated signaling over there.",
    "The trainer's been out a couple times tonight — hopefully nothing serious.",
    "Pitch count's climbing. Bullpen better be ready.",
    "Full moon over the stadium tonight. Great backdrop for baseball.",
    "Close-up shows the catcher setting up on the outside corner.",
    "This matchup is everything we hoped it would be.",
    "Don't go anywhere — this game is far from over.",
    "The wind is really swirling out there. Could play a factor.",
    "Ground crew did a fantastic job after that rain delay earlier.",
    "Interesting shift on here — four infielders on the right side.",
    "Runner takes a big lead off first... pitcher not paying attention.",
    "Bench coach whispering something to the skipper. Strategy time.",
    "The crowd breaks into a chant. Electrifying atmosphere.",
]


# =========================================================================
# EXPANDED GAME HEADLINES
# =========================================================================
GAME_HEADLINES = {
    'blowout_win': [
        "{winner} demolish {loser} in {score} rout",
        "{winner} run wild in lopsided {score} victory",
        "{winner} bury {loser} with {score} blowout",
        "{winner} flex their muscles in {score} drubbing of {loser}",
        "{winner} cruise past {loser}, {score}",
    ],
    'close_win': [
        "{winner} edge {loser} in nail-biter, {score}",
        "{winner} survive scare from {loser}, {score}",
        "{winner} hold on for tight {score} win over {loser}",
        "Down to the wire: {winner} slip past {loser}, {score}",
        "{winner} squeak by {loser} in {score} thriller",
    ],
    'shutout': [
        "{winner} blank {loser} in {score} shutout",
        "{winner} whitewash {loser}, {score}",
        "Pitching dominance: {winner} shut out {loser}, {score}",
        "{winner} toss a gem, blank {loser} {score}",
    ],
    'comeback': [
        "{winner} storm back to stun {loser}, {score}",
        "Incredible rally! {winner} come from behind to top {loser}, {score}",
        "{winner} refuse to quit, rally for {score} win over {loser}",
        "Never count them out — {winner} roar back to beat {loser}, {score}",
    ],
    'extras': [
        "{winner} outlast {loser} in extras, {score}",
        "Marathon game: {winner} prevail {score} in extra innings",
        "{winner} walk it off in extras against {loser}, {score}",
    ],
    'walkoff': [
        "WALK-OFF! {winner} stun {loser} with dramatic finish, {score}",
        "{winner} end it in style — walk-off {score} over {loser}",
        "Heartbreak for {loser} as {winner} walk off, {score}",
    ],
}


# =========================================================================
# EXPANDED DAILY NEWS HEADLINES
# =========================================================================
DAILY_HEADLINES = [
    "League buzz: Several teams exploring trade options before deadline",
    "Scouts converge on latest prospect showcases",
    "Injury updates: Multiple players nearing return",
    "Power surge continues across the league — home runs up 12%",
    "Pitching coach clinic sees record attendance this offseason",
    "Stadium renovations announced for three ballparks",
    "Analytics department hires spike across the league",
    "Minor league affiliates reporting strong prospect development",
    "Contract negotiations heating up for several pending free agents",
    "Umpire crew chief addresses consistency concerns",
    "League revenues continue upward trend — expansion rumors persist",
    "All-Star ballot voting opens next week",
    "Former players launching broadcasting careers",
    "Veteran leadership proving crucial for several contenders",
    "Young arms making their mark across both leagues",
    "Defensive metrics show dramatic improvement for surprising teams",
    "Closer competition heats up in several bullpens",
    "Speed game making a comeback — stolen bases up league-wide",
    "International scouting departments expanding operations",
    "Data analytics driving lineup construction changes",
]


def get_expanded_headline(category, **kwargs):
    """Get a random headline from expanded pool."""
    templates = GAME_HEADLINES.get(category, [])
    if templates:
        return random.choice(templates).format(**kwargs)
    return None
