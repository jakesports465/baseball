# UBL - Universal Baseball League
## Phase 1: Foundation & Data Model

### Quick Start
```bash
pip install flask
cd ubl
python3 app.py
# Open http://localhost:5000
```

The database (`ubl.db`) auto-creates on first run with:
- 2 leagues (Gold League, Silver League)
- 6 divisions (GL East/Central/West, SL East/Central/West)
- 30 teams with cities, ballparks, and colors
- 750 auto-generated players (25 per team)
- Season 2025 initialized with standings

### Project Structure
```
ubl/
├── app.py               # Flask app (all routes + templates)
├── models.py            # SQLite database schema + helpers
├── league_setup.py      # Team/division/season initialization
├── player_generator.py  # Roster generation + aging system
├── ubl.db               # Auto-created on first run
└── static/
    ├── logos/            # Drop team logo PNGs here (future)
    └── players/          # Drop player photo PNGs here (future)
```

### Pages
| Route | Description |
|-------|-------------|
| `/` | Dashboard - league overview, top teams, news feed |
| `/teams` | All 30 teams by division |
| `/team/<id>` | Team detail - roster with ratings (batters/pitchers tabs) |
| `/standings` | Division standings + overall rankings |
| `/players` | Full player database with position/team/stat filters |
| `/player/<id>` | Player detail - attributes, rating bars, bio |
| `/admin` | League admin - status, controls, reset options |

### API Endpoints
| Endpoint | Returns |
|----------|---------|
| `/api/teams` | All 30 teams with division/league info |
| `/api/roster/<team_id>` | Full 25-man roster for a team |
| `/api/player/<player_id>` | Single player with all attributes |

### Player Ratings (1-99 scale)
**Batters:** Contact, Power, Eye, Speed, Fielding, Arm
**Pitchers:** Velocity, Control, Movement, Stamina, Fielding, Arm
**Intangibles:** Overall, Potential, Durability, Clutch, Personality

### What's Next (Phase 2)
- 162-game schedule generator
- Game-by-game simulation with play-by-play
- Post-game stat recording
- Standings auto-update
- Season calendar with "today's games" view
