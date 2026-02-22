# UBL — Universal Baseball League
## Deployment Guide

### Quick Start (Local)
```bash
pip install flask
python app.py
# Open http://localhost:5000
```

### Deploy to Render (Recommended — Free Tier)
1. Push all `.py` files + `requirements.txt` + `render.yaml` to a GitHub repo
2. Go to https://render.com → New → Web Service
3. Connect your GitHub repo
4. Render auto-detects `render.yaml` — includes persistent disk for the database
5. Click "Create Web Service"
6. Your UBL is live at `https://ubl-XXXX.onrender.com`

**Important:** Render's free tier spins down after inactivity. The first load after sleep takes ~30 seconds. Paid tier ($7/mo) stays always-on — needed for auto-sim to run continuously.

### Deploy to Railway
1. Push all files to GitHub
2. Go to https://railway.app → New Project → Deploy from GitHub
3. Railway detects the Dockerfile automatically
4. Add a volume mounted at `/data` for persistent database storage
5. Set env var: `UBL_DB_PATH=/data/ubl.db`
6. Deploy — you get a public URL

**Railway gives $5/mo free credit** — enough for always-on hosting.

### Deploy with Docker (Any VPS)
```bash
docker build -t ubl .
docker run -d -p 8080:8080 -v ubl-data:/data ubl
```

### Files Required for Deployment
```
app.py              # Main Flask application
auto_sim.py         # Background auto-sim engine
sim_engine.py       # Game simulation
stat_recorder.py    # Stats recording
models.py           # Database schema
league_setup.py     # League initialization
player_generator.py # Player creation
schedule_generator.py # Schedule creation
playoffs.py         # Playoff system
offseason.py        # Offseason processing
career_stats.py     # Career stats + awards
injuries.py         # Injury system
trades.py           # Trade engine
news_generator.py   # News generation
finance.py          # Salary/budget system
draft.py            # Draft system
requirements.txt    # Python dependencies
Dockerfile          # Container config
Procfile            # Process definition
render.yaml         # Render.com config
railway.json        # Railway config
```

### Auto-Sim Notes
- Auto-sim runs in a background thread — needs `workers=1` in gunicorn
- `--threads 8` allows concurrent game simulation
- Database is SQLite — works great for single-user/small-group use
- If deploying to Render free tier, auto-sim pauses when the service sleeps
- Railway or a VPS with always-on hosting is ideal for continuous auto-sim

### First Run
1. Open the app in your browser
2. Click "Admin" → the league auto-initializes
3. Click "Generate Schedule" on the Season page
4. Click "Start Auto-Sim" to begin the season
5. Watch live games on the Scoreboard page!
