"""
Universal Baseball League - Simulation Platform
Phase 1: Foundation, Database, Roster Management
"""
from flask import Flask, render_template_string, jsonify, request, redirect, url_for
import os, json, random
from models import get_db, init_db, get_current_season, get_team_roster, get_standings
from models import compute_avg, compute_obp, compute_slg, compute_era, compute_whip, format_ip
from league_setup import setup_league, create_season, LEAGUE_STRUCTURE, TEAM_INFO
from player_generator import populate_league, age_players, generate_replacement_players
from schedule_generator import generate_schedule, get_days_games, get_next_unplayed_game
from stat_recorder import sim_and_record_game, sim_and_record_game_with_pbp
from playoffs import (determine_playoff_seeds, initialize_playoffs, get_playoff_bracket,
                      simulate_playoff_game, advance_playoff_round, get_current_active_series,
                      get_world_series_champion)
from trades import execute_trade, run_trade_deadline
from injuries import (process_injuries_for_game, recover_injuries, 
                      emergency_callup, generate_injury_news, compute_playoff_picture)
from news_generator import generate_daily_news, generate_end_of_season_awards
from offseason import run_full_offseason, get_free_agents
from finance import format_money, format_money_full, update_all_payrolls, calculate_team_payroll
from leaderboards import (get_season_batting_leaders, get_season_pitching_leaders,
                          get_alltime_season_batting, get_alltime_season_pitching,
                          get_career_batting_leaders, get_career_pitching_leaders,
                          get_all_single_season_records, get_team_season_records,
                          get_all_career_records, get_franchise_batting_records,
                          get_franchise_pitching_records,
                          BATTING_CATS_SHORT, PITCHING_CATS_SHORT)
from career_stats import (get_player_career_batting, get_player_career_pitching,
                          get_career_totals_batting, get_career_totals_pitching,
                          calculate_season_awards, process_hof_inductions,
                          get_hall_of_fame, get_season_awards, get_player_awards,
                          get_all_seasons_history, AWARD_NAMES)
import json

app = Flask(__name__)
app.secret_key = 'ubl-2025-secret'


# =========================================================================
# ERROR HANDLERS
# =========================================================================
@app.errorhandler(404)
def page_not_found(e):
    return render_template_string('''
    <!DOCTYPE html><html><head><title>404 — UBL</title>
    <style>body{background:#0d0d1a;color:#e0e0e0;font-family:'Barlow',sans-serif;display:flex;
    align-items:center;justify-content:center;height:100vh;margin:0;text-align:center;}
    h1{font-family:'Oswald',sans-serif;font-size:3rem;color:#d4a843;margin-bottom:0.5rem;}
    a{color:#d4a843;text-decoration:none;}</style></head>
    <body><div><h1>404</h1><p>That page doesn't exist in the UBL universe.</p>
    <p><a href="/">← Back to Home</a></p></div></body></html>
    '''), 404


@app.errorhandler(500)
def server_error(e):
    return render_template_string('''
    <!DOCTYPE html><html><head><title>Error — UBL</title>
    <style>body{background:#0d0d1a;color:#e0e0e0;font-family:'Barlow',sans-serif;display:flex;
    align-items:center;justify-content:center;height:100vh;margin:0;text-align:center;}
    h1{font-family:'Oswald',sans-serif;font-size:3rem;color:#cc4444;margin-bottom:0.5rem;}
    a{color:#d4a843;text-decoration:none;}</style></head>
    <body><div><h1>Error</h1><p>Something went wrong. The UBL engineers are on it.</p>
    <p><a href="/">← Back to Home</a></p></div></body></html>
    '''), 500


# =========================================================================
# STARTUP
# =========================================================================
def initialize():
    init_db()
    setup_league()
    populate_league()
    # Calculate initial payrolls
    conn = get_db()
    update_all_payrolls(conn)
    conn.close()
    create_season(2025)

# =========================================================================
# TEMPLATE
# =========================================================================
MAIN_TEMPLATE = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{ title }} | UBL</title>
<link href="https://fonts.googleapis.com/css2?family=Oswald:wght@300;400;500;600;700&family=Barlow:wght@300;400;500;600&family=Barlow+Condensed:wght@400;500;600;700&family=Source+Code+Pro:wght@400;500&display=swap" rel="stylesheet">
<style>
:root {
    --bg-primary: #07090a;
    --bg-secondary: #0d1117;
    --bg-card: #131920;
    --bg-card-hover: #1a222c;
    --bg-input: #1a222c;
    --border: #21262d;
    --border-light: #30363d;
    --text-primary: #e6edf3;
    --text-secondary: #8b949e;
    --text-muted: #6e7681;
    --gold: #d4a843;
    --gold-dim: #b8942f;
    --gold-bg: rgba(212,168,67,0.08);
    --silver: #58a6ff;
    --silver-dim: #4090e0;
    --silver-bg: rgba(88,166,255,0.08);
    --green: #3fb950;
    --red: #f85149;
    --orange: #d29922;
    --purple: #bc8cff;
    --accent: #d4a843;
}
* { margin:0; padding:0; box-sizing:border-box; }
body {
    background: var(--bg-primary);
    color: var(--text-primary);
    font-family: 'Barlow', sans-serif;
    min-height: 100vh;
}
a { color: var(--gold); text-decoration: none; }
a:hover { color: #e8c066; }

/* NAV */
nav {
    background: var(--bg-secondary);
    border-bottom: 1px solid var(--border);
    padding: 0 2rem;
    display: flex;
    align-items: center;
    height: 60px;
    position: sticky;
    top: 0;
    z-index: 100;
}
.nav-brand {
    font-family: 'Oswald', sans-serif;
    font-weight: 700;
    font-size: 1.3rem;
    color: var(--gold);
    letter-spacing: 2px;
    text-transform: uppercase;
    margin-right: 2.5rem;
}
.nav-brand span { color: var(--text-secondary); font-weight: 400; font-size: 0.75rem; display: block; letter-spacing: 1px; margin-top: -3px; }
.nav-links { display: flex; gap: 0.25rem; align-items: center; }
.nav-links a {
    font-family: 'Barlow Condensed', sans-serif;
    font-weight: 500;
    font-size: 0.95rem;
    color: var(--text-secondary);
    padding: 0.5rem 1rem;
    border-radius: 6px;
    text-transform: uppercase;
    letter-spacing: 1px;
    transition: all 0.2s;
}
.nav-links a:hover, .nav-links a.active { color: var(--text-primary); background: var(--bg-card); }
.nav-links a.active { border-bottom: 2px solid var(--gold); }
.nav-dropdown { position: relative; }
.nav-dropdown-btn {
    font-family: 'Barlow Condensed', sans-serif;
    font-weight: 500; font-size: 0.95rem;
    color: var(--text-secondary); padding: 0.5rem 1rem;
    border-radius: 6px; text-transform: uppercase;
    letter-spacing: 1px; cursor: pointer; border: none; background: none;
    transition: all 0.2s;
}
.nav-dropdown-btn:hover, .nav-dropdown.open .nav-dropdown-btn { color: var(--text-primary); background: var(--bg-card); }
.nav-dropdown-menu {
    display: none; position: absolute; top: 100%; left: 0; min-width: 180px;
    background: var(--bg-card); border: 1px solid var(--border);
    border-radius: 8px; padding: 0.5rem 0; z-index: 100; margin-top: 0.25rem;
    box-shadow: 0 8px 24px rgba(0,0,0,0.4);
}
.nav-dropdown.open .nav-dropdown-menu { display: block; }
.nav-dropdown-menu a {
    display: block; padding: 0.5rem 1.25rem; font-size: 0.9rem;
    border-radius: 0; letter-spacing: 0.5px;
}
.nav-dropdown-menu a:hover { background: rgba(212,168,67,0.1); }
.nav-season {
    margin-left: auto;
    font-family: 'Source Code Pro', monospace;
    color: var(--text-muted);
    font-size: 0.85rem;
}
.nav-season strong { color: var(--gold); }

/* LAYOUT */
.container { max-width: 1400px; margin: 0 auto; padding: 2rem; }
.page-header {
    margin-bottom: 2rem;
    padding-bottom: 1rem;
    border-bottom: 1px solid var(--border);
}
.page-header h1 {
    font-family: 'Oswald', sans-serif;
    font-weight: 600;
    font-size: 2rem;
    text-transform: uppercase;
    letter-spacing: 2px;
}
.page-header p { color: var(--text-secondary); margin-top: 0.25rem; }

/* CARDS */
.card {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 1.5rem;
    transition: all 0.2s;
}
.card:hover { border-color: var(--border-light); background: var(--bg-card-hover); }
.card-header {
    font-family: 'Oswald', sans-serif;
    font-weight: 500;
    font-size: 1.1rem;
    text-transform: uppercase;
    letter-spacing: 1px;
    color: var(--text-secondary);
    margin-bottom: 1rem;
    padding-bottom: 0.5rem;
    border-bottom: 1px solid var(--border);
}

/* GRID */
.grid-2 { display: grid; grid-template-columns: repeat(2, 1fr); gap: 1.5rem; }
.grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.5rem; }
.grid-5 { display: grid; grid-template-columns: repeat(5, 1fr); gap: 1rem; }
@media (max-width: 1024px) { .grid-3 { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 768px) { .grid-2, .grid-3 { grid-template-columns: 1fr; } .grid-5 { grid-template-columns: repeat(3, 1fr); } }

/* TABLES */
.stats-table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
.stats-table th {
    font-family: 'Barlow Condensed', sans-serif;
    font-weight: 600;
    text-transform: uppercase;
    font-size: 0.75rem;
    letter-spacing: 1px;
    color: var(--text-muted);
    text-align: left;
    padding: 0.6rem 0.8rem;
    border-bottom: 2px solid var(--border);
}
.stats-table td {
    padding: 0.6rem 0.8rem;
    border-bottom: 1px solid var(--border);
    font-family: 'Source Code Pro', monospace;
    font-size: 0.85rem;
}
.stats-table tr:hover { background: rgba(255,255,255,0.02); }
.stats-table .player-name {
    font-family: 'Barlow', sans-serif;
    font-weight: 500;
    color: var(--text-primary);
}

/* BADGES */
.badge {
    display: inline-block;
    padding: 0.15rem 0.6rem;
    border-radius: 4px;
    font-family: 'Barlow Condensed', sans-serif;
    font-weight: 600;
    font-size: 0.75rem;
    text-transform: uppercase;
    letter-spacing: 1px;
}
.badge-gl { background: var(--gold-bg); color: var(--gold); border: 1px solid rgba(212,168,67,0.3); }
.badge-sl { background: var(--silver-bg); color: var(--silver); border: 1px solid rgba(88,166,255,0.3); }
.badge-pos {
    background: rgba(255,255,255,0.05);
    color: var(--text-secondary);
    border: 1px solid var(--border);
    min-width: 32px;
    text-align: center;
}
.badge-pos.pitcher { color: var(--red); border-color: rgba(248,81,73,0.3); background: rgba(248,81,73,0.08); }
.badge-ovr {
    font-family: 'Source Code Pro', monospace;
    font-weight: 700;
    font-size: 0.85rem;
    padding: 0.2rem 0.5rem;
    border-radius: 4px;
}
.ovr-elite { color: #ffd700; background: rgba(255,215,0,0.15); }
.ovr-good { color: var(--green); background: rgba(63,185,80,0.15); }
.ovr-avg { color: var(--text-secondary); background: rgba(255,255,255,0.05); }
.ovr-below { color: var(--orange); background: rgba(210,153,34,0.15); }
.ovr-poor { color: var(--red); background: rgba(248,81,73,0.15); }

/* RATING BARS */
.rating-bar {
    width: 100%;
    height: 6px;
    background: var(--bg-primary);
    border-radius: 3px;
    overflow: hidden;
}
.rating-bar-fill {
    height: 100%;
    border-radius: 3px;
    transition: width 0.5s ease;
}

/* TEAM CARD */
.team-card {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 1.25rem;
    cursor: pointer;
    transition: all 0.2s;
    display: flex;
    align-items: center;
    gap: 1rem;
}
.team-card:hover {
    border-color: var(--gold);
    transform: translateY(-2px);
    box-shadow: 0 4px 20px rgba(0,0,0,0.3);
}
.team-logo-placeholder {
    width: 48px; height: 48px;
    border-radius: 8px;
    display: flex; align-items: center; justify-content: center;
    font-family: 'Oswald', sans-serif;
    font-weight: 700;
    font-size: 1rem;
    color: #fff;
    flex-shrink: 0;
}
.team-card-info h3 {
    font-family: 'Oswald', sans-serif;
    font-weight: 500;
    font-size: 1.1rem;
    text-transform: uppercase;
    letter-spacing: 1px;
}
.team-card-info .team-meta {
    font-size: 0.8rem;
    color: var(--text-secondary);
    margin-top: 0.15rem;
}

/* HERO */
.hero {
    background: linear-gradient(135deg, var(--bg-secondary) 0%, var(--bg-card) 100%);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 3rem;
    text-align: center;
    margin-bottom: 2rem;
}
.hero h1 {
    font-family: 'Oswald', sans-serif;
    font-weight: 700;
    font-size: 3rem;
    text-transform: uppercase;
    letter-spacing: 4px;
    color: var(--gold);
}
.hero p { color: var(--text-secondary); font-size: 1.1rem; margin-top: 0.5rem; }

/* DIVISION SECTION */
.division-section {
    margin-bottom: 2rem;
}
.division-title {
    font-family: 'Oswald', sans-serif;
    font-weight: 500;
    font-size: 1rem;
    text-transform: uppercase;
    letter-spacing: 2px;
    color: var(--text-muted);
    margin-bottom: 1rem;
    display: flex;
    align-items: center;
    gap: 0.75rem;
}
.division-title .dot {
    width: 8px; height: 8px;
    border-radius: 50%;
    display: inline-block;
}
.dot-gl { background: var(--gold); }
.dot-sl { background: var(--silver); }

/* BUTTONS */
.btn {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.6rem 1.2rem;
    border-radius: 6px;
    font-family: 'Barlow Condensed', sans-serif;
    font-weight: 600;
    font-size: 0.9rem;
    text-transform: uppercase;
    letter-spacing: 1px;
    border: 1px solid var(--border);
    background: var(--bg-card);
    color: var(--text-primary);
    cursor: pointer;
    transition: all 0.2s;
}
.btn:hover { background: var(--bg-card-hover); border-color: var(--border-light); }
.btn-gold { background: var(--gold); color: #000; border-color: var(--gold); }
.btn-gold:hover { background: #e8c066; }
.btn-sm { padding: 0.35rem 0.8rem; font-size: 0.8rem; }

/* PLAYER DETAIL */
.player-hero {
    display: flex;
    gap: 2rem;
    align-items: flex-start;
    margin-bottom: 2rem;
}
.player-photo-placeholder {
    width: 120px; height: 160px;
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 8px;
    display: flex; align-items: center; justify-content: center;
    color: var(--text-muted);
    font-size: 2.5rem;
    flex-shrink: 0;
}
.player-info h1 {
    font-family: 'Oswald', sans-serif;
    font-weight: 600;
    font-size: 2.2rem;
    text-transform: uppercase;
    letter-spacing: 2px;
}
.player-info .player-sub {
    color: var(--text-secondary);
    margin-top: 0.25rem;
}
.attr-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 0.75rem;
    margin-top: 1rem;
}
.attr-item {
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
}
.attr-label {
    font-family: 'Barlow Condensed', sans-serif;
    font-size: 0.7rem;
    text-transform: uppercase;
    letter-spacing: 1px;
    color: var(--text-muted);
}
.attr-value {
    font-family: 'Source Code Pro', monospace;
    font-weight: 700;
    font-size: 1.1rem;
}

/* TABS */
.tabs {
    display: flex;
    gap: 0.25rem;
    margin-bottom: 1.5rem;
    border-bottom: 1px solid var(--border);
    padding-bottom: 0;
}
.tab {
    padding: 0.6rem 1.2rem;
    font-family: 'Barlow Condensed', sans-serif;
    font-weight: 500;
    font-size: 0.9rem;
    text-transform: uppercase;
    letter-spacing: 1px;
    color: var(--text-muted);
    cursor: pointer;
    border-bottom: 2px solid transparent;
    transition: all 0.2s;
}
.tab:hover { color: var(--text-secondary); }
.tab.active { color: var(--gold); border-bottom-color: var(--gold); }

/* MISC */
.empty-state {
    text-align: center;
    padding: 3rem;
    color: var(--text-muted);
}
.empty-state .icon { font-size: 3rem; margin-bottom: 1rem; }
.flash { padding: 1rem; border-radius: 6px; margin-bottom: 1rem; font-size: 0.9rem; }
.flash-success { background: rgba(63,185,80,0.1); border: 1px solid rgba(63,185,80,0.3); color: var(--green); }
.flash-error { background: rgba(248,81,73,0.1); border: 1px solid rgba(248,81,73,0.3); color: var(--red); }
.record { font-family: 'Source Code Pro', monospace; }
.win-pct { color: var(--text-muted); }

/* News Ticker */
.ticker-wrap { width:100%; overflow:hidden; background:linear-gradient(90deg, var(--bg-secondary) 0%, #0f1318 50%, var(--bg-secondary) 100%); border-bottom:1px solid var(--border); height:30px; position:relative; }
.ticker-wrap::before { content:'\\26BE  UBL NEWS'; position:absolute; left:0; top:0; z-index:2; background:var(--gold); color:var(--bg-dark); font-family:'Oswald',sans-serif; font-size:0.65rem; font-weight:700; letter-spacing:1px; padding:0 12px; line-height:30px; }
.ticker { display:inline-flex; animation:tickerScroll var(--dur, 90s) linear infinite; white-space:nowrap; line-height:30px; padding-left:100px; }
.ticker:hover { animation-play-state:paused; cursor:default; }
.ticker-item { padding:0 2rem; font-size:0.78rem; color:var(--text-secondary); font-family:'Barlow',sans-serif; }
.ticker-sep { color:var(--border); padding:0 0.3rem; }
.t-milestone,.t-awards { color:#e0c068; }
.t-extension,.t-extension_buzz,.t-trade { color:var(--gold); }
.t-personal { color:#e8b4d8; }
.t-chemistry { color:#7ec8a0; }
.t-personality { color:#d4a86e; }
.t-minors { color:#8b9dc3; }
.t-promotion { color:var(--green); }
.t-streak,.t-hot_cold { color:#e8a060; }
.t-pennant { color:#ff6b6b; }
.t-retirement { color:#cc8888; }
.t-surprise,.t-draft { color:#c4a0e8; }
.t-signing,.t-roster { color:#88bbcc; }
.t-game,.t-performance { color:var(--text-primary); }
.t-offseason { color:var(--gold); }
.t-injury { color:#cc4444; }
@keyframes tickerScroll { 0%{transform:translateX(0)} 100%{transform:translateX(-50%)} }

/* Live PBP */
.pbp-live { max-height:70vh; overflow-y:auto; scroll-behavior:smooth; }
.pbp-play { padding:0.5rem 1rem; border-bottom:1px solid var(--border); font-size:0.88rem; opacity:0; transform:translateY(8px); transition:all 0.4s ease; }
.pbp-play.visible { opacity:1; transform:translateY(0); }
.pbp-play.inning { background:rgba(212,168,67,0.06); font-weight:700; color:var(--gold); font-family:'Oswald',sans-serif; letter-spacing:1px; text-align:center; }
.pbp-play.hr { color:var(--gold); font-weight:700; font-size:1.05rem; background:rgba(212,168,67,0.08); }
.pbp-play.walkoff { color:var(--green); font-weight:700; font-size:1.1rem; background:rgba(63,185,80,0.08); text-align:center; }
.pbp-play.score { color:var(--green); font-weight:500; }
.pbp-play.out { color:var(--text-muted); }
.pbp-play.strikeout { color:#cc6666; }
.pbp-play.pitch { color:var(--text-muted); font-size:0.8rem; padding-left:2.5rem; font-family:'Source Code Pro',monospace; border-bottom:none; padding-top:0.15rem; padding-bottom:0.15rem; }
.pbp-play.at-bat { color:var(--text-primary); font-weight:500; border-top:1px solid rgba(255,255,255,0.04); margin-top:0.2rem; padding-top:0.6rem; }
.pbp-play.commentary { color:var(--text-muted); font-style:italic; font-size:0.85rem; text-align:center; border-bottom:none; }
.pbp-play.steal { color:#88ccbb; font-weight:500; }
.pbp-play.caught { color:#cc8866; }
.pbp-play.pitching-change { color:var(--text-secondary); font-style:italic; background:rgba(255,255,255,0.02); }
.live-score { font-family:'Source Code Pro',monospace; font-size:2.5rem; font-weight:700; transition:all 0.3s ease; }
.live-score.flash { animation:scoreFlash 0.6s ease; }
@keyframes scoreFlash { 0%{color:var(--gold);transform:scale(1.2)} 100%{color:var(--text-primary);transform:scale(1)} }
</style>
</head>
<body>
<nav>
    <a href="/" class="nav-brand">UBL<span>Universal Baseball League</span></a>
    <div class="nav-links">
        <a href="/" class="{{ 'active' if page == 'dashboard' }}">Dashboard</a>
        <a href="/season" class="{{ 'active' if page == 'season' }}">Season</a>
        <a href="/scoreboard" class="{{ 'active' if page == 'scoreboard' }}" style="position:relative;">Scoreboard<span id="nav-live-dot" style="display:none;position:absolute;top:4px;right:-2px;width:6px;height:6px;border-radius:50%;background:var(--green);animation:pulse 1.5s infinite;"></span></a>
        <a href="/playoffs" class="{{ 'active' if page == 'playoffs' }}">Playoffs</a>
        <a href="/draft" class="{{ 'active' if page == 'draft' }}">Draft</a>
        <div class="nav-dropdown" onclick="this.classList.toggle('open')">
            <button class="nav-dropdown-btn {{ 'active' if page in ['teams','standings','players','leaders','free_agents'] }}">League &#9662;</button>
            <div class="nav-dropdown-menu">
                <a href="/teams" class="{{ 'active' if page == 'teams' }}">Teams</a>
                <a href="/standings" class="{{ 'active' if page == 'standings' }}">Standings</a>
                <a href="/playoff-picture" class="{{ 'active' if page == 'playoff-picture' }}">Playoff Picture</a>
                <a href="/players" class="{{ 'active' if page == 'players' }}">Players</a>
                <a href="/leaders" class="{{ 'active' if page == 'leaders' }}">Stat Leaders</a>
                <a href="/free-agents" class="{{ 'active' if page == 'free_agents' }}">Free Agents</a>
            </div>
        </div>
        <div class="nav-dropdown" onclick="this.classList.toggle('open')">
            <button class="nav-dropdown-btn {{ 'active' if page in ['awards','hof','history','records','transactions','retired'] }}">Records &#9662;</button>
            <div class="nav-dropdown-menu">
                <a href="/records" class="{{ 'active' if page == 'records' }}">Record Book</a>
                <a href="/awards" class="{{ 'active' if page == 'awards' }}">Awards</a>
                <a href="/hall-of-fame" class="{{ 'active' if page == 'hof' }}">Hall of Fame</a>
                <a href="/retired" class="{{ 'active' if page == 'retired' }}">Retired Players</a>
                <a href="/history" class="{{ 'active' if page == 'history' }}">League History</a>
                <a href="/transactions" class="{{ 'active' if page == 'transactions' }}">Transactions</a>
            </div>
        </div>
        <a href="/admin" class="{{ 'active' if page == 'admin' }}">Admin</a>
    </div>
    <div class="nav-season">Season: <strong>{{ season_year }}</strong> | Phase: {{ season_phase }}</div>
</nav>
{% if ticker_items %}
<div class="ticker-wrap">
    <div class="ticker" style="--dur:{{ [ticker_items|length * 5, 30]|max }}s">
        {% for n in ticker_items %}
        <span class="ticker-item t-{{ n.category }}">{{ n.headline }}</span><span class="ticker-sep">&#9830;</span>
        {% endfor %}
        {% for n in ticker_items %}
        <span class="ticker-item t-{{ n.category }}">{{ n.headline }}</span><span class="ticker-sep">&#9830;</span>
        {% endfor %}
    </div>
</div>
{% endif %}
<!-- Global Live Scoreboard Bar -->
<div id="global-scoreboard" style="display:none; background:var(--bg-dark); border-bottom:1px solid var(--border); overflow-x:auto; white-space:nowrap;">
    <div id="sb-games" style="display:flex; min-height:52px;"></div>
</div>
<style>
.sb-cell{display:inline-flex;flex-direction:column;padding:6px 14px;border-right:1px solid var(--border);min-width:150px;cursor:pointer;transition:background .15s;position:relative;gap:1px}
.sb-cell:hover{background:rgba(212,168,67,.08)}
.sb-row{display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:.78rem;font-family:'Barlow Condensed',sans-serif}
.sb-row .sb-abbr{min-width:32px;font-weight:600;letter-spacing:.5px}
.sb-row .sb-score{font-family:'Source Code Pro',monospace;font-weight:700;font-size:.85rem;min-width:18px;text-align:right}
.sb-inn{position:absolute;top:3px;right:6px;font-size:.55rem;font-family:'Source Code Pro',monospace;color:var(--text-muted);line-height:1}
.sb-live{color:var(--green);animation:pulse 1.5s infinite}
.sb-final .sb-inn{color:var(--text-muted)}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.4}}
</style>
<script>
function refreshScoreboard(){
    fetch('/api/live-games').then(r=>r.json()).then(games=>{
        const sb=document.getElementById('global-scoreboard');
        const c=document.getElementById('sb-games');
        if(!games.length){sb.style.display='none';return}
        sb.style.display='';
        c.innerHTML=games.map(g=>{
            const arrow=g.half==='top'?'▲':'▼';
            const inn=g.status==='final'?'F':arrow+g.inning;
            const cls=g.status==='final'?'sb-cell sb-final':'sb-cell';
            const liveD=g.status==='live'?'sb-live':'';
            const winA=g.away_score>g.home_score?'color:var(--text-primary);':'color:var(--text-muted);';
            const winH=g.home_score>g.away_score?'color:var(--text-primary);':'color:var(--text-muted);';
            return `<div class="${cls}" onclick="window.location='/scoreboard'">
                <div class="sb-inn"><span class="${liveD}">${inn}</span></div>
                <div class="sb-row" style="${winA}"><span class="sb-abbr">${g.away_abbr||g.away_name.substring(0,3).toUpperCase()}</span><span class="sb-score">${g.away_score}</span></div>
                <div class="sb-row" style="${winH}"><span class="sb-abbr">${g.home_abbr||g.home_name.substring(0,3).toUpperCase()}</span><span class="sb-score">${g.home_score}</span></div>
            </div>`;
        }).join('');
    }).catch(()=>{});
}
setInterval(refreshScoreboard,4000);
refreshScoreboard();
</script>
<div class="container">
{% block content %}{% endblock %}
</div>
<script>
document.addEventListener('click',function(e){if(!e.target.closest('.nav-dropdown')){document.querySelectorAll('.nav-dropdown.open').forEach(d=>d.classList.remove('open'))}});
// Nav live dot
setInterval(()=>{fetch('/api/live-games').then(r=>r.json()).then(g=>{const d=document.getElementById('nav-live-dot');if(d)d.style.display=g.length?'':'none'}).catch(()=>{})},5000);
</script>
</body>
</html>'''

# =========================================================================
# CONTEXT PROCESSOR
# =========================================================================
@app.context_processor
def inject_globals():
    conn = get_db()
    season = get_current_season(conn)
    
    # Ticker headlines (latest non-recap news)
    ticker_items = []
    if season:
        ticker_items = conn.execute('''
            SELECT headline, category FROM news
            WHERE season_id = ? AND category != 'game_recap'
            ORDER BY id DESC LIMIT 20
        ''', (season['id'],)).fetchall()
    
    conn.close()
    return {
        'season_year': season['year'] if season else 2025,
        'season_phase': season['phase'] if season else 'preseason',
        'ticker_items': ticker_items,
    }

# =========================================================================
# ROUTES
# =========================================================================

@app.route('/')
def dashboard():
    conn = get_db()
    season = get_current_season(conn)
    
    # Get standings grouped by division
    standings = []
    if season:
        standings = get_standings(conn, season['id'])
    
    # Get team count and player count
    team_count = conn.execute('SELECT COUNT(*) FROM teams').fetchone()[0]
    player_count = conn.execute('SELECT COUNT(*) FROM players WHERE is_active=1 AND is_retired=0').fetchone()[0]
    
    # Get top teams by league
    gl_top = conn.execute('''
        SELECT s.wins, s.losses, t.name, t.abbreviation, t.primary_color
        FROM standings s
        JOIN teams t ON s.team_id = t.id
        JOIN divisions d ON t.division_id = d.id
        JOIN leagues l ON d.league_id = l.id
        WHERE s.season_id = ? AND l.abbreviation = 'GL'
        ORDER BY s.wins DESC, s.losses ASC LIMIT 5
    ''', (season['id'],)).fetchall() if season else []
    
    sl_top = conn.execute('''
        SELECT s.wins, s.losses, t.name, t.abbreviation, t.primary_color
        FROM standings s
        JOIN teams t ON s.team_id = t.id
        JOIN divisions d ON t.division_id = d.id
        JOIN leagues l ON d.league_id = l.id
        WHERE s.season_id = ? AND l.abbreviation = 'SL'
        ORDER BY s.wins DESC, s.losses ASC LIMIT 5
    ''', (season['id'],)).fetchall() if season else []
    
    # Recent news (non-game-recap for variety)
    news = conn.execute(
        'SELECT * FROM news WHERE season_id = ? ORDER BY id DESC LIMIT 15',
        (season['id'],)
    ).fetchall() if season else []
    
    # Quick stat leaders
    hr_leader = None
    avg_leader = None
    era_leader = None
    if season:
        hr_leader = conn.execute('''
            SELECT p.first_name, p.last_name, t.abbreviation, b.home_runs, p.id as pid
            FROM batting_stats b JOIN players p ON b.player_id=p.id JOIN teams t ON b.team_id=t.id
            WHERE b.season_id=? AND b.at_bats > 50 ORDER BY b.home_runs DESC LIMIT 1
        ''', (season['id'],)).fetchone()
        
        avg_leader = conn.execute('''
            SELECT p.first_name, p.last_name, t.abbreviation, b.hits, b.at_bats, p.id as pid
            FROM batting_stats b JOIN players p ON b.player_id=p.id JOIN teams t ON b.team_id=t.id
            WHERE b.season_id=? AND b.at_bats >= 100
            ORDER BY CAST(b.hits AS FLOAT)/b.at_bats DESC LIMIT 1
        ''', (season['id'],)).fetchone()
        
        era_leader = conn.execute('''
            SELECT p.first_name, p.last_name, t.abbreviation, ps.earned_runs, ps.innings_pitched_outs,
                   ps.wins, ps.losses, p.id as pid
            FROM pitching_stats ps JOIN players p ON ps.player_id=p.id JOIN teams t ON ps.team_id=t.id
            WHERE ps.season_id=? AND ps.innings_pitched_outs >= 50
            ORDER BY (ps.earned_runs*27.0)/ps.innings_pitched_outs ASC LIMIT 1
        ''', (season['id'],)).fetchone()
    
    # Awards
    awards = conn.execute(
        'SELECT * FROM awards WHERE season_id=?', (season['id'],)
    ).fetchall() if season else []
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}',
        DASHBOARD_CONTENT
    ), page='dashboard', title='Dashboard',
       team_count=team_count, player_count=player_count,
       gl_top=gl_top, sl_top=sl_top, news=news, season=season,
       hr_leader=hr_leader, avg_leader=avg_leader, era_leader=era_leader, awards=awards)


DASHBOARD_CONTENT = '''
<div class="hero">
    <h1>Universal Baseball League</h1>
    <p>{{ team_count }} Teams &bull; {{ player_count }} Active Players &bull; Season {{ season_year }}</p>
</div>

{% if hr_leader or avg_leader or era_leader %}
<div style="display:flex; gap:1rem; margin-bottom:1.5rem; flex-wrap:wrap; justify-content:center;">
    {% if hr_leader %}
    <div style="background:var(--bg-card); border:1px solid var(--border); border-radius:8px; padding:0.75rem 1.25rem; text-align:center; min-width:180px;">
        <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase; letter-spacing:1px;">HR Leader</div>
        <div style="font-family:'Oswald',sans-serif; color:var(--gold); font-size:1.5rem;">{{ hr_leader.home_runs }}</div>
        <a href="/player/{{ hr_leader.pid }}" class="player-name" style="font-size:0.85rem;">{{ hr_leader.first_name[0] }}. {{ hr_leader.last_name }}</a>
        <span style="color:var(--text-muted); font-size:0.75rem;"> {{ hr_leader.abbreviation }}</span>
    </div>
    {% endif %}
    {% if avg_leader %}
    <div style="background:var(--bg-card); border:1px solid var(--border); border-radius:8px; padding:0.75rem 1.25rem; text-align:center; min-width:180px;">
        <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase; letter-spacing:1px;">AVG Leader</div>
        <div style="font-family:'Oswald',sans-serif; color:var(--gold); font-size:1.5rem;">.{{ '%03d' | format((avg_leader.hits / avg_leader.at_bats * 1000)|int) }}</div>
        <a href="/player/{{ avg_leader.pid }}" class="player-name" style="font-size:0.85rem;">{{ avg_leader.first_name[0] }}. {{ avg_leader.last_name }}</a>
        <span style="color:var(--text-muted); font-size:0.75rem;"> {{ avg_leader.abbreviation }}</span>
    </div>
    {% endif %}
    {% if era_leader %}
    <div style="background:var(--bg-card); border:1px solid var(--border); border-radius:8px; padding:0.75rem 1.25rem; text-align:center; min-width:180px;">
        <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase; letter-spacing:1px;">ERA Leader</div>
        <div style="font-family:'Oswald',sans-serif; color:var(--gold); font-size:1.5rem;">{{ '%.2f' | format(era_leader.earned_runs * 9 / (era_leader.innings_pitched_outs / 3) if era_leader.innings_pitched_outs > 0 else 0) }}</div>
        <a href="/player/{{ era_leader.pid }}" class="player-name" style="font-size:0.85rem;">{{ era_leader.first_name[0] }}. {{ era_leader.last_name }}</a>
        <span style="color:var(--text-muted); font-size:0.75rem;"> {{ era_leader.abbreviation }} ({{ era_leader.wins }}-{{ era_leader.losses }})</span>
    </div>
    {% endif %}
</div>
{% endif %}

<div class="grid-3">
    <div class="card">
        <div class="card-header" style="color:var(--gold);">&#9733; Gold League Leaders</div>
        {% if gl_top %}
        <table class="stats-table">
            <tr><th>Team</th><th>W</th><th>L</th><th>PCT</th></tr>
            {% for t in gl_top %}
            <tr>
                <td><span class="player-name">{{ t.name }}</span></td>
                <td>{{ t.wins }}</td>
                <td>{{ t.losses }}</td>
                <td class="win-pct">{{ "%.3f"|format(t.wins / (t.wins + t.losses)) if (t.wins + t.losses) > 0 else ".000" }}</td>
            </tr>
            {% endfor %}
        </table>
        {% else %}
        <div class="empty-state">Season not started</div>
        {% endif %}
    </div>
    
    <div class="card">
        <div class="card-header" style="color:var(--silver);">&#9733; Silver League Leaders</div>
        {% if sl_top %}
        <table class="stats-table">
            <tr><th>Team</th><th>W</th><th>L</th><th>PCT</th></tr>
            {% for t in sl_top %}
            <tr>
                <td><span class="player-name">{{ t.name }}</span></td>
                <td>{{ t.wins }}</td>
                <td>{{ t.losses }}</td>
                <td class="win-pct">{{ "%.3f"|format(t.wins / (t.wins + t.losses)) if (t.wins + t.losses) > 0 else ".000" }}</td>
            </tr>
            {% endfor %}
        </table>
        {% else %}
        <div class="empty-state">Season not started</div>
        {% endif %}
    </div>
    
    <div class="card">
        <div class="card-header">&#128240; League News</div>
        {% if news %}
            {% for n in news[:15] %}
            <div style="padding:0.5rem 0; border-bottom:1px solid var(--border);">
                <div style="font-weight:500; font-size:0.9rem;
                    {% if n.category in ('trade','awards','extension','extension_buzz','offseason') %}color:var(--gold);
                    {% elif n.category == 'milestone' %}color:#e0c068;
                    {% elif n.category in ('game','pennant','performance') %}color:var(--text-primary);
                    {% elif n.category == 'minors' %}color:#8b9dc3;
                    {% elif n.category == 'retirement' %}color:#cc8888;
                    {% elif n.category == 'promotion' %}color:var(--green);
                    {% elif n.category in ('signing','roster') %}color:#88bbcc;
                    {% elif n.category == 'draft' %}color:#c4a0e8;
                    {% elif n.category in ('streak','hot_cold') %}color:#e8a060;
                    {% elif n.category == 'surprise' %}color:#c4a0e8;
                    {% elif n.category == 'injury' %}color:var(--red);
                    {% elif n.category == 'wrapup' %}color:var(--text-secondary);
                    {% elif n.category == 'personal' %}color:#e8b4d8;
                    {% elif n.category == 'chemistry' %}color:#7ec8a0;
                    {% elif n.category == 'personality' %}color:#d4a86e;
                    {% else %}color:var(--text-secondary);{% endif %}">
                    {% if n.category == 'milestone' %}&#127942;
                    {% elif n.category in ('game','game_recap') %}&#9918;
                    {% elif n.category == 'performance' %}&#11088;
                    {% elif n.category == 'trade' %}&#128260;
                    {% elif n.category == 'signing' %}&#9999;
                    {% elif n.category in ('extension','extension_buzz') %}&#128588;
                    {% elif n.category == 'draft' %}&#127891;
                    {% elif n.category == 'minors' %}&#127919;
                    {% elif n.category == 'promotion' %}&#128640;
                    {% elif n.category == 'retirement' %}&#128075;
                    {% elif n.category == 'roster' %}&#128203;
                    {% elif n.category == 'streak' %}&#128293;
                    {% elif n.category == 'hot_cold' %}&#127777;
                    {% elif n.category == 'pennant' %}&#127941;
                    {% elif n.category == 'awards' %}&#127942;
                    {% elif n.category == 'rankings' %}&#128202;
                    {% elif n.category == 'surprise' %}&#128562;
                    {% elif n.category == 'wrapup' %}&#128240;
                    {% elif n.category == 'offseason' %}&#128197;
                    {% elif n.category == 'injury' %}&#129657;
                    {% elif n.category == 'personal' %}&#128151;
                    {% elif n.category == 'chemistry' %}&#129309;
                    {% elif n.category == 'personality' %}&#127917;
                    {% endif %}
                    {{ n.headline }}
                </div>
                <div style="font-size:0.7rem; color:var(--text-muted);">
                    <span style="text-transform:uppercase; letter-spacing:0.5px;
                        {% if n.category == 'extension' %}color:var(--gold);
                        {% elif n.category == 'minors' %}color:#8b9dc3;
                        {% elif n.category == 'promotion' %}color:var(--green);
                        {% elif n.category == 'injury' %}color:var(--red);
                        {% elif n.category == 'personal' %}color:#e8b4d8;
                        {% elif n.category == 'chemistry' %}color:#7ec8a0;
                        {% elif n.category == 'personality' %}color:#d4a86e;
                        {% endif %}">
                        {{ n.category|replace('_',' ')|title }}
                    </span>
                    {% if n.game_day and n.game_day < 999 %} &bull; Day {{ n.game_day }}{% endif %}
                </div>
            </div>
            {% endfor %}
        {% else %}
        <div class="empty-state">
            <div class="icon">&#9918;</div>
            <p>No news yet. Start simulating games!</p>
        </div>
        {% endif %}
    </div>
</div>

<div style="margin-top:2rem; text-align:center;">
    <a href="/season" class="btn btn-gold">&#9654; Season Central</a>
    <a href="/leaders" class="btn" style="margin-left:0.5rem;">Stat Leaders</a>
    <a href="/standings" class="btn" style="margin-left:0.5rem;">Standings</a>
    <a href="/transactions" class="btn" style="margin-left:0.5rem;">Transactions</a>
</div>
'''


# =========================================================================
# TEAMS
# =========================================================================
@app.route('/teams')
def teams_list():
    conn = get_db()
    season = get_current_season(conn)
    
    # Get all teams with division/league info
    teams = conn.execute('''
        SELECT t.*, d.name as division_name, l.name as league_name, l.abbreviation as league_abbr,
               s.wins, s.losses
        FROM teams t
        JOIN divisions d ON t.division_id = d.id
        JOIN leagues l ON d.league_id = l.id
        LEFT JOIN standings s ON s.team_id = t.id AND s.season_id = ?
        ORDER BY l.id, d.id, t.name
    ''', (season['id'] if season else 0,)).fetchall()
    
    # Group by division
    divisions = {}
    for t in teams:
        div = t['division_name']
        if div not in divisions:
            divisions[div] = {'league': t['league_abbr'], 'teams': []}
        divisions[div]['teams'].append(t)
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}',
        TEAMS_CONTENT
    ), page='teams', title='Teams', divisions=divisions)


TEAMS_CONTENT = '''
<div class="page-header">
    <h1>All Teams</h1>
    <p>30 teams across 6 divisions</p>
</div>

{% for div_name, div_data in divisions.items() %}
<div class="division-section">
    <div class="division-title">
        <span class="dot {{ 'dot-gl' if div_data.league == 'GL' else 'dot-sl' }}"></span>
        {{ div_name }}
        <span class="badge {{ 'badge-gl' if div_data.league == 'GL' else 'badge-sl' }}">{{ div_data.league }}</span>
    </div>
    <div class="grid-5">
        {% for t in div_data.teams %}
        <a href="/team/{{ t.id }}" style="text-decoration:none; color:inherit;">
            <div class="team-card">
                <div class="team-logo-placeholder" style="background:{{ t.primary_color }};">
                    {{ t.abbreviation }}
                </div>
                <div class="team-card-info">
                    <h3>{{ t.name }}</h3>
                    <div class="team-meta">
                        {{ t.city }}
                        {% if t.wins is not none %}
                        &bull; <span class="record">{{ t.wins }}-{{ t.losses }}</span>
                        {% endif %}
                    </div>
                </div>
            </div>
        </a>
        {% endfor %}
    </div>
</div>
{% endfor %}
'''


# =========================================================================
# TEAM DETAIL
# =========================================================================
@app.route('/team/<int:team_id>')
def team_detail(team_id):
    from draft import get_team_dev_pool
    conn = get_db()
    season = get_current_season(conn)
    
    team = conn.execute('''
        SELECT t.*, d.name as division_name, l.name as league_name, l.abbreviation as league_abbr
        FROM teams t
        JOIN divisions d ON t.division_id = d.id
        JOIN leagues l ON d.league_id = l.id
        WHERE t.id = ?
    ''', (team_id,)).fetchone()
    
    if not team:
        conn.close()
        return "Team not found", 404
    
    standing = None
    team_bat_leaders = {}
    team_pit_leaders = {}
    if season:
        standing = conn.execute(
            'SELECT * FROM standings WHERE season_id = ? AND team_id = ?',
            (season['id'], team_id)
        ).fetchone()
        team_bat_leaders = get_season_batting_leaders(conn, season['id'], cats=BATTING_CATS_SHORT, limit=5, team_id=team_id)
        team_pit_leaders = get_season_pitching_leaders(conn, season['id'], cats=PITCHING_CATS_SHORT, limit=5, team_id=team_id)
    
    roster = get_team_roster(conn, team_id)
    batters = [p for p in roster if p['position'] not in ('SP', 'RP', 'CL')]
    pitchers = [p for p in roster if p['position'] in ('SP', 'RP', 'CL')]
    pos_order = {'C':0,'1B':1,'2B':2,'SS':3,'3B':4,'LF':5,'CF':6,'RF':7,'DH':8}
    batters.sort(key=lambda p: (pos_order.get(p['position'], 99), -p['overall']))
    pitchers.sort(key=lambda p: ({'SP':0,'RP':1,'CL':2}.get(p['position'],3), -p['overall']))
    
    dev_pool = get_team_dev_pool(conn, team_id)
    
    # Compute team chemistry from roster personalities
    from sim_engine import compute_team_chemistry
    roster_dicts = [dict(p) for p in roster]
    team_chemistry = compute_team_chemistry(roster_dicts)
    # Count personalities for display
    pers_counts = {}
    for p in roster:
        pers = p['personality'] or 'normal'
        pers_counts[pers] = pers_counts.get(pers, 0) + 1
    
    # Injured players
    injured_players = conn.execute('''
        SELECT * FROM players WHERE team_id = ? AND roster_status = 'injured' 
        AND is_active = 1 AND is_retired = 0
        ORDER BY injury_days DESC
    ''', (team_id,)).fetchall()
    
    # All seasons this team has stats for
    all_seasons = conn.execute('''
        SELECT DISTINCT s.id, s.year FROM seasons s
        JOIN batting_stats b ON b.season_id = s.id AND b.team_id = ? AND b.games > 0
        ORDER BY s.year DESC
    ''', (team_id,)).fetchall()
    
    # Championship history
    ws_titles = conn.execute('''
        SELECT a.season_id, s.year FROM awards a JOIN seasons s ON a.season_id = s.id
        WHERE a.team_id = ? AND a.award_type = 'world_series_champion' ORDER BY s.year DESC
    ''', (team_id,)).fetchall()
    league_titles = conn.execute('''
        SELECT a.season_id, s.year FROM awards a JOIN seasons s ON a.season_id = s.id
        WHERE a.team_id = ? AND a.award_type = 'league_champion' ORDER BY s.year DESC
    ''', (team_id,)).fetchall()
    div_titles = conn.execute('''
        SELECT a.season_id, s.year FROM awards a JOIN seasons s ON a.season_id = s.id
        WHERE a.team_id = ? AND a.award_type = 'division_champion' ORDER BY s.year DESC
    ''', (team_id,)).fetchall()
    
    sel_year = request.args.get('syear', type=int)
    season_leaders_bat = {}
    season_leaders_pit = {}
    if sel_year:
        ss = conn.execute('SELECT * FROM seasons WHERE year = ?', (sel_year,)).fetchone()
        if ss:
            season_leaders_bat = get_season_batting_leaders(conn, ss['id'], cats=BATTING_CATS_SHORT, limit=5, team_id=team_id)
            season_leaders_pit = get_season_pitching_leaders(conn, ss['id'], cats=PITCHING_CATS_SHORT, limit=5, team_id=team_id)
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}',
        TEAM_DETAIL_CONTENT
    ), page='teams', title=team['name'],
       team=team, standing=standing, batters=batters, pitchers=pitchers,
       season=season, ovr_class=ovr_class_filter,
       team_bat_leaders=team_bat_leaders, team_pit_leaders=team_pit_leaders,
       format_ip=format_ip, dev_pool=dev_pool,
       all_seasons=all_seasons, sel_year=sel_year,
       season_leaders_bat=season_leaders_bat, season_leaders_pit=season_leaders_pit,
       format_money=format_money, injured_players=injured_players,
       team_chemistry=team_chemistry, pers_counts=pers_counts,
       ws_titles=ws_titles, league_titles=league_titles, div_titles=div_titles)


def ovr_class_filter(ovr):
    if ovr >= 80: return 'ovr-elite'
    if ovr >= 65: return 'ovr-good'
    if ovr >= 50: return 'ovr-avg'
    if ovr >= 40: return 'ovr-below'
    return 'ovr-poor'


TEAM_DETAIL_CONTENT = '''
<div style="display:flex; align-items:center; gap:1.5rem; margin-bottom:2rem;">
    <div class="team-logo-placeholder" style="background:{{ team.primary_color }}; width:80px; height:80px; font-size:1.5rem; border-radius:12px;">
        {{ team.abbreviation }}
    </div>
    <div>
        <h1 style="font-family:'Oswald',sans-serif; font-weight:700; font-size:2.5rem; text-transform:uppercase; letter-spacing:3px;">
            {{ team.name }}
        </h1>
        <div style="color:var(--text-secondary); display:flex; gap:1rem; align-items:center; margin-top:0.25rem;">
            <span class="badge {{ 'badge-gl' if team.league_abbr == 'GL' else 'badge-sl' }}">{{ team.league_name }}</span>
            <span>{{ team.division_name }}</span>
            <span>&bull; {{ team.city }}</span>
            <span>&bull; {{ team.ballpark }}</span>
            <span>&bull; <a href="/schedule/{{ team.id }}" style="color:var(--accent); font-size:0.85rem;">Full Schedule &rarr;</a></span>
        </div>
        {% if standing %}
        <div style="margin-top:0.75rem; font-family:'Source Code Pro',monospace; font-size:1.5rem;">
            <span style="color:var(--green);">{{ standing.wins }}W</span>
            <span style="color:var(--text-muted);"> - </span>
            <span style="color:var(--red);">{{ standing.losses }}L</span>
            {% if (standing.wins + standing.losses) > 0 %}
            <span style="color:var(--text-muted); font-size:1rem; margin-left:0.5rem;">
                ({{ "%.3f"|format(standing.wins / (standing.wins + standing.losses)) }})
            </span>
            {% endif %}
        </div>
        {% endif %}
        <!-- Budget / Payroll -->
        {% if team.budget %}
        <div style="margin-top:0.5rem; font-size:0.85rem; color:var(--text-secondary);">
            {% set pct = (team.payroll / team.budget * 100) if team.budget > 0 else 0 %}
            <span>Payroll: <b style="color:{{ 'var(--red)' if pct > 95 else 'var(--gold)' if pct > 80 else 'var(--green)' }};">{{ format_money(team.payroll or 0) }}</b></span>
            <span style="color:var(--text-muted);"> / </span>
            <span>Budget: <b>{{ format_money(team.budget) }}</b></span>
            <span style="color:var(--text-muted); margin-left:0.5rem;">({{ "%.0f"|format(pct) }}%)</span>
            <div style="background:var(--bg-dark); border-radius:3px; height:6px; width:200px; margin-top:0.3rem; overflow:hidden;">
                <div style="height:100%; width:{{ [pct, 100]|min }}%; border-radius:3px;
                    background:{{ 'var(--red)' if pct > 95 else 'var(--gold)' if pct > 80 else 'var(--green)' }};"></div>
            </div>
        </div>
        {% endif %}
    </div>
</div>

<!-- Championship Banner -->
{% if ws_titles or league_titles or div_titles %}
<div class="card" style="padding:0.75rem 1rem; margin-bottom:1rem; border:1px solid rgba(212,168,67,0.2); background:rgba(212,168,67,0.03);">
    <div style="display:flex; flex-wrap:wrap; gap:1.5rem; align-items:center;">
        {% if ws_titles %}
        <div>
            <span style="font-size:1.2rem;">&#127942;</span>
            <span style="font-family:'Oswald',sans-serif; color:var(--gold); font-size:1.1rem; font-weight:600;">{{ ws_titles|length }}&times; World Series</span>
            <span style="font-size:0.75rem; color:var(--text-muted); margin-left:0.25rem;">({{ ws_titles|map(attribute='year')|join(', ') }})</span>
        </div>
        {% endif %}
        {% if league_titles %}
        <div>
            <span style="font-size:1rem;">&#127941;</span>
            <span style="font-family:'Oswald',sans-serif; color:var(--text-secondary); font-size:0.95rem;">{{ league_titles|length }}&times; Pennant</span>
            <span style="font-size:0.7rem; color:var(--text-muted); margin-left:0.25rem;">({{ league_titles|map(attribute='year')|join(', ') }})</span>
        </div>
        {% endif %}
        {% if div_titles %}
        <div>
            <span style="font-size:0.9rem;">&#128200;</span>
            <span style="font-family:'Oswald',sans-serif; color:var(--text-muted); font-size:0.9rem;">{{ div_titles|length }}&times; Division</span>
            <span style="font-size:0.7rem; color:var(--text-muted); margin-left:0.25rem;">({{ div_titles|map(attribute='year')|join(', ') }})</span>
        </div>
        {% endif %}
    </div>
</div>
{% endif %}

<!-- Clubhouse Chemistry -->
<div class="card" style="padding:1rem; margin-bottom:1.5rem;">
    <div style="display:flex; align-items:center; gap:1rem; flex-wrap:wrap;">
        <div style="font-family:'Oswald',sans-serif; font-size:0.95rem; text-transform:uppercase; letter-spacing:1px;">
            Clubhouse Chemistry
        </div>
        {% set chem_pct = ((team_chemistry + 0.03) / 0.07 * 100)|int %}
        {% if team_chemistry >= 0.03 %}
            <span style="color:var(--green); font-weight:600;">&#9733; Excellent (+{{ "%.1f"|format(team_chemistry * 100) }}%)</span>
        {% elif team_chemistry >= 0.015 %}
            <span style="color:#7ec8a0; font-weight:600;">Good (+{{ "%.1f"|format(team_chemistry * 100) }}%)</span>
        {% elif team_chemistry >= 0 %}
            <span style="color:var(--text-secondary); font-weight:600;">Average (+{{ "%.1f"|format(team_chemistry * 100) }}%)</span>
        {% elif team_chemistry >= -0.015 %}
            <span style="color:#d4a86e; font-weight:600;">Shaky ({{ "%.1f"|format(team_chemistry * 100) }}%)</span>
        {% else %}
            <span style="color:var(--red); font-weight:600;">&#9888; Toxic ({{ "%.1f"|format(team_chemistry * 100) }}%)</span>
        {% endif %}
        <div style="background:var(--bg-dark); border-radius:3px; height:8px; width:160px; overflow:hidden;">
            <div style="height:100%; width:{{ [chem_pct, 100]|min }}%; border-radius:3px;
                background:{{ 'var(--green)' if team_chemistry >= 0.03 else '#7ec8a0' if team_chemistry >= 0.015 else 'var(--text-muted)' if team_chemistry >= 0 else '#d4a86e' if team_chemistry >= -0.015 else 'var(--red)' }};"></div>
        </div>
    </div>
    <div style="display:flex; gap:0.6rem; flex-wrap:wrap; margin-top:0.6rem; font-size:0.78rem;">
        {% for pers_name, cnt in pers_counts|dictsort %}
        {% set pers_emoji = {'leader':'👑','hothead':'🔥','clutch':'💎','quiet':'🤫','flashy':'✨','gritty':'💪','cerebral':'🧠','normal':'—'} %}
        <span style="color:{{ 'var(--gold)' if pers_name == 'leader' else 'var(--red)' if pers_name == 'hothead' else '#7ec8a0' if pers_name in ('gritty','cerebral','clutch') else 'var(--text-muted)' }};">
            {{ pers_emoji.get(pers_name, '•') }} {{ pers_name|title }} ×{{ cnt }}
        </span>
        {% endfor %}
    </div>
</div>

<div class="tabs">
    <div class="tab active" onclick="showTab('batters')">Batters ({{ batters|length }})</div>
    <div class="tab" onclick="showTab('pitchers')">Pitchers ({{ pitchers|length }})</div>
</div>

<div id="tab-batters">
<table class="stats-table">
    <tr>
        <th>Pos</th><th>Name</th><th>B/T</th><th>Age</th>
        <th>OVR</th><th>CON</th><th>POW</th><th>EYE</th>
        <th>SPD</th><th>FLD</th><th>POT</th><th>Pers</th><th>Salary</th><th title="Loyalty">LOY</th>
    </tr>
    {% for p in batters %}
    <tr>
        <td><span class="badge badge-pos">{{ p.position }}</span></td>
        <td><a href="/player/{{ p.id }}" class="player-name">{{ p.first_name }} {{ p.last_name }}</a></td>
        <td>{{ p.bats }}/{{ p.throws }}</td>
        <td>{{ season.year - p.birth_year if season else '' }}</td>
        <td><span class="badge-ovr {{ ovr_class(p.overall) }}">{{ p.overall }}</span></td>
        <td>{{ p.contact }}</td>
        <td>{{ p.power }}</td>
        <td>{{ p.eye }}</td>
        <td>{{ p.speed }}</td>
        <td>{{ p.fielding }}</td>
        <td style="color:var(--text-muted);">{{ p.potential }}</td>
        <td style="font-size:0.75rem;" title="{{ p.personality or 'normal' }}">{% set pb = {'leader':'👑','hothead':'🔥','clutch':'💎','quiet':'🤫','flashy':'✨','gritty':'💪','cerebral':'🧠'} %}{{ pb.get(p.personality, '—') }}</td>
        <td style="font-size:0.8rem; color:var(--text-secondary);">{{ format_money(p.contract_salary or 0) }}</td>
        <td style="font-size:0.8rem; color:{{ 'var(--gold)' if (p.loyalty or 0) >= 60 else 'var(--green)' if (p.loyalty or 0) >= 30 else 'var(--text-muted)' }};">{{ p.loyalty or 0 }}</td>
    </tr>
    {% endfor %}
</table>
</div>

<div id="tab-pitchers" style="display:none;">
<table class="stats-table">
    <tr>
        <th>Pos</th><th>Name</th><th>T</th><th>Age</th>
        <th>OVR</th><th>VEL</th><th>CTL</th><th>MOV</th>
        <th>STA</th><th>FLD</th><th>POT</th><th>Pers</th><th>Salary</th><th title="Loyalty">LOY</th>
    </tr>
    {% for p in pitchers %}
    <tr>
        <td><span class="badge badge-pos pitcher">{{ p.position }}</span></td>
        <td><a href="/player/{{ p.id }}" class="player-name">{{ p.first_name }} {{ p.last_name }}</a></td>
        <td>{{ p.throws }}</td>
        <td>{{ season.year - p.birth_year if season else '' }}</td>
        <td><span class="badge-ovr {{ ovr_class(p.overall) }}">{{ p.overall }}</span></td>
        <td>{{ p.velocity }}</td>
        <td>{{ p.control }}</td>
        <td>{{ p.movement }}</td>
        <td>{{ p.stamina }}</td>
        <td>{{ p.fielding }}</td>
        <td style="color:var(--text-muted);">{{ p.potential }}</td>
        <td style="font-size:0.75rem;" title="{{ p.personality or 'normal' }}">{% set pb = {'leader':'👑','hothead':'🔥','clutch':'💎','quiet':'🤫','flashy':'✨','gritty':'💪','cerebral':'🧠'} %}{{ pb.get(p.personality, '—') }}</td>
        <td style="font-size:0.8rem; color:var(--text-secondary);">{{ format_money(p.contract_salary or 0) }}</td>
        <td style="font-size:0.8rem; color:{{ 'var(--gold)' if (p.loyalty or 0) >= 60 else 'var(--green)' if (p.loyalty or 0) >= 30 else 'var(--text-muted)' }};">{{ p.loyalty or 0 }}</td>
    </tr>
    {% endfor %}
</table>
</div>

<!-- Injured List -->
{% if injured_players %}
<div style="margin-top:2rem;">
    <h2 style="font-family:'Oswald',sans-serif; font-size:1.3rem; text-transform:uppercase; letter-spacing:1px; margin-bottom:1rem; border-bottom:1px solid var(--border); padding-bottom:0.5rem; color:var(--red);">
        &#129657; Injured List ({{ injured_players|length }})
    </h2>
    <div class="card">
    <table class="stats-table">
        <tr><th>Player</th><th>Pos</th><th>OVR</th><th>Injury</th><th>Days Left</th><th>Status</th></tr>
        {% for p in injured_players %}
        <tr>
            <td><a href="/player/{{ p.id }}" class="player-name">{{ p.first_name }} {{ p.last_name }}</a></td>
            <td><span class="badge badge-pos" style="font-size:0.65rem;">{{ p.position }}</span></td>
            <td><span class="badge-ovr {{ ovr_class(p.overall) }}" style="font-size:0.75rem; padding:0.1rem 0.4rem;">{{ p.overall }}</span></td>
            <td style="color:var(--red); font-size:0.85rem;">{{ p.injury_type }}</td>
            <td style="font-weight:600; color:{{ 'var(--red)' if p.injury_days > 20 else 'var(--gold)' if p.injury_days > 7 else 'var(--green)' }};">
                {{ p.injury_days }} day{{ 's' if p.injury_days != 1 }}
            </td>
            <td style="font-size:0.75rem; color:var(--text-muted);">
                {{ '60-day DL' if p.injury_days > 25 else '10-day DL' if p.injury_days > 5 else 'Day-to-Day' }}
            </td>
        </tr>
        {% endfor %}
    </table>
    </div>
</div>
{% endif %}

<!-- Dev Pool (Minor Leagues) -->
<div style="margin-top:2rem;">
    <h2 style="font-family:'Oswald',sans-serif; font-size:1.3rem; text-transform:uppercase; letter-spacing:1px; margin-bottom:1rem; border-bottom:1px solid var(--border); padding-bottom:0.5rem;">
        <span style="color:var(--text-secondary);">&#127919;</span> Minor League System ({{ dev_pool|length }}/125)
    </h2>
    {% if dev_pool %}
    {% set ns = namespace(aaa=[], aa=[], a=[], rookie=[]) %}
    {% for p in dev_pool %}
        {% if p.dev_level == 'AAA' %}{% set _ = ns.aaa.append(p) %}
        {% elif p.dev_level == 'AA' %}{% set _ = ns.aa.append(p) %}
        {% elif p.dev_level == 'A' %}{% set _ = ns.a.append(p) %}
        {% else %}{% set _ = ns.rookie.append(p) %}
        {% endif %}
    {% endfor %}
    
    {% for level_name, level_players in [('AAA', ns.aaa), ('AA', ns.aa), ('A', ns.a), ('Rookie', ns.rookie)] %}
    {% if level_players %}
    <div class="card" style="margin-bottom:1rem;">
    <div class="card-header" style="font-size:0.85rem; padding:0.5rem 1rem;
        {{ 'color:var(--gold);' if level_name == 'AAA' else 'color:var(--silver);' if level_name == 'AA' else 'color:var(--text-secondary);' }}">
        {{ level_name }} ({{ level_players|length }})
    </div>
    <table class="stats-table">
        <tr><th>Player</th><th>Pos</th><th>Age</th><th>OVR</th><th>POT</th><th>Gap</th><th>B/T</th><th>Yrs</th><th style="text-align:center;">Actions</th></tr>
        {% for p in level_players %}
        <tr>
            <td><a href="/player/{{ p.id }}" class="player-name">{{ p.first_name }} {{ p.last_name }}</a></td>
            <td><span class="badge badge-pos" style="font-size:0.65rem;">{{ p.position }}</span></td>
            <td>{{ season.year - p.birth_year }}</td>
            <td><span class="badge-ovr {{ ovr_class(p.overall) }}" style="font-size:0.75rem; padding:0.1rem 0.4rem;">{{ p.overall }}</span></td>
            <td style="color:var(--purple); font-weight:600;">{{ p.potential }}</td>
            <td style="color:{{ 'var(--green)' if p.potential - p.overall <= 10 else 'var(--gold)' if p.potential - p.overall <= 20 else 'var(--text-muted)' }};">+{{ p.potential - p.overall }}</td>
            <td style="font-size:0.85rem;">{{ p.bats }}/{{ p.throws }}</td>
            <td style="font-size:0.8rem; color:var(--text-muted);">{{ season.year - p.debut_season }}</td>
            <td style="text-align:center; white-space:nowrap;">
                {% if level_name == 'AAA' %}
                <form method="post" action="/team/{{ team.id }}/promote/{{ p.id }}" style="display:inline;">
                    <button type="submit" class="btn btn-sm" style="font-size:0.6rem; padding:2px 6px; background:rgba(82,196,26,0.15); color:var(--green); border:1px solid var(--green);" title="Promote to active roster">&#9650; Call Up</button>
                </form>
                {% endif %}
                <form method="post" action="/team/{{ team.id }}/release-minor/{{ p.id }}" style="display:inline;">
                    <button type="submit" class="btn btn-sm" style="font-size:0.6rem; padding:2px 6px; background:rgba(255,77,79,0.1); color:var(--red); border:1px solid rgba(255,77,79,0.3);" title="Release from organization" onclick="return confirm('Release {{ p.first_name }} {{ p.last_name }} from the organization?')">&#10005; Release</button>
                </form>
            </td>
        </tr>
        {% endfor %}
    </table>
    </div>
    {% endif %}
    {% endfor %}
    
    <p style="font-size:0.75rem; color:var(--text-muted); margin-top:0.5rem;">Prospects develop each offseason through Rookie → A → AA → AAA. Only AAA players can be called up. Busts are automatically released.</p>
    {% else %}
    <div class="card" style="text-align:center; padding:1.5rem; color:var(--text-muted);">
        <p>No players in development pool. Draft prospects to fill this roster!</p>
    </div>
    {% endif %}
</div>

<!-- Season-by-Season Team Leaders -->
{% if all_seasons %}
<div style="margin-top:2rem;">
    <h2 style="font-family:'Oswald',sans-serif; font-size:1.3rem; text-transform:uppercase; letter-spacing:1px; margin-bottom:1rem; border-bottom:1px solid var(--border); padding-bottom:0.5rem;">
        Season Leaders by Year
    </h2>
    <div style="display:flex; gap:0.5rem; margin-bottom:1rem; flex-wrap:wrap;">
        {% for s in all_seasons %}
        <a href="/team/{{ team.id }}?syear={{ s.year }}" class="btn {{ 'btn-gold' if sel_year == s.year else '' }}" style="text-decoration:none; font-size:0.85rem;">{{ s.year }}</a>
        {% endfor %}
    </div>
    
    {% if sel_year and (season_leaders_bat or season_leaders_pit) %}
    {% if season_leaders_bat %}
    <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(260px, 1fr)); gap:0.75rem; margin-bottom:1rem;">
        {% for key, data in season_leaders_bat.items() %}
        <div class="card" style="padding:0.75rem;">
            <div style="font-size:0.7rem; color:var(--gold); text-transform:uppercase; letter-spacing:1px; margin-bottom:0.5rem;">{{ data.label }} ({{ sel_year }})</div>
            {% for r in data.rows %}
            <div style="display:flex; justify-content:space-between; padding:0.2rem 0; {{ 'border-bottom:1px solid var(--border);' if not loop.last else '' }}">
                <div><span style="color:var(--text-muted); font-size:0.75rem; width:1.2rem; display:inline-block;">{{ loop.index }}</span>
                <a href="/player/{{ r.id }}" class="player-name" style="font-size:0.85rem;">{{ r.first_name[0] }}. {{ r.last_name }}</a></div>
                <span style="font-family:'Source Code Pro',monospace; font-weight:700; font-size:0.85rem; {{ 'color:var(--gold);' if loop.index == 1 else '' }}">
                    {% if data.fmt == 'avg' %}.{{ '%03d' | format((r.stat_val * 1000)|int) }}{% elif data.fmt == 'int' %}{{ r.stat_val|int }}{% else %}{{ r.stat_val }}{% endif %}
                </span>
            </div>
            {% endfor %}
        </div>
        {% endfor %}
    </div>
    {% endif %}
    {% if season_leaders_pit %}
    <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(260px, 1fr)); gap:0.75rem;">
        {% for key, data in season_leaders_pit.items() %}
        <div class="card" style="padding:0.75rem;">
            <div style="font-size:0.7rem; color:var(--gold); text-transform:uppercase; letter-spacing:1px; margin-bottom:0.5rem;">{{ data.label }} ({{ sel_year }})</div>
            {% for r in data.rows %}
            <div style="display:flex; justify-content:space-between; padding:0.2rem 0; {{ 'border-bottom:1px solid var(--border);' if not loop.last else '' }}">
                <div><span style="color:var(--text-muted); font-size:0.75rem; width:1.2rem; display:inline-block;">{{ loop.index }}</span>
                <a href="/player/{{ r.id }}" class="player-name" style="font-size:0.85rem;">{{ r.first_name[0] }}. {{ r.last_name }}</a></div>
                <span style="font-family:'Source Code Pro',monospace; font-weight:700; font-size:0.85rem; {{ 'color:var(--gold);' if loop.index == 1 else '' }}">
                    {% if data.fmt == 'era' %}{{ '%.2f' | format(r.stat_val) }}{% elif data.fmt == 'ip' %}{{ format_ip(r.stat_val|int) }}{% elif data.fmt == 'int' %}{{ r.stat_val|int }}{% else %}{{ r.stat_val }}{% endif %}
                </span>
            </div>
            {% endfor %}
        </div>
        {% endfor %}
    </div>
    {% endif %}
    {% elif sel_year %}
    <div class="card"><div class="empty-state">No stats for {{ sel_year }}</div></div>
    {% else %}
    <div style="color:var(--text-muted); font-size:0.9rem;">Select a year above to view that season's team leaders.</div>
    {% endif %}
</div>
{% endif %}

<script>
function showTab(tab) {
    document.getElementById('tab-batters').style.display = tab === 'batters' ? '' : 'none';
    document.getElementById('tab-pitchers').style.display = tab === 'pitchers' ? '' : 'none';
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    event.target.classList.add('active');
}
</script>
'''


# =========================================================================
# PLAYER DETAIL
# =========================================================================
@app.route('/player/<int:player_id>')
def player_detail(player_id):
    conn = get_db()
    season = get_current_season(conn)
    
    player = conn.execute('''
        SELECT p.*, t.name as team_name, t.abbreviation as team_abbr, t.primary_color,
               d.name as division_name, l.abbreviation as league_abbr
        FROM players p
        LEFT JOIN teams t ON p.team_id = t.id
        LEFT JOIN divisions d ON t.division_id = d.id
        LEFT JOIN leagues l ON d.league_id = l.id
        WHERE p.id = ?
    ''', (player_id,)).fetchone()
    
    if not player:
        conn.close()
        return "Player not found", 404
    
    age = (season['year'] if season else 2025) - player['birth_year']
    is_pitcher = player['position'] in ('SP', 'RP', 'CL')
    
    # Career stats
    career_batting = get_player_career_batting(conn, player_id)
    career_pitching = get_player_career_pitching(conn, player_id)
    career_bat_totals = get_career_totals_batting(conn, player_id)
    career_pit_totals = get_career_totals_pitching(conn, player_id)
    
    # Awards
    player_awards = get_player_awards(conn, player_id)
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}',
        PLAYER_DETAIL_CONTENT
    ), page='players', title=f"{player['first_name']} {player['last_name']}",
       player=player, age=age, is_pitcher=is_pitcher, ovr_class=ovr_class_filter,
       career_batting=career_batting, career_pitching=career_pitching,
       career_bat_totals=career_bat_totals, career_pit_totals=career_pit_totals,
       player_awards=player_awards, format_ip=format_ip, AWARD_NAMES=AWARD_NAMES,
       format_money=format_money)


PLAYER_DETAIL_CONTENT = '''
<a href="/team/{{ player.team_id }}" style="color:var(--text-secondary); font-size:0.9rem;">&larr; Back to {{ player.team_name or 'Players' }}</a>

<div class="player-hero" style="margin-top:1rem;">
    <div class="player-photo-placeholder">&#9918;</div>
    <div class="player-info" style="flex:1;">
        <div style="display:flex; align-items:center; gap:1rem; flex-wrap:wrap;">
            <h1>{{ player.first_name }} {{ player.last_name }}</h1>
            <span class="badge-ovr {{ ovr_class(player.overall) }}" style="font-size:1.2rem; padding:0.3rem 0.8rem;">{{ player.overall }} OVR</span>
            {% if player.is_retired %}<span style="color:var(--red); font-weight:600; font-size:0.9rem;">RETIRED</span>{% endif %}
        </div>
        <div class="player-sub">
            <span class="badge badge-pos {{ 'pitcher' if is_pitcher else '' }}">{{ player.position }}</span>
            {% if player.secondary_position %}
            <span class="badge badge-pos">{{ player.secondary_position }}</span>
            {% endif %}
            &bull;
            {% if player.team_name %}
            <a href="/team/{{ player.team_id }}">{{ player.team_name }}</a>
            <span class="badge {{ 'badge-gl' if player.league_abbr == 'GL' else 'badge-sl' }}">{{ player.league_abbr }}</span>
            {% else %}
            <span style="color:var(--text-muted);">{{ 'Retired' if player.is_retired else 'Free Agent' }}</span>
            {% endif %}
            &bull; Age {{ age }} &bull; {{ player.bats }}/{{ player.throws }}
            &bull; Potential: <span style="color:var(--purple);">{{ player.potential }}</span>
        </div>
        
        {% if player_awards %}
        <div style="margin-top:0.75rem; display:flex; flex-wrap:wrap; gap:0.5rem;">
            {% for a in player_awards %}
            <span style="background:rgba(212,168,67,0.15); color:var(--gold); padding:0.2rem 0.6rem; border-radius:4px; font-size:0.75rem; font-weight:600;">
                &#127942; {{ AWARD_NAMES.get(a.award_type, a.award_type) }} ({{ a.year }})
            </span>
            {% endfor %}
        </div>
        {% endif %}
    </div>
</div>

<div style="margin-top:1.5rem;">
    <div class="tabs">
        <div class="tab active" onclick="showPTab('attrs')">Attributes</div>
        <div class="tab" onclick="showPTab('career')">Career Stats ({{ (career_batting|length) + (career_pitching|length) }} seasons)</div>
    </div>
    
    <div id="ptab-attrs">
        <div class="grid-2">
            <div class="card">
                <div class="card-header">{{ 'Pitching' if is_pitcher else 'Batting' }} Attributes</div>
                <div class="attr-grid">
                    {% if is_pitcher %}
                    {% for attr, label in [('velocity','Velocity'),('control','Control'),('movement','Movement'),('stamina','Stamina'),('fielding','Fielding'),('arm','Arm')] %}
                    <div class="attr-item">
                        <span class="attr-label">{{ label }}</span>
                        <span class="attr-value" style="color:{{ '#ffd700' if player[attr] >= 80 else '#3fb950' if player[attr] >= 65 else '#e6edf3' if player[attr] >= 50 else '#d29922' if player[attr] >= 40 else '#f85149' }};">{{ player[attr] }}</span>
                        <div class="rating-bar"><div class="rating-bar-fill" style="width:{{ player[attr] }}%; background:{{ '#ffd700' if player[attr] >= 80 else '#3fb950' if player[attr] >= 65 else '#58a6ff' if player[attr] >= 50 else '#d29922' if player[attr] >= 40 else '#f85149' }};"></div></div>
                    </div>
                    {% endfor %}
                    {% else %}
                    {% for attr, label in [('contact','Contact'),('power','Power'),('eye','Eye'),('speed','Speed'),('fielding','Fielding'),('arm','Arm')] %}
                    <div class="attr-item">
                        <span class="attr-label">{{ label }}</span>
                        <span class="attr-value" style="color:{{ '#ffd700' if player[attr] >= 80 else '#3fb950' if player[attr] >= 65 else '#e6edf3' if player[attr] >= 50 else '#d29922' if player[attr] >= 40 else '#f85149' }};">{{ player[attr] }}</span>
                        <div class="rating-bar"><div class="rating-bar-fill" style="width:{{ player[attr] }}%; background:{{ '#ffd700' if player[attr] >= 80 else '#3fb950' if player[attr] >= 65 else '#58a6ff' if player[attr] >= 50 else '#d29922' if player[attr] >= 40 else '#f85149' }};"></div></div>
                    </div>
                    {% endfor %}
                    {% endif %}
                </div>
            </div>
            <div class="card">
                <div class="card-header">Bio & Intangibles</div>
                <div class="attr-grid">
                    <div class="attr-item"><span class="attr-label">Durability</span><span class="attr-value">{{ player.durability }}</span></div>
                    <div class="attr-item"><span class="attr-label">Clutch</span><span class="attr-value">{{ player.clutch }}</span></div>
                    <div class="attr-item"><span class="attr-label">Personality</span><span class="attr-value" style="font-size:0.85rem; text-transform:capitalize;">{% set pb = {'leader':'👑','hothead':'🔥','clutch':'💎','quiet':'🤫','flashy':'✨','gritty':'💪','cerebral':'🧠'} %}{{ pb.get(player.personality, '') }} {{ player.personality }}</span></div>
                    <div class="attr-item"><span class="attr-label">Age</span><span class="attr-value" style="font-size:0.85rem;">{{ (season.year - player.birth_year) if season else '?' }}</span></div>
                    <div class="attr-item"><span class="attr-label">Born</span><span class="attr-value" style="font-size:0.85rem;">{{ player.birth_year }}</span></div>
                    <div class="attr-item"><span class="attr-label">Debut</span><span class="attr-value" style="font-size:0.85rem;">{{ player.debut_season }}</span></div>
                    {% set yrs_active = (season.year - player.debut_season) if season else 0 %}
                    {% if yrs_active > 0 %}
                    <div class="attr-item"><span class="attr-label">Career</span><span class="attr-value" style="font-size:0.85rem; {{ 'color:var(--gold); font-weight:700;' if yrs_active >= 15 else 'color:var(--green);' if yrs_active >= 10 else '' }}">Year {{ yrs_active }}{{ ' 🏆' if yrs_active >= 20 else ' ⭐' if yrs_active >= 15 else '' }}</span></div>
                    {% endif %}
                    <div class="attr-item"><span class="attr-label">Player ID</span><span class="attr-value" style="font-size:0.85rem;">{{ player.player_id }}</span></div>
                    {% if player.contract_years and not player.is_retired %}
                    <div class="attr-item"><span class="attr-label">Contract</span><span class="attr-value" style="font-size:0.85rem; color:var(--gold);">{{ player.contract_years }}yr / {{ format_money(player.contract_salary or 0) }}</span></div>
                    {% endif %}
                    {% if player.team_tenure and player.team_tenure > 0 and not player.is_retired %}
                    <div class="attr-item"><span class="attr-label">Tenure</span><span class="attr-value" style="font-size:0.85rem;">{{ player.team_tenure }} yr{{ 's' if player.team_tenure != 1 else '' }}</span></div>
                    {% endif %}
                    {% if player.loyalty and player.loyalty > 0 and not player.is_retired %}
                    <div class="attr-item"><span class="attr-label">Loyalty</span><span class="attr-value" style="font-size:0.85rem;
                        color:{{ 'var(--gold)' if player.loyalty >= 60 else 'var(--green)' if player.loyalty >= 30 else 'var(--text-secondary)' }};">
                        {{ player.loyalty }}
                        {% if player.loyalty >= 80 %}&#9733;{% elif player.loyalty >= 60 %}&#9733;{% endif %}
                    </span></div>
                    {% endif %}
                    {% if player.is_free_agent %}<div class="attr-item"><span class="attr-label">Status</span><span class="attr-value" style="font-size:0.85rem; color:var(--orange);">Free Agent</span></div>{% endif %}
                    {% if player.injury_type %}
                    <div class="attr-item"><span class="attr-label">Injury</span><span class="attr-value" style="font-size:0.8rem; color:var(--red);">{{ player.injury_type }}</span></div>
                    <div class="attr-item"><span class="attr-label">Days Left</span><span class="attr-value" style="font-size:0.85rem; color:var(--red); font-weight:700;">{{ player.injury_days }} day{{ 's' if player.injury_days != 1 }}</span></div>
                    {% endif %}
                </div>
            </div>
        </div>
    </div>
    
    <div id="ptab-career" style="display:none;">
        {% if career_batting and career_bat_totals and career_bat_totals.at_bats %}
        <div class="card" style="margin-bottom:1rem;">
            <div class="card-header">Batting &mdash; Career Stats</div>
            <div style="overflow-x:auto;">
            <table class="stats-table">
                <tr><th>Year</th><th>Team</th><th>G</th><th>AB</th><th>R</th><th>H</th><th>2B</th><th>3B</th><th>HR</th><th>RBI</th><th>BB</th><th>SO</th><th>SB</th><th>AVG</th><th>OBP</th><th>SLG</th></tr>
                {% for s in career_batting %}
                <tr>
                    <td style="color:var(--gold);">{{ s.year }}</td><td>{{ s.team_abbr }}</td>
                    <td>{{ s.games }}</td><td>{{ s.at_bats }}</td><td>{{ s.runs }}</td><td>{{ s.hits }}</td>
                    <td>{{ s.doubles }}</td><td>{{ s.triples }}</td>
                    <td style="{{ 'color:var(--gold); font-weight:700;' if s.home_runs >= 20 else '' }}">{{ s.home_runs }}</td>
                    <td>{{ s.rbi }}</td><td>{{ s.walks }}</td><td>{{ s.strikeouts }}</td><td>{{ s.stolen_bases }}</td>
                    <td style="font-weight:600;">.{{ '%03d' | format((s.avg * 1000)|int) }}</td>
                    <td>.{{ '%03d' | format((s.obp * 1000)|int) }}</td>
                    <td>.{{ '%03d' | format((s.slg * 1000)|int) }}</td>
                </tr>
                {% endfor %}
                {% if career_batting|length > 1 %}
                <tr style="border-top:2px solid var(--gold); font-weight:700; background:rgba(212,168,67,0.05);">
                    <td style="color:var(--gold);">Career</td><td>{{ career_bat_totals.seasons }}yr</td>
                    <td>{{ career_bat_totals.games }}</td><td>{{ career_bat_totals.at_bats }}</td>
                    <td>{{ career_bat_totals.runs }}</td><td>{{ career_bat_totals.hits }}</td>
                    <td>{{ career_bat_totals.doubles }}</td><td>{{ career_bat_totals.triples }}</td>
                    <td style="color:var(--gold);">{{ career_bat_totals.home_runs }}</td>
                    <td>{{ career_bat_totals.rbi }}</td><td>{{ career_bat_totals.walks }}</td>
                    <td>{{ career_bat_totals.strikeouts }}</td><td>{{ career_bat_totals.stolen_bases }}</td>
                    <td>.{{ '%03d' | format((career_bat_totals.avg * 1000)|int) }}</td>
                    <td>.{{ '%03d' | format((career_bat_totals.obp * 1000)|int) }}</td>
                    <td>.{{ '%03d' | format((career_bat_totals.slg * 1000)|int) }}</td>
                </tr>
                {% endif %}
            </table></div>
        </div>
        {% endif %}
        {% if career_pitching and career_pit_totals and career_pit_totals.games %}
        <div class="card">
            <div class="card-header">Pitching &mdash; Career Stats</div>
            <div style="overflow-x:auto;">
            <table class="stats-table">
                <tr><th>Year</th><th>Team</th><th>G</th><th>GS</th><th>W</th><th>L</th><th>SV</th><th>IP</th><th>H</th><th>ER</th><th>BB</th><th>SO</th><th>HR</th><th>ERA</th><th>WHIP</th><th>CG</th><th>SHO</th><th>NH</th><th>PG</th></tr>
                {% for s in career_pitching %}
                <tr>
                    <td style="color:var(--gold);">{{ s.year }}</td><td>{{ s.team_abbr }}</td>
                    <td>{{ s.games }}</td><td>{{ s.games_started }}</td>
                    <td style="color:var(--green);">{{ s.wins }}</td><td style="color:var(--red);">{{ s.losses }}</td>
                    <td>{{ s.saves }}</td><td>{{ format_ip(s.innings_pitched_outs) }}</td>
                    <td>{{ s.hits_allowed }}</td><td>{{ s.earned_runs }}</td><td>{{ s.walks }}</td>
                    <td>{{ s.strikeouts }}</td><td>{{ s.home_runs_allowed }}</td>
                    <td style="font-weight:600;">{{ '%.2f' | format(s.era) }}</td>
                    <td>{{ '%.2f' | format(s.whip) }}</td>
                    <td>{{ s.complete_games }}</td>
                    <td>{{ s.shutouts }}</td>
                    <td{% if s.no_hitters %} style="color:var(--red); font-weight:700;"{% endif %}>{{ s.no_hitters }}</td>
                    <td{% if s.perfect_games %} style="color:var(--gold); font-weight:700;"{% endif %}>{{ s.perfect_games }}</td>
                </tr>
                {% endfor %}
                {% if career_pitching|length > 1 %}
                <tr style="border-top:2px solid var(--gold); font-weight:700; background:rgba(212,168,67,0.05);">
                    <td style="color:var(--gold);">Career</td><td>{{ career_pit_totals.seasons }}yr</td>
                    <td>{{ career_pit_totals.games }}</td><td>{{ career_pit_totals.games_started }}</td>
                    <td style="color:var(--green);">{{ career_pit_totals.wins }}</td>
                    <td style="color:var(--red);">{{ career_pit_totals.losses }}</td>
                    <td>{{ career_pit_totals.saves }}</td><td>{{ format_ip(career_pit_totals.innings_pitched_outs|int) }}</td>
                    <td>{{ career_pit_totals.hits_allowed }}</td><td>{{ career_pit_totals.earned_runs }}</td>
                    <td>{{ career_pit_totals.walks }}</td><td>{{ career_pit_totals.strikeouts }}</td>
                    <td>{{ career_pit_totals.home_runs_allowed }}</td>
                    <td>{{ '%.2f' | format(career_pit_totals.era) }}</td>
                    <td>{{ '%.2f' | format(career_pit_totals.whip) }}</td>
                    <td>{{ career_pit_totals.complete_games }}</td>
                    <td>{{ career_pit_totals.shutouts }}</td>
                    <td{% if career_pit_totals.no_hitters %} style="color:var(--red); font-weight:700;"{% endif %}>{{ career_pit_totals.no_hitters }}</td>
                    <td{% if career_pit_totals.perfect_games %} style="color:var(--gold); font-weight:700;"{% endif %}>{{ career_pit_totals.perfect_games }}</td>
                </tr>
                {% endif %}
            </table></div>
        </div>
        {% endif %}
        {% if not career_batting and not career_pitching %}
        <div class="card"><div class="empty-state">No game stats yet.</div></div>
        {% endif %}
    </div>
</div>
<script>
function showPTab(tab) {
    document.getElementById('ptab-attrs').style.display = tab === 'attrs' ? '' : 'none';
    document.getElementById('ptab-career').style.display = tab === 'career' ? '' : 'none';
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    event.target.classList.add('active');
}
</script>
'''



# =========================================================================
# STANDINGS
# =========================================================================
@app.route('/standings')
def standings_page():
    conn = get_db()
    season = get_current_season(conn)
    
    all_standings = []
    divisions = {}
    
    if season:
        all_standings = get_standings(conn, season['id'])
        for s in all_standings:
            div = s['division_name']
            if div not in divisions:
                divisions[div] = {'league': s['league_abbr'], 'teams': []}
            divisions[div]['teams'].append(s)
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}',
        STANDINGS_CONTENT
    ), page='standings', title='Standings',
       divisions=divisions, all_standings=all_standings, format_money=format_money)


STANDINGS_CONTENT = '''
<div class="page-header">
    <h1>Standings</h1>
    <p>Season {{ season_year }}</p>
</div>

<div class="tabs">
    <div class="tab active" onclick="showStTab('divisions')">Divisions</div>
    <div class="tab" onclick="showStTab('overall')">Overall</div>
</div>

<div id="st-divisions">
<div class="grid-2">
{% for div_name, div_data in divisions.items() %}
<div class="card">
    <div class="card-header">
        <span class="dot {{ 'dot-gl' if div_data.league == 'GL' else 'dot-sl' }}" style="display:inline-block; width:8px; height:8px; border-radius:50; margin-right:0.5rem;"></span>
        {{ div_name }}
    </div>
    <table class="stats-table">
        <tr><th>#</th><th>Team</th><th>W</th><th>L</th><th>PCT</th><th>GB</th></tr>
        {% for t in div_data.teams %}
        {% set total = t.wins + t.losses %}
        {% set leader = div_data.teams[0] %}
        {% set gb = ((leader.wins - leader.losses) - (t.wins - t.losses)) / 2 %}
        <tr{% if loop.first %} style="background:rgba(212,168,67,0.05);"{% endif %}>
            <td>{{ loop.index }}</td>
            <td><a href="/team/{{ t.team_id }}" class="player-name">{{ t.team_name }}</a></td>
            <td>{{ t.wins }}</td>
            <td>{{ t.losses }}</td>
            <td class="win-pct">{{ "%.3f"|format(t.wins / total) if total > 0 else ".000" }}</td>
            <td>{{ "—" if loop.first else "%.1f"|format(gb) }}</td>
        </tr>
        {% endfor %}
    </table>
</div>
{% endfor %}
</div>
</div>

<div id="st-overall" style="display:none;">
<div class="card">
    <div class="card-header">Overall UBL Standings</div>
    <table class="stats-table">
        <tr><th>#</th><th>Team</th><th>Division</th><th>W</th><th>L</th><th>PCT</th><th>RS</th><th>RA</th><th>DIFF</th><th>Budget</th><th>Payroll</th></tr>
        {% for t in all_standings %}
        {% set total = t.wins + t.losses %}
        <tr>
            <td>{{ loop.index }}</td>
            <td><a href="/team/{{ t.team_id }}" class="player-name">{{ t.team_name }}</a></td>
            <td><span class="badge {{ 'badge-gl' if t.league_abbr == 'GL' else 'badge-sl' }}">{{ t.division_name }}</span></td>
            <td>{{ t.wins }}</td>
            <td>{{ t.losses }}</td>
            <td class="win-pct">{{ "%.3f"|format(t.wins / total) if total > 0 else ".000" }}</td>
            <td>{{ t.runs_scored }}</td>
            <td>{{ t.runs_allowed }}</td>
            <td style="color:{{ 'var(--green)' if t.runs_scored > t.runs_allowed else 'var(--red)' if t.runs_scored < t.runs_allowed else 'var(--text-muted)' }};">
                {{ "%+d"|format(t.runs_scored - t.runs_allowed) }}
            </td>
            <td style="font-size:0.8rem;">{{ format_money(t.budget or 0) }}</td>
            <td style="font-size:0.8rem; color:{{ 'var(--red)' if (t.payroll or 0) > (t.budget or 1) else 'var(--text-secondary)' }};">{{ format_money(t.payroll or 0) }}</td>
        </tr>
        {% endfor %}
    </table>
</div>
</div>

<script>
function showStTab(tab) {
    document.getElementById('st-divisions').style.display = tab === 'divisions' ? '' : 'none';
    document.getElementById('st-overall').style.display = tab === 'overall' ? '' : 'none';
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    event.target.classList.add('active');
}
</script>
'''


# =========================================================================
# PLAYOFF PICTURE
# =========================================================================
@app.route('/playoff-picture')
def playoff_picture_page():
    conn = get_db()
    season = get_current_season(conn)
    if not season:
        conn.close()
        return redirect('/')
    
    picture = compute_playoff_picture(conn, season['id'])
    
    # Get injured player counts per team
    injured_counts = {}
    injured = conn.execute('''
        SELECT team_id, COUNT(*) as cnt FROM players 
        WHERE roster_status = 'injured' AND is_active = 1 GROUP BY team_id
    ''').fetchall()
    for row in injured:
        injured_counts[row['team_id']] = row['cnt']
    
    conn.close()
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', PLAYOFF_PICTURE_CONTENT
    ), page='standings', title='Playoff Picture',
       picture=picture, season=season, injured_counts=injured_counts)


PLAYOFF_PICTURE_CONTENT = '''
<h2 style="font-family:'Oswald',sans-serif; letter-spacing:2px;">&#127941; PLAYOFF PICTURE</h2>

{% for league_id, wc_data in picture.wild_cards.items() %}
<div class="card" style="margin-bottom:1.5rem;">
    <div class="card-header" style="font-size:1.1rem;">{{ wc_data.name }} ({{ wc_data.abbr }})</div>
    
    <!-- Division Leaders -->
    <div style="padding:0.8rem; border-bottom:2px solid var(--border);">
        <div style="font-family:'Oswald',sans-serif; font-size:0.8rem; color:var(--gold); text-transform:uppercase; letter-spacing:1px; margin-bottom:0.5rem;">
            Division Leaders
        </div>
        {% for div_id, div_data in picture.divisions.items() %}
        {% if div_data.league_id == league_id %}
        {% set leader = div_data.teams[0] %}
        <div style="display:flex; align-items:center; justify-content:space-between; padding:0.4rem 0; border-bottom:1px solid var(--border);">
            <div style="display:flex; align-items:center; gap:0.8rem;">
                <span style="width:6px; height:30px; background:{{ leader.primary_color }}; border-radius:3px;"></span>
                <div>
                    <a href="/team/{{ leader.team_id }}" class="player-name" style="font-weight:600;">{{ leader.team_name }}</a>
                    <span style="font-size:0.75rem; color:var(--text-muted);"> — {{ div_data.name }}</span>
                </div>
            </div>
            <div style="display:flex; align-items:center; gap:1.5rem;">
                <span class="record">{{ leader.wins }}-{{ leader.losses }}</span>
                {% if leader.team_id in picture.clinched %}
                <span style="background:var(--green); color:var(--bg-dark); font-size:0.65rem; font-weight:700; padding:2px 8px; border-radius:3px; font-family:'Oswald',sans-serif; letter-spacing:1px;">CLINCHED</span>
                {% else %}
                <span style="font-size:0.75rem; color:var(--text-muted);">{{ leader.games_remaining }} left</span>
                {% endif %}
            </div>
        </div>
        
        <!-- Division contenders -->
        {% for t in div_data.teams[1:3] %}
        <div style="display:flex; align-items:center; justify-content:space-between; padding:0.3rem 0 0.3rem 1.5rem; font-size:0.85rem;
                    {{ 'opacity:0.4;' if t.eliminated else '' }}">
            <div>
                <a href="/team/{{ t.team_id }}" class="player-name">{{ t.team_name }}</a>
                {% if t.eliminated %}<span style="color:var(--red); font-size:0.7rem;"> ELIMINATED</span>{% endif %}
            </div>
            <div style="display:flex; align-items:center; gap:1.5rem;">
                <span class="record" style="color:var(--text-muted);">{{ t.wins }}-{{ t.losses }}</span>
                <span style="font-size:0.75rem; color:var(--text-muted);">{{ '%.1f'|format(t.games_back) }} GB</span>
                {% if t.magic_number is not none and t.magic_number > 0 and not t.eliminated %}
                <span style="font-size:0.7rem; color:var(--gold);" title="Leader's magic number over this team">M#{{ t.magic_number }}</span>
                {% endif %}
            </div>
        </div>
        {% endfor %}
        {% endif %}
        {% endfor %}
    </div>
    
    <!-- Wild Card Race -->
    <div style="padding:0.8rem;">
        <div style="font-family:'Oswald',sans-serif; font-size:0.8rem; color:#88ccbb; text-transform:uppercase; letter-spacing:1px; margin-bottom:0.5rem;">
            Wild Card Race (3 spots)
        </div>
        {% for t in wc_data.teams[:8] %}
        <div style="display:flex; align-items:center; justify-content:space-between; padding:0.35rem 0; 
                    border-bottom:{{ '2px solid rgba(136,204,187,0.3)' if loop.index == 3 else '1px solid var(--border)' }};
                    {{ 'opacity:0.4;' if t.get('eliminated') else '' }}">
            <div style="display:flex; align-items:center; gap:0.6rem;">
                {% if t.wc_position and t.wc_position <= 3 %}
                <span style="background:#88ccbb; color:var(--bg-dark); font-size:0.65rem; font-weight:700; padding:1px 5px; border-radius:3px; min-width:22px; text-align:center;">WC{{ t.wc_position }}</span>
                {% else %}
                <span style="min-width:22px; text-align:center; font-size:0.7rem; color:var(--text-muted);">{{ loop.index }}</span>
                {% endif %}
                <a href="/team/{{ t.team_id }}" class="player-name">{{ t.team_name }}</a>
                <span style="font-size:0.7rem; color:var(--text-muted);">{{ t.division_name }}</span>
                {% if injured_counts.get(t.team_id, 0) > 0 %}
                <span style="font-size:0.65rem; color:var(--red);" title="{{ injured_counts[t.team_id] }} injured">&#129657;{{ injured_counts[t.team_id] }}</span>
                {% endif %}
            </div>
            <div style="display:flex; align-items:center; gap:1.5rem;">
                <span class="record">{{ t.wins }}-{{ t.losses }}</span>
                {% if t.wc_games_back > 0 %}
                <span style="font-size:0.75rem; color:var(--text-muted);">{{ '%.1f'|format(t.wc_games_back) }} GB</span>
                {% else %}
                <span style="font-size:0.75rem; color:#88ccbb;">—</span>
                {% endif %}
                <span style="font-size:0.75rem; color:var(--text-muted);">{{ t.games_remaining }} left</span>
            </div>
        </div>
        {% endfor %}
        {% if wc_data.teams|length > 8 %}
        <div style="text-align:center; padding:0.5rem; font-size:0.75rem; color:var(--text-muted);">
            + {{ wc_data.teams|length - 8 }} more teams
        </div>
        {% endif %}
    </div>
</div>
{% endfor %}

<div style="text-align:center; margin-top:0.5rem;">
    <a href="/standings" class="btn btn-sm">&larr; Full Standings</a>
</div>
'''


# =========================================================================
# PLAYERS DATABASE
# =========================================================================
@app.route('/players')
def players_page():
    conn = get_db()
    season = get_current_season(conn)
    
    # Filters
    pos_filter = request.args.get('pos', '')
    team_filter = request.args.get('team', '')
    sort_by = request.args.get('sort', 'overall')
    
    q = '''SELECT p.*, t.name as team_name, t.abbreviation as team_abbr, t.primary_color
           FROM players p
           LEFT JOIN teams t ON p.team_id = t.id
           WHERE p.is_active = 1 AND p.is_retired = 0'''
    params = []
    
    if pos_filter:
        q += ' AND p.position = ?'
        params.append(pos_filter)
    if team_filter:
        q += ' AND t.id = ?'
        params.append(int(team_filter))
    
    valid_sorts = ['overall', 'contact', 'power', 'eye', 'speed', 'fielding', 
                   'velocity', 'control', 'movement', 'potential', 'last_name']
    if sort_by not in valid_sorts:
        sort_by = 'overall'
    
    if sort_by == 'last_name':
        q += f' ORDER BY p.{sort_by} ASC'
    else:
        q += f' ORDER BY p.{sort_by} DESC'
    
    q += ' LIMIT 100'
    
    players = conn.execute(q, params).fetchall()
    teams = conn.execute('SELECT id, name FROM teams ORDER BY name').fetchall()
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}',
        PLAYERS_CONTENT
    ), page='players', title='Players',
       players=players, teams_list=teams,
       pos_filter=pos_filter, team_filter=team_filter, sort_by=sort_by,
       season=season, ovr_class=ovr_class_filter)


PLAYERS_CONTENT = '''
<div class="page-header">
    <h1>Player Database</h1>
    <p>All active players in the UBL</p>
</div>

<div style="display:flex; gap:1rem; margin-bottom:1.5rem; flex-wrap:wrap;">
    <form method="get" style="display:flex; gap:0.5rem; flex-wrap:wrap;">
        <select name="pos" style="background:var(--bg-input); color:var(--text-primary); border:1px solid var(--border); border-radius:6px; padding:0.4rem 0.8rem; font-family:'Barlow',sans-serif;">
            <option value="">All Positions</option>
            {% for p in ['C','1B','2B','SS','3B','LF','CF','RF','DH','SP','RP','CL'] %}
            <option value="{{ p }}" {{ 'selected' if pos_filter == p }}>{{ p }}</option>
            {% endfor %}
        </select>
        <select name="team" style="background:var(--bg-input); color:var(--text-primary); border:1px solid var(--border); border-radius:6px; padding:0.4rem 0.8rem; font-family:'Barlow',sans-serif;">
            <option value="">All Teams</option>
            {% for t in teams_list %}
            <option value="{{ t.id }}" {{ 'selected' if team_filter == t.id|string }}>{{ t.name }}</option>
            {% endfor %}
        </select>
        <select name="sort" style="background:var(--bg-input); color:var(--text-primary); border:1px solid var(--border); border-radius:6px; padding:0.4rem 0.8rem; font-family:'Barlow',sans-serif;">
            {% for val, label in [('overall','Overall'),('contact','Contact'),('power','Power'),('eye','Eye'),('speed','Speed'),('fielding','Fielding'),('velocity','Velocity'),('control','Control'),('movement','Movement'),('potential','Potential'),('last_name','Name')] %}
            <option value="{{ val }}" {{ 'selected' if sort_by == val }}>Sort: {{ label }}</option>
            {% endfor %}
        </select>
        <button type="submit" class="btn btn-sm">Filter</button>
    </form>
</div>

<table class="stats-table">
    <tr>
        <th>Pos</th><th>Name</th><th>Team</th><th>Age</th>
        <th>OVR</th><th>CON</th><th>POW</th><th>EYE</th>
        <th>SPD</th><th>FLD</th><th>VEL</th><th>CTL</th><th>MOV</th><th>POT</th>
    </tr>
    {% for p in players %}
    {% set is_p = p.position in ('SP','RP','CL') %}
    <tr>
        <td><span class="badge badge-pos {{ 'pitcher' if is_p }}">{{ p.position }}</span></td>
        <td><a href="/player/{{ p.id }}" class="player-name">{{ p.first_name }} {{ p.last_name }}</a></td>
        <td>{% if p.team_name %}<a href="/team/{{ p.team_id }}">{{ p.team_abbr }}</a>{% else %}<span style="color:var(--text-muted);">FA</span>{% endif %}</td>
        <td>{{ season.year - p.birth_year if season else '' }}</td>
        <td><span class="badge-ovr {{ ovr_class(p.overall) }}">{{ p.overall }}</span></td>
        <td>{{ p.contact }}</td>
        <td>{{ p.power }}</td>
        <td>{{ p.eye }}</td>
        <td>{{ p.speed }}</td>
        <td>{{ p.fielding }}</td>
        <td>{{ p.velocity if is_p else '' }}</td>
        <td>{{ p.control if is_p else '' }}</td>
        <td>{{ p.movement if is_p else '' }}</td>
        <td style="color:var(--purple);">{{ p.potential }}</td>
    </tr>
    {% endfor %}
</table>
'''


# =========================================================================
# ADMIN
# =========================================================================
@app.route('/admin')
def admin_page():
    conn = get_db()
    season = get_current_season(conn)
    
    team_count = conn.execute('SELECT COUNT(*) FROM teams').fetchone()[0]
    player_count = conn.execute('SELECT COUNT(*) FROM players WHERE is_active=1').fetchone()[0]
    retired_count = conn.execute('SELECT COUNT(*) FROM players WHERE is_retired=1').fetchone()[0]
    game_count = conn.execute('SELECT COUNT(*) FROM games WHERE is_complete=1').fetchone()[0]
    scheduled_count = conn.execute('SELECT COUNT(*) FROM schedule WHERE season_id=?', (season['id'],)).fetchone()[0] if season else 0
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}',
        ADMIN_CONTENT
    ), page='admin', title='Admin',
       team_count=team_count, player_count=player_count,
       retired_count=retired_count, game_count=game_count, season=season,
       scheduled_count=scheduled_count)


ADMIN_CONTENT = '''
<div class="page-header">
    <h1>League Administration</h1>
    <p>Manage the UBL</p>
</div>

<div class="grid-3">
    <div class="card">
        <div class="card-header">League Status</div>
        <div class="attr-grid" style="grid-template-columns: repeat(2, 1fr);">
            <div class="attr-item"><span class="attr-label">Teams</span><span class="attr-value">{{ team_count }}</span></div>
            <div class="attr-item"><span class="attr-label">Active Players</span><span class="attr-value">{{ player_count }}</span></div>
            <div class="attr-item"><span class="attr-label">Retired</span><span class="attr-value">{{ retired_count }}</span></div>
            <div class="attr-item"><span class="attr-label">Games Played</span><span class="attr-value">{{ game_count }}</span></div>
            <div class="attr-item"><span class="attr-label">Season</span><span class="attr-value">{{ season.year if season else 'None' }}</span></div>
            <div class="attr-item"><span class="attr-label">Phase</span><span class="attr-value" style="text-transform:capitalize;">{{ season.phase if season else 'None' }}</span></div>
            <div class="attr-item"><span class="attr-label">Day</span><span class="attr-value">{{ season.current_day if season else 0 }} / {{ season.total_days if season else 0 }}</span></div>
            <div class="attr-item"><span class="attr-label">Scheduled</span><span class="attr-value">{{ scheduled_count }}</span></div>
        </div>
    </div>
    
    <div class="card">
        <div class="card-header">Season Controls</div>
        <div style="display:flex; flex-direction:column; gap:0.75rem;">
            {% if season and season.phase == 'preseason' %}
            <a href="/admin/generate-schedule" class="btn btn-gold">&#128197; Generate 162-Game Schedule</a>
            {% elif season and season.phase == 'offseason' %}
            <a href="/season/new-season" class="btn btn-gold">&#x1f4c5; Start {{ season.year + 1 }} Season</a>
            <a href="/playoffs" class="btn btn-sm">View Playoffs</a>
            {% elif season and season.phase == 'regular_season' %}
            <a href="/season" class="btn btn-gold">&#9654; Go to Season Page</a>
            <a href="/season/advance-day" class="btn btn-sm">Advance Day</a>
            <a href="/season/sim-day" class="btn btn-sm">Quick Sim Today</a>
            {% elif season and season.phase == 'playoffs' %}
            <a href="/playoffs" class="btn btn-gold">&#127942; Go to Playoffs</a>
            {% endif %}
        </div>
    </div>
    
    <div class="card">
        <div class="card-header">Quick Actions</div>
        <div style="display:flex; flex-direction:column; gap:0.5rem;">
            <a href="/admin/regenerate" class="btn btn-sm" onclick="return confirm('This will DELETE all players and regenerate. Continue?')">
                &#x1f504; Regenerate All Rosters
            </a>
            <a href="/admin/reset-db" class="btn btn-sm" onclick="return confirm('FULL RESET: Delete everything and start fresh?')" style="border-color:var(--red); color:var(--red);">
                &#x26a0; Full Database Reset
            </a>
        </div>
    </div>
</div>

<div style="margin-top:2rem;">
    <div class="card">
        <div class="card-header">Phase Checklist</div>
        <div style="color:var(--text-secondary); line-height:2;">
            <strong style="color:var(--gold);">Phase 1 — Foundation</strong><br>
            &#x2705; SQLite database &bull; 30 teams &bull; 6 divisions &bull; 750 players<br>
            &#x2705; Player attributes, aging, potential system<br>
            &#x2705; Team/player/standings pages<br><br>
            <strong style="color:var(--gold);">Phase 2 — Season Engine</strong><br>
            &#x2705; 162-game balanced schedule generator<br>
            &#x2705; Game-by-game simulation with play-by-play<br>
            &#x2705; Full box scores (batting + pitching lines)<br>
            &#x2705; Auto stat recording (season totals update after each game)<br>
            &#x2705; Standings auto-update<br>
            &#x2705; Game headlines & news feed<br>
            &#x2705; Season flow: advance days, sim games, quick sim<br><br>
            <span style="color:var(--gold);">&#x1f449; Next: Phase 3 — Playoffs (WC round, DS, CS, World Series)</span>
        </div>
    </div>
</div>
'''


@app.route('/admin/regenerate')
def admin_regenerate():
    conn = get_db()
    conn.execute('DELETE FROM game_batting')
    conn.execute('DELETE FROM game_pitching')
    conn.execute('DELETE FROM batting_stats')
    conn.execute('DELETE FROM pitching_stats')
    conn.execute('DELETE FROM players')
    conn.commit()
    conn.close()
    
    populate_league()
    
    # Re-init stats for current season
    conn = get_db()
    season = get_current_season(conn)
    if season:
        players = conn.execute(
            'SELECT id, team_id FROM players WHERE is_active=1 AND team_id IS NOT NULL'
        ).fetchall()
        for p in players:
            conn.execute('INSERT OR IGNORE INTO batting_stats (player_id, season_id, team_id) VALUES (?,?,?)',
                        (p['id'], season['id'], p['team_id']))
            conn.execute('INSERT OR IGNORE INTO pitching_stats (player_id, season_id, team_id) VALUES (?,?,?)',
                        (p['id'], season['id'], p['team_id']))
        conn.commit()
    conn.close()
    
    return redirect('/admin')


@app.route('/admin/reset-db')
def admin_reset():
    import os
    db_path = os.environ.get('UBL_DB_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ubl.db'))
    if os.path.exists(db_path):
        os.remove(db_path)
    initialize()
    return redirect('/admin')


# =========================================================================
# SEASON / SCHEDULE
# =========================================================================
@app.route('/season')
def season_page():
    conn = get_db()
    season = get_current_season(conn)
    if not season:
        conn.close()
        return redirect('/admin')
    
    current_day = season['current_day']
    total_days = season['total_days']
    
    # Get today's games
    todays_games = []
    if current_day > 0:
        todays_games = get_days_games(conn, season['id'], current_day)
    
    # Count played/total for the day
    played_today = sum(1 for g in todays_games if g['is_played'])
    total_today = len(todays_games)
    
    # Season progress
    total_played = conn.execute(
        'SELECT COUNT(*) FROM schedule WHERE season_id=? AND is_played=1', (season['id'],)
    ).fetchone()[0]
    total_scheduled = conn.execute(
        'SELECT COUNT(*) FROM schedule WHERE season_id=?', (season['id'],)
    ).fetchone()[0]
    
    # Recent results (last 5 completed games)
    recent = conn.execute('''
        SELECT g.*, ht.name as home_name, ht.abbreviation as home_abbr,
               at.name as away_name, at.abbreviation as away_abbr
        FROM games g
        JOIN teams ht ON g.home_team_id = ht.id
        JOIN teams at ON g.away_team_id = at.id
        WHERE g.season_id = ? AND g.is_complete = 1
        ORDER BY g.id DESC LIMIT 10
    ''', (season['id'],)).fetchall()
    
    conn.close()
    
    # Auto-sim status
    from auto_sim import is_auto_sim_running, get_live_games
    auto_sim_active = is_auto_sim_running()
    live_count = len(get_live_games())
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', SEASON_CONTENT
    ), page='season', title='Season',
       season=season, current_day=current_day, total_days=total_days,
       todays_games=todays_games, played_today=played_today, total_today=total_today,
       total_played=total_played, total_scheduled=total_scheduled, recent=recent,
       auto_sim_active=auto_sim_active, live_count=live_count)


SEASON_CONTENT = '''
<div class="page-header">
    <h1>{{ season.year }} Season</h1>
    <p>Day {{ current_day }} of {{ total_days }} &bull; {{ total_played }}/{{ total_scheduled }} games played
    &bull; Phase: <span style="color:var(--gold); text-transform:capitalize;">{{ season.phase }}</span></p>
</div>

<!-- Auto-Sim Control Panel -->
{% if season.phase == 'regular_season' %}
<div class="card" style="margin-bottom:1rem; padding:0.75rem 1rem; border:1px solid {{ 'var(--green)' if auto_sim_active else 'var(--border)' }}; background:{{ 'rgba(76,175,80,0.05)' if auto_sim_active else 'var(--bg-card)' }};">
    <div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:0.5rem;">
        <div style="display:flex; align-items:center; gap:0.75rem;">
            {% if auto_sim_active %}
            <span style="display:inline-block; width:10px; height:10px; border-radius:50%; background:var(--green); animation: pulse 1.5s infinite;"></span>
            <span style="font-family:'Oswald',sans-serif; color:var(--green); text-transform:uppercase; letter-spacing:1px; font-size:0.85rem;">Auto-Sim Running</span>
            {% if live_count > 0 %}
            <span style="background:var(--gold); color:#000; font-size:0.7rem; font-weight:700; padding:2px 6px; border-radius:8px;">{{ live_count }} LIVE</span>
            {% endif %}
            {% else %}
            <span style="display:inline-block; width:10px; height:10px; border-radius:50%; background:var(--text-muted);"></span>
            <span style="font-family:'Oswald',sans-serif; color:var(--text-muted); text-transform:uppercase; letter-spacing:1px; font-size:0.85rem;">Auto-Sim Off</span>
            {% endif %}
        </div>
        <div style="display:flex; gap:0.5rem; align-items:center;">
            {% if auto_sim_active %}
            <form method="POST" action="/auto-sim/stop" style="display:inline;">
                <button type="submit" class="btn btn-sm" style="background:var(--red); color:#fff;">&#9724; Stop</button>
            </form>
            {% else %}
            <form method="POST" action="/auto-sim/start" style="display:inline;">
                <button type="submit" class="btn btn-sm btn-gold">&#9654; Start Auto-Sim</button>
            </form>
            {% endif %}
        </div>
    </div>
    {% if auto_sim_active %}
    <div style="font-size:0.75rem; color:var(--text-muted); margin-top:0.4rem;">
        15 game-days per real day &bull; Games run at scheduled times &bull; Slow broadcast pace
    </div>
    {% endif %}
</div>
{% endif %}

<!-- Live Games Ticker (auto-updates via JS) -->
<div id="live-ticker" style="display:none; margin-bottom:1rem;">
    <div class="card" style="border:1px solid var(--gold); background:rgba(212,168,67,0.03);">
        <div style="padding:0.5rem 1rem; border-bottom:1px solid var(--border); display:flex; align-items:center; gap:0.5rem;">
            <span style="color:var(--gold); font-family:'Oswald',sans-serif; font-size:0.8rem; text-transform:uppercase; letter-spacing:1px;">&#9679; Live Games</span>
        </div>
        <div id="ticker-games" style="display:flex; flex-wrap:wrap; gap:0; overflow:hidden;">
        </div>
    </div>
</div>

<style>
@keyframes pulse { 0%,100% { opacity:1; } 50% { opacity:0.4; } }
.ticker-game { padding:0.5rem 0.75rem; border-right:1px solid var(--border); min-width:180px; flex:0 0 auto; cursor:pointer; transition:background 0.2s; }
.ticker-game:hover { background:rgba(212,168,67,0.08); }
.ticker-game .tg-teams { font-family:'Barlow Condensed',sans-serif; font-size:0.85rem; }
.ticker-game .tg-score { font-family:'Source Code Pro',monospace; font-weight:700; font-size:0.95rem; }
.ticker-game .tg-inning { font-size:0.65rem; color:var(--text-muted); font-family:'Source Code Pro',monospace; }
.ticker-game.final .tg-inning { color:var(--text-muted); }
</style>

<script>
// Live ticker auto-refresh
function refreshTicker() {
    fetch('/api/live-games')
    .then(r => r.json())
    .then(games => {
        const ticker = document.getElementById('live-ticker');
        const container = document.getElementById('ticker-games');
        if (!games.length) { ticker.style.display = 'none'; return; }
        ticker.style.display = '';
        container.innerHTML = games.map(g => {
            const arrow = g.half === 'top' ? '&#9650;' : '&#9660;';
            const inn = g.status === 'final' ? 'FINAL' : arrow + ' ' + g.inning;
            const cls = g.status === 'final' ? 'ticker-game final' : 'ticker-game';
            return `<div class="${cls}" onclick="window.location='/season/live-game/${g.schedule_id}'">
                <div class="tg-teams">${g.away_name} @ ${g.home_name}</div>
                <div style="display:flex;justify-content:space-between;align-items:center;margin-top:2px;">
                    <div class="tg-score">${g.away_score} - ${g.home_score}</div>
                    <div class="tg-inning">${inn}</div>
                </div>
            </div>`;
        }).join('');
    })
    .catch(() => {});
}
setInterval(refreshTicker, 3000);
refreshTicker();
</script>

{% if season.phase == 'preseason' %}
<div class="card" style="text-align:center; padding:3rem;">
    <div style="font-size:2rem; margin-bottom:1rem;">&#9918;</div>
    <h2 style="font-family:'Oswald',sans-serif; color:var(--gold);">Season Not Started</h2>
    <p style="color:var(--text-secondary); margin:1rem 0;">Generate the schedule and start the season.</p>
    <a href="/admin/generate-schedule" class="btn btn-gold">Generate 162-Game Schedule</a>
</div>

{% elif season.phase == 'offseason' %}
<div class="card" style="text-align:center; padding:3rem;">
    <div style="font-size:2rem; margin-bottom:1rem;">&#127942;</div>
    <h2 style="font-family:'Oswald',sans-serif; color:var(--gold);">{{ season.year }} Season Complete</h2>
    <p style="color:var(--text-secondary); margin:1rem 0;">The offseason awaits. Start the next season to run free agency, the draft, and more.</p>
    <div style="display:flex; gap:1rem; justify-content:center; flex-wrap:wrap;">
        <a href="/season/new-season" class="btn btn-gold" style="font-size:1.1rem;">&#x1f4c5; Start {{ season.year + 1 }} Season</a>
        <a href="/playoffs" class="btn btn-sm">View {{ season.year }} Playoffs</a>
    </div>
</div>

{% elif season.phase == 'playoffs' %}
<div class="card" style="text-align:center; padding:3rem;">
    <div style="font-size:2rem; margin-bottom:1rem;">&#127942;</div>
    <h2 style="font-family:'Oswald',sans-serif; color:var(--gold);">Playoffs In Progress</h2>
    <p style="color:var(--text-secondary); margin:1rem 0;">The {{ season.year }} postseason is underway.</p>
    <a href="/playoffs" class="btn btn-gold">&#9654; Go to Playoffs</a>
</div>

{% elif season.phase == 'regular_season' %}
<!-- Season Controls -->
<div style="display:flex; gap:1rem; margin-bottom:1.5rem; flex-wrap:wrap; align-items:center;">
    {% if current_day < total_days %}
    <a href="/season/advance-day" class="btn btn-gold">&#9654; Advance to Day {{ current_day + 1 }}</a>
    {% endif %}
    {% if current_day > 1 %}
    <a href="/season/go-back-day" class="btn btn-sm" style="font-size:0.75rem; opacity:0.7;" title="Go back if no games played today">&#9664; Back a Day</a>
    {% endif %}
    {% if total_today > 0 and played_today < total_today %}
    <a href="/season/sim-day" class="btn">&#9889; Quick Sim All Day {{ current_day }} Games ({{ total_today - played_today }} remaining)</a>
    {% endif %}
    {% if total_played == total_scheduled and total_scheduled > 0 %}
    <a href="/season/start-playoffs" class="btn btn-gold" style="border-color:var(--gold); background:rgba(212,168,67,0.1);">
        &#127942; Start Playoffs!
    </a>
    {% endif %}
    <div style="margin-left:auto; color:var(--text-muted); font-family:'Source Code Pro',monospace; font-size:0.85rem;">
        Progress: {{ "%.1f"|format(total_played / total_scheduled * 100 if total_scheduled else 0) }}%
    </div>
</div>

<!-- Progress Bar -->
<div style="width:100%; height:8px; background:var(--bg-card); border-radius:4px; margin-bottom:2rem; border:1px solid var(--border);">
    <div style="width:{{ (total_played / total_scheduled * 100) if total_scheduled else 0 }}%; height:100%; background:var(--gold); border-radius:4px; transition:width 0.5s;"></div>
</div>

{% if total_today > 0 %}
<!-- Today's Games -->
<div class="card" style="margin-bottom:1.5rem;">
    <div class="card-header">
        {% if todays_games and todays_games[0].game_date %}
            {{ todays_games[0].game_date }} Games
        {% else %}
            Day {{ current_day }} Games
        {% endif %}
        ({{ played_today }}/{{ total_today }} complete)
    </div>
    <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(280px, 1fr)); gap:1rem;">
        {% for g in todays_games %}
        <div style="background:var(--bg-primary); border:1px solid var(--border); border-radius:8px; padding:1rem; {{ 'opacity:0.6;' if g.is_played else '' }}">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <div>
                    <div style="font-family:'Barlow Condensed',sans-serif; font-weight:600; text-transform:uppercase; letter-spacing:1px;">
                        {{ g.away_name }}
                    </div>
                    <div style="font-size:0.8rem; color:var(--text-muted);">@ {{ g.home_name }}</div>
                    <div style="font-size:0.65rem; color:var(--text-muted); font-family:'Source Code Pro',monospace; margin-top:2px;">{{ g.game_time or '19:05' }} EST</div>
                </div>
                {% if g.is_played %}
                <div style="text-align:right;">
                    <div style="font-family:'Source Code Pro',monospace; font-size:1.3rem; font-weight:700;">
                        <span style="color:{{ 'var(--green)' if g.away_score > g.home_score else 'var(--text-secondary)' }};">{{ g.away_score }}</span>
                        <span style="color:var(--text-muted); margin:0 0.3rem;">-</span>
                        <span style="color:{{ 'var(--green)' if g.home_score > g.away_score else 'var(--text-secondary)' }};">{{ g.home_score }}</span>
                    </div>
                    <a href="/game/{{ g.game_id }}" style="font-size:0.75rem; color:var(--gold);">Box Score &rarr;</a>
                </div>
                {% else %}
                <div>
                    <a href="/season/live-game/{{ g.id }}" class="btn btn-sm btn-gold">&#9654; Watch</a>
                    <a href="/season/sim-game/{{ g.id }}" class="btn btn-sm" style="font-size:0.7rem;">&#9889; Instant</a>
                </div>
                {% endif %}
            </div>
            {% if g.headline and g.is_played %}
            <div style="margin-top:0.5rem; font-size:0.8rem; color:var(--text-muted); font-style:italic;">{{ g.headline }}</div>
            {% endif %}
        </div>
        {% endfor %}
    </div>
</div>
{% elif current_day == 0 %}
<div class="card" style="text-align:center; padding:2rem;">
    <p style="color:var(--text-secondary);">Schedule generated! Click <strong>Advance to Day 1</strong> to start the season.</p>
</div>
{% else %}
<div class="card" style="text-align:center; padding:2rem;">
    <p style="color:var(--text-secondary);">No games today. Advance to the next day.</p>
</div>
{% endif %}

{% if recent %}
<div class="card">
    <div class="card-header">Recent Results</div>
    <table class="stats-table">
        <tr><th>Day</th><th>Away</th><th></th><th>Home</th><th></th></tr>
        {% for g in recent %}
        <tr>
            <td style="color:var(--text-muted);">{{ g.game_day }}</td>
            <td>
                <span class="player-name" style="{{ 'color:var(--green);' if g.away_score > g.home_score else '' }}">
                    {{ g.away_name }}
                </span>
            </td>
            <td style="font-family:'Source Code Pro',monospace; font-weight:700;">
                {{ g.away_score }} - {{ g.home_score }}
            </td>
            <td>
                <span class="player-name" style="{{ 'color:var(--green);' if g.home_score > g.away_score else '' }}">
                    {{ g.home_name }}
                </span>
            </td>
            <td><a href="/game/{{ g.id }}" style="font-size:0.8rem;">Box &rarr;</a></td>
        </tr>
        {% endfor %}
    </table>
</div>
{% endif %}
{% endif %}
'''


# =========================================================================
# SEASON ACTIONS
# =========================================================================
@app.route('/admin/generate-schedule')
def admin_generate_schedule():
    conn = get_db()
    season = get_current_season(conn)
    if season:
        conn.close()
        generate_schedule(season['id'], season['year'])
    return redirect('/season')


@app.route('/season/advance-day')
def season_advance_day():
    conn = get_db()
    season = get_current_season(conn)
    if season:
        new_day = season['current_day'] + 1
        if new_day <= season['total_days']:
            conn.execute('UPDATE seasons SET current_day = ? WHERE id = ?', (new_day, season['id']))
            conn.commit()
    conn.close()
    return redirect('/season')


@app.route('/season/go-back-day')
def season_go_back_day():
    """Go back one day — useful if you accidentally skipped."""
    conn = get_db()
    season = get_current_season(conn)
    if season and season['current_day'] > 1:
        prev_day = season['current_day'] - 1
        # Check if any games on the current day have been played
        played_today = conn.execute(
            'SELECT COUNT(*) FROM schedule WHERE season_id=? AND game_day=? AND is_played=1',
            (season['id'], season['current_day'])
        ).fetchone()[0]
        if played_today == 0:
            # Safe to go back — no games played on current day
            conn.execute('UPDATE seasons SET current_day = ? WHERE id = ?', (prev_day, season['id']))
            conn.commit()
    conn.close()
    return redirect('/season')


@app.route('/season/sim-day')
def season_sim_day():
    """Quick-sim all remaining games for the current day, then advance."""
    conn = get_db()
    try:
        season = get_current_season(conn)
        if not season:
            return redirect('/season')
        
        game_day = season['current_day']
        
        unplayed = conn.execute(
            'SELECT * FROM schedule WHERE season_id=? AND game_day=? AND is_played=0',
            (season['id'], game_day)
        ).fetchall()
        
        if not unplayed and game_day < season['total_days']:
            game_day += 1
            conn.execute('UPDATE seasons SET current_day = ? WHERE id = ?', (game_day, season['id']))
            conn.commit()
            unplayed = conn.execute(
                'SELECT * FROM schedule WHERE season_id=? AND game_day=? AND is_played=0',
                (season['id'], game_day)
            ).fetchall()
        
        for sched in unplayed:
            sim_and_record_game(conn, season['id'], sched)
            conn.commit()  # Release lock between games
        
        # Process injuries
        all_injuries = []
        all_callups = []
        played_games = conn.execute(
            'SELECT DISTINCT home_team_id, away_team_id FROM games WHERE season_id=? AND game_day=?',
            (season['id'], game_day)
        ).fetchall()
        for g in played_games:
            injuries = process_injuries_for_game(conn, season['id'], game_day, g['home_team_id'], g['away_team_id'])
            all_injuries.extend(injuries)
            for inj in injuries:
                if inj['severity'] != 'minor':
                    cu = emergency_callup(conn, inj['team_id'], inj['position'])
                    if cu:
                        cu['team_name'] = inj['team_name']
                        all_callups.append(cu)
        
        recoveries = recover_injuries(conn, game_day)
        
        if all_injuries or recoveries or all_callups:
            generate_injury_news(conn, season['id'], game_day, all_injuries, recoveries, all_callups)
        conn.commit()
        
        # Trades
        trade_deadline = int(season['total_days'] * 0.6)
        if game_day <= trade_deadline:
            trade_chance = 0.08 if game_day < trade_deadline - 10 else 0.35
            if random.random() < trade_chance:
                try:
                    execute_trade(conn, season['id'], game_day)
                except Exception:
                    pass
            if game_day == trade_deadline:
                try:
                    run_trade_deadline(conn, season['id'], game_day)
                except Exception:
                    pass
            conn.commit()
        
        try:
            generate_daily_news(conn, season['id'], game_day)
        except Exception:
            pass
        
        if game_day < season['total_days']:
            remaining = conn.execute(
                'SELECT COUNT(*) FROM schedule WHERE season_id=? AND game_day=? AND is_played=0',
                (season['id'], game_day)
            ).fetchone()[0]
            if remaining == 0:
                conn.execute('UPDATE seasons SET current_day = ? WHERE id = ?',
                            (game_day + 1, season['id']))
        
        conn.commit()
    finally:
        conn.close()
    return redirect('/season')


@app.route('/season/sim-game/<int:schedule_id>')
def season_sim_game(schedule_id):
    """Instant sim — redirect straight to final result."""
    conn = get_db()
    try:
        season = get_current_season(conn)
        sched = conn.execute('SELECT * FROM schedule WHERE id = ?', (schedule_id,)).fetchone()
        if not sched or sched['is_played']:
            return redirect('/season')
        game_id, result = sim_and_record_game(conn, season['id'], sched)
        conn.commit()
    finally:
        conn.close()
    return redirect(f'/game/{game_id}')


@app.route('/season/live-game/<int:schedule_id>')
def season_live_game(schedule_id):
    """Simulate game and show animated play-by-play."""
    conn = get_db()
    try:
        season = get_current_season(conn)
        sched = conn.execute('SELECT * FROM schedule WHERE id = ?', (schedule_id,)).fetchone()
        if not sched or sched['is_played']:
            return redirect('/season')
        
        game_id, result = sim_and_record_game_with_pbp(conn, season['id'], sched)
        conn.commit()
        
        game = conn.execute('''
            SELECT g.*, ht.name as home_name, at.name as away_name,
                   ht.abbreviation as home_abbr, at.abbreviation as away_abbr,
                   ht.primary_color as home_color, at.primary_color as away_color
            FROM games g
            JOIN teams ht ON g.home_team_id = ht.id
            JOIN teams at ON g.away_team_id = at.id
            WHERE g.id = ?
        ''', (game_id,)).fetchone()
        
        play_log = []
        if game['play_by_play']:
            try:
                play_log = json.loads(game['play_by_play'])
            except Exception:
                play_log = []
    finally:
        conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', LIVE_GAME_CONTENT
    ), page='season', title=f"{game['away_name']} @ {game['home_name']} — Live",
       game=game, play_log=play_log, play_log_json=json.dumps(play_log))


# =========================================================================
# TEAM SCHEDULE
# =========================================================================
@app.route('/schedule/<int:team_id>')
def team_schedule(team_id):
    conn = get_db()
    season = get_current_season(conn)
    if not season:
        conn.close()
        return redirect('/admin')
    
    team = conn.execute('''
        SELECT t.*, d.name as division_name, l.name as league_name, l.abbreviation as league_abbr
        FROM teams t
        JOIN divisions d ON t.division_id = d.id
        JOIN leagues l ON d.league_id = l.id
        WHERE t.id = ?
    ''', (team_id,)).fetchone()
    
    if not team:
        conn.close()
        return "Team not found", 404
    
    # Get all scheduled games for this team
    schedule = conn.execute('''
        SELECT s.*, 
               ht.name as home_name, ht.abbreviation as home_abbr, ht.primary_color as home_color,
               at.name as away_name, at.abbreviation as away_abbr, at.primary_color as away_color,
               g.home_score, g.away_score, g.id as gid
        FROM schedule s
        JOIN teams ht ON s.home_team_id = ht.id
        JOIN teams at ON s.away_team_id = at.id
        LEFT JOIN games g ON s.game_id = g.id
        WHERE s.season_id = ? AND (s.home_team_id = ? OR s.away_team_id = ?)
        ORDER BY s.game_day
    ''', (season['id'], team_id, team_id)).fetchall()
    
    # Current day for highlighting
    current_day = season['current_day'] or 0
    
    # Compute record running total
    wins = 0
    losses = 0
    games_data = []
    for g in schedule:
        gd = dict(g)
        is_home = g['home_team_id'] == team_id
        gd['is_home'] = is_home
        gd['opponent'] = g['away_name'] if is_home else g['home_name']
        gd['opp_abbr'] = g['away_abbr'] if is_home else g['home_abbr']
        gd['opp_color'] = g['away_color'] if is_home else g['home_color']
        gd['opp_id'] = g['away_team_id'] if is_home else g['home_team_id']
        
        if g['is_played'] and g['gid']:
            my_score = g['home_score'] if is_home else g['away_score']
            opp_score = g['away_score'] if is_home else g['home_score']
            gd['my_score'] = my_score
            gd['opp_score'] = opp_score
            if my_score > opp_score:
                gd['result'] = 'W'
                wins += 1
            else:
                gd['result'] = 'L'
                losses += 1
            gd['record'] = f"{wins}-{losses}"
        else:
            gd['result'] = None
            gd['record'] = None
        
        games_data.append(gd)
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', TEAM_SCHEDULE_CONTENT
    ), page='teams', title=f"{team['name']} Schedule",
       season=season, team=team, games=games_data, current_day=current_day)


TEAM_SCHEDULE_CONTENT = '''
<div style="display:flex; align-items:center; gap:1rem; margin-bottom:1.5rem;">
    <a href="/team/{{ team.id }}" style="color:{{ team.primary_color }}; font-size:0.85rem;">&larr; {{ team.name }}</a>
</div>

<div class="page-header">
    <h1 style="color:{{ team.primary_color }};">{{ team.name }} — {{ season.year }} Schedule</h1>
    <p>{{ games|length }} games</p>
</div>

<div class="card">
    <div style="overflow-x:auto;">
    <table class="stats-table" style="font-size:0.85rem;">
        <tr>
            <th style="width:80px;">Date</th>
            <th style="width:50px;">Time</th>
            <th style="width:30px;"></th>
            <th>Opponent</th>
            <th style="width:60px; text-align:center;">Result</th>
            <th style="width:70px; text-align:center;">Score</th>
            <th style="width:70px; text-align:center;">Record</th>
        </tr>
        {% for g in games %}
        <tr style="
            {% if g.game_day == current_day %}background:rgba(212,168,67,0.1); border-left:3px solid var(--gold);
            {% elif g.result == 'W' %}background:rgba(76,175,80,0.04);
            {% elif g.result == 'L' %}background:rgba(244,67,54,0.04);
            {% endif %}">
            <td style="font-family:'Source Code Pro',monospace; color:var(--text-muted); font-size:0.75rem;">{% if g.game_date %}{{ g.game_date[5:] }}{% else %}Day {{ g.game_day }}{% endif %}</td>
            <td style="font-family:'Source Code Pro',monospace; color:var(--text-muted); font-size:0.75rem;">{{ g.game_time or '19:05' }}</td>
            <td style="font-size:0.7rem; color:var(--text-muted);">{{ 'vs' if g.is_home else '@' }}</td>
            <td>
                <a href="/team/{{ g.opp_id }}" style="color:{{ g.opp_color }}; font-weight:600;">{{ g.opponent }}</a>
                <span style="color:var(--text-muted); font-size:0.7rem; margin-left:0.3rem;">{{ g.opp_abbr }}</span>
            </td>
            <td style="text-align:center;">
                {% if g.result == 'W' %}
                    <span style="color:var(--green); font-weight:700;">W</span>
                {% elif g.result == 'L' %}
                    <span style="color:var(--red); font-weight:700;">L</span>
                {% elif g.game_day == current_day %}
                    <span style="color:var(--gold); font-size:0.7rem; font-weight:600;">TODAY</span>
                {% else %}
                    <span style="color:var(--text-muted); font-size:0.7rem;">—</span>
                {% endif %}
            </td>
            <td style="text-align:center; font-family:'Source Code Pro',monospace; font-size:0.85rem;">
                {% if g.result %}
                    {% if g.result == 'W' %}
                        <span style="color:var(--green); font-weight:600;">{{ g.my_score }}</span>-{{ g.opp_score }}
                    {% else %}
                        {{ g.my_score }}-<span style="color:var(--red); font-weight:600;">{{ g.opp_score }}</span>
                    {% endif %}
                    {% if g.gid %}<a href="/game/{{ g.gid }}" style="font-size:0.6rem; color:var(--accent); margin-left:3px;">BOX</a>{% endif %}
                {% else %}—{% endif %}
            </td>
            <td style="text-align:center; font-family:'Source Code Pro',monospace; font-size:0.8rem; color:var(--text-muted);">
                {{ g.record or '—' }}
            </td>
        </tr>
        {% endfor %}
    </table>
    </div>
</div>
'''


# =========================================================================
# LIVE SCOREBOARD
# =========================================================================
@app.route('/scoreboard')
def scoreboard_page():
    conn = get_db()
    season = get_current_season(conn)
    if not season:
        conn.close()
        return redirect('/admin')
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', SCOREBOARD_CONTENT
    ), page='season', title='Live Scoreboard', season=season)


SCOREBOARD_CONTENT = '''
<div class="page-header">
    <h1>&#9918; Live Scoreboard</h1>
    <p>Auto-refreshes every 3 seconds</p>
</div>

<div id="sb-no-games" class="card" style="text-align:center; padding:3rem; display:none;">
    <div style="font-size:2.5rem; margin-bottom:0.5rem;">&#128250;</div>
    <h2 style="font-family:'Oswald',sans-serif; color:var(--text-muted);">No Live Games</h2>
    <p style="color:var(--text-muted); font-size:0.9rem;">Start the auto-sim from the <a href="/season" style="color:var(--accent);">Season page</a> to watch games live.</p>
</div>

<div id="sb-grid" style="display:grid; grid-template-columns:repeat(auto-fill, minmax(320px, 1fr)); gap:1rem;"></div>

<style>
.game-card{background:var(--bg-card);border:1px solid var(--border);border-radius:10px;overflow:hidden;transition:border-color .3s}
.game-card.live{border-color:rgba(76,175,80,.4)}
.game-card.final{border-color:var(--border);opacity:.85}
.gc-header{display:flex;justify-content:space-between;align-items:center;padding:6px 12px;background:var(--bg-dark);font-size:.7rem;font-family:'Source Code Pro',monospace}
.gc-status-live{color:var(--green);font-weight:700;animation:pulse 1.5s infinite}
.gc-status-final{color:var(--text-muted);font-weight:600}
.gc-body{padding:10px 14px}
.gc-team{display:flex;align-items:center;justify-content:space-between;padding:5px 0}
.gc-team-name{font-family:'Barlow Condensed',sans-serif;font-size:1.05rem;font-weight:600;letter-spacing:.3px;display:flex;align-items:center;gap:8px}
.gc-team-abbr{display:inline-block;width:36px;height:20px;border-radius:3px;text-align:center;font-size:.65rem;font-weight:700;color:#fff;line-height:20px;letter-spacing:.5px}
.gc-team-score{font-family:'Source Code Pro',monospace;font-size:1.4rem;font-weight:700}
.gc-team.winning .gc-team-score{color:var(--gold)}
.gc-outs{display:flex;gap:4px;align-items:center;justify-content:center;padding:4px 0}
.gc-out-dot{width:7px;height:7px;border-radius:50%;background:var(--bg-dark);border:1px solid var(--text-muted)}
.gc-out-dot.lit{background:var(--gold);border-color:var(--gold)}
.gc-play{padding:6px 12px;background:var(--bg-dark);font-size:.72rem;color:var(--text-secondary);font-style:italic;min-height:28px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.gc-progress{height:2px;background:var(--bg-dark)}
.gc-progress-bar{height:100%;background:var(--green);transition:width .5s}
</style>

<script>
function refreshBoard(){
    fetch('/api/live-games').then(r=>r.json()).then(games=>{
        const grid=document.getElementById('sb-grid');
        const noG=document.getElementById('sb-no-games');
        if(!games.length){grid.innerHTML='';noG.style.display='';return}
        noG.style.display='none';
        // Sort: live first, then final
        games.sort((a,b)=>(a.status==='live'?0:1)-(b.status==='live'?0:1));
        grid.innerHTML=games.map(g=>{
            const arrow=g.half==='top'?'&#9650;':'&#9660;';
            const inn=g.status==='final'?'FINAL':arrow+' '+g.inning;
            const cls=g.status==='final'?'game-card final':'game-card live';
            const stCls=g.status==='final'?'gc-status-final':'gc-status-live';
            const aW=g.away_score>g.home_score?'winning':'';
            const hW=g.home_score>g.away_score?'winning':'';
            const outs=g.outs||0;
            const o1=outs>=1?'lit':'';const o2=outs>=2?'lit':'';const o3=outs>=3?'lit':'';
            return `<div class="${cls}">
                <div class="gc-header">
                    <span class="${stCls}">${g.status==='live'?'&#9679; LIVE':''} ${inn}</span>
                    <span style="color:var(--text-muted)">${g.status==='live'?g.progress+'%':''}</span>
                </div>
                <div class="gc-body">
                    <div class="gc-team ${aW}">
                        <div class="gc-team-name"><span class="gc-team-abbr" style="background:${g.away_color}">${g.away_abbr}</span>${g.away_name}</div>
                        <div class="gc-team-score">${g.away_score}</div>
                    </div>
                    <div class="gc-team ${hW}">
                        <div class="gc-team-name"><span class="gc-team-abbr" style="background:${g.home_color}">${g.home_abbr}</span>${g.home_name}</div>
                        <div class="gc-team-score">${g.home_score}</div>
                    </div>
                    ${g.status==='live'?`<div class="gc-outs"><span class="gc-out-dot ${o1}"></span><span class="gc-out-dot ${o2}"></span><span class="gc-out-dot ${o3}"></span></div>`:''}
                </div>
                <div class="gc-play">${g.last_play||'&nbsp;'}</div>
                ${g.status==='live'?`<div class="gc-progress"><div class="gc-progress-bar" style="width:${g.progress}%"></div></div>`:''}
            </div>`;
        }).join('');
    }).catch(()=>{});
}
setInterval(refreshBoard,3000);
refreshBoard();
</script>
'''


# =========================================================================
# STAT LEADERS
# =========================================================================
@app.route('/leaders')
def leaders_page():
    conn = get_db()
    season = get_current_season(conn)
    if not season:
        conn.close()
        return redirect('/admin')
    
    sid = season['id']
    mode = request.args.get('mode', 'season')  # season, records, career
    cat = request.args.get('cat', 'batting')
    
    batting_leaders = {}
    pitching_leaders = {}
    
    if mode == 'season':
        if cat == 'batting':
            batting_leaders = get_season_batting_leaders(conn, sid)
        else:
            pitching_leaders = get_season_pitching_leaders(conn, sid)
    elif mode == 'records':
        if cat == 'batting':
            batting_leaders = get_alltime_season_batting(conn)
        else:
            pitching_leaders = get_alltime_season_pitching(conn)
    elif mode == 'career':
        if cat == 'batting':
            batting_leaders = get_career_batting_leaders(conn)
        else:
            pitching_leaders = get_career_pitching_leaders(conn)
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', LEADERS_CONTENT
    ), page='leaders', title='Leaderboards',
       season=season, mode=mode, cat=cat,
       batting_leaders=batting_leaders, pitching_leaders=pitching_leaders,
       format_ip=format_ip)


LEADERS_CONTENT = '''
<div class="page-header">
    <h1>
        {% if mode == 'season' %}{{ season.year }} Season Leaders
        {% elif mode == 'records' %}All-Time Single Season Records
        {% elif mode == 'career' %}Career Leaderboards
        {% endif %}
    </h1>
</div>

<!-- Mode Tabs -->
<div style="display:flex; gap:0.5rem; margin-bottom:1rem; flex-wrap:wrap;">
    <a href="/leaders?mode=season&cat={{ cat }}" class="btn {{ 'btn-gold' if mode == 'season' }}" style="text-decoration:none; font-size:0.85rem;">&#9918; Current Season</a>
    <a href="/leaders?mode=records&cat={{ cat }}" class="btn {{ 'btn-gold' if mode == 'records' }}" style="text-decoration:none; font-size:0.85rem;">&#127942; Single-Season Records</a>
    <a href="/leaders?mode=career&cat={{ cat }}" class="btn {{ 'btn-gold' if mode == 'career' }}" style="text-decoration:none; font-size:0.85rem;">&#128200; Career Leaders</a>
</div>

<!-- Category Tabs -->
<div class="tabs" style="margin-bottom:1.5rem;">
    <a href="/leaders?mode={{ mode }}&cat=batting" class="tab {{ 'active' if cat == 'batting' }}" style="text-decoration:none;">Batting</a>
    <a href="/leaders?mode={{ mode }}&cat=pitching" class="tab {{ 'active' if cat == 'pitching' }}" style="text-decoration:none;">Pitching</a>
</div>

{% if batting_leaders %}
<div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(340px, 1fr)); gap:1rem;">
    {% for key, data in batting_leaders.items() %}
    <div class="card">
        <div class="card-header">{{ data.label }}</div>
        <table class="stats-table">
            <tr><th>#</th><th>Player</th><th>Team</th>
            {% if mode == 'records' %}<th>Year</th>{% endif %}
            {% if mode == 'career' %}<th>Yrs</th>{% endif %}
            <th style="text-align:right;">{{ data.label }}</th></tr>
            {% for r in data.rows %}
            <tr style="{{ 'background:rgba(212,168,67,0.08);' if loop.index <= 3 else '' }}">
                <td style="color:{{ 'var(--gold)' if loop.index == 1 else 'var(--text-muted)' }}; font-weight:{{ '700' if loop.index <= 3 else '400' }};">{{ loop.index }}</td>
                <td>
                    <a href="/player/{{ r.id }}" class="player-name">{{ r.first_name[0] }}. {{ r.last_name }}</a>
                    <span class="badge badge-pos" style="font-size:0.6rem; margin-left:0.25rem;">{{ r.position }}</span>
                    {% if mode == 'career' and r.is_retired %}<span style="font-size:0.6rem; color:var(--text-muted);">RET</span>{% endif %}
                </td>
                <td style="color:var(--text-secondary); font-size:0.85rem;">{{ r.abbreviation }}</td>
                {% if mode == 'records' %}<td style="color:var(--gold); font-size:0.85rem;">{{ r.year }}</td>{% endif %}
                {% if mode == 'career' %}<td style="font-size:0.85rem;">{{ r.seasons }}</td>{% endif %}
                <td style="text-align:right; font-family:'Source Code Pro',monospace; font-weight:700;
                           color:{{ 'var(--gold)' if loop.index == 1 else 'var(--text-primary)' }};">
                    {% if data.fmt == 'avg' %}.{{ '%03d' | format((r.stat_val * 1000)|int) }}{% elif data.fmt == 'int' %}{{ r.stat_val|int }}{% else %}{{ r.stat_val }}{% endif %}
                </td>
            </tr>
            {% endfor %}
        </table>
    </div>
    {% endfor %}
</div>
{% elif pitching_leaders %}
<div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(340px, 1fr)); gap:1rem;">
    {% for key, data in pitching_leaders.items() %}
    <div class="card" style="{{ 'border:1px solid rgba(255,77,79,0.25);' if key == 'no_hitters' else 'border:1px solid rgba(212,168,67,0.25);' if key == 'perfect_games' else '' }}">
        <div class="card-header" style="{{ 'color:var(--red);' if key == 'no_hitters' else 'color:var(--gold);' if key == 'perfect_games' else '' }}">{{ '🚫 ' if key == 'no_hitters' else '💎 ' if key == 'perfect_games' else '' }}{{ data.label }}</div>
        {% set ns = namespace(has_data=false) %}
        {% if key in ('no_hitters', 'perfect_games') %}
            {% for r in data.rows if r.stat_val > 0 %}{% if loop.first %}{% set ns.has_data = true %}{% endif %}{% endfor %}
        {% else %}
            {% if data.rows %}{% set ns.has_data = true %}{% endif %}
        {% endif %}
        {% if ns.has_data %}
        <table class="stats-table">
            <tr><th>#</th><th>Player</th><th>Team</th>
            {% if mode == 'records' %}<th>Year</th>{% endif %}
            {% if mode == 'career' %}<th>Yrs</th>{% endif %}
            <th style="text-align:right;">{{ data.label }}</th></tr>
            {% for r in data.rows %}
            {% if key not in ('no_hitters', 'perfect_games') or r.stat_val > 0 %}
            <tr style="{{ 'background:rgba(212,168,67,0.08);' if loop.index <= 3 else '' }}">
                <td style="color:{{ 'var(--gold)' if loop.index == 1 else 'var(--text-muted)' }}; font-weight:{{ '700' if loop.index <= 3 else '400' }};">{{ loop.index }}</td>
                <td>
                    <a href="/player/{{ r.id }}" class="player-name">{{ r.first_name[0] }}. {{ r.last_name }}</a>
                    {% if mode == 'career' and r.is_retired %}<span style="font-size:0.6rem; color:var(--text-muted);">RET</span>{% endif %}
                </td>
                <td style="color:var(--text-secondary); font-size:0.85rem;">{{ r.abbreviation }}</td>
                {% if mode == 'records' %}<td style="color:var(--gold); font-size:0.85rem;">{{ r.year }}</td>{% endif %}
                {% if mode == 'career' %}<td style="font-size:0.85rem;">{{ r.seasons }}</td>{% endif %}
                <td style="text-align:right; font-family:'Source Code Pro',monospace; font-weight:700;
                           color:{{ 'var(--red)' if key == 'no_hitters' else 'var(--gold)' if key == 'perfect_games' or loop.index == 1 else 'var(--text-primary)' }};">
                    {% if data.fmt == 'era' %}{{ '%.2f' | format(r.stat_val) }}{% elif data.fmt == 'ip' %}{{ format_ip(r.stat_val|int) }}{% elif data.fmt == 'int' %}{{ r.stat_val|int }}{% else %}{{ r.stat_val }}{% endif %}
                </td>
            </tr>
            {% endif %}
            {% endfor %}
        </table>
        {% else %}
        <div style="color:var(--text-muted); font-size:0.85rem; text-align:center; padding:1.5rem;">None yet</div>
        {% endif %}
    </div>
    {% endfor %}
</div>
{% endif %}
'''


# =========================================================================
# FREE AGENT POOL
# =========================================================================
@app.route('/free-agents')
def free_agents_page():
    conn = get_db()
    season = get_current_season(conn)
    if not season:
        conn.close()
        return redirect('/admin')
    
    pos_filter = request.args.get('pos', 'all')
    sort_by = request.args.get('sort', 'overall')
    
    query = '''
        SELECT p.*, 
            (SELECT SUM(b.home_runs) FROM batting_stats b WHERE b.player_id=p.id) as career_hr,
            (SELECT SUM(b.hits) FROM batting_stats b WHERE b.player_id=p.id) as career_h,
            (SELECT SUM(b.at_bats) FROM batting_stats b WHERE b.player_id=p.id) as career_ab,
            (SELECT SUM(ps.wins) FROM pitching_stats ps WHERE ps.player_id=p.id) as career_w,
            (SELECT SUM(ps.saves) FROM pitching_stats ps WHERE ps.player_id=p.id) as career_sv,
            (SELECT SUM(ps.strikeouts) FROM pitching_stats ps WHERE ps.player_id=p.id) as career_k
        FROM players p
        WHERE p.is_free_agent = 1 AND p.is_active = 1 AND p.is_retired = 0
    '''
    params = []
    if pos_filter != 'all':
        query += ' AND p.position = ?'
        params.append(pos_filter)
    
    order_map = {
        'overall': 'p.overall DESC',
        'potential': 'p.potential DESC',
        'age': 'p.birth_year DESC',
        'age_old': 'p.birth_year ASC',
    }
    query += ' ORDER BY ' + order_map.get(sort_by, 'p.overall DESC')
    
    free_agents = conn.execute(query, params).fetchall()
    
    positions = ['SP', 'RP', 'CL', 'C', '1B', '2B', 'SS', '3B', 'LF', 'CF', 'RF', 'DH']
    
    conn.close()
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', FREE_AGENTS_CONTENT
    ), page='free_agents', title='Free Agent Pool',
       season=season, free_agents=free_agents, positions=positions,
       pos_filter=pos_filter, sort_by=sort_by, ovr_class=ovr_class_filter)


FREE_AGENTS_CONTENT = '''
<div class="page-header">
    <h1>Free Agent Pool</h1>
    <p>{{ free_agents|length }} players available &bull; Players develop in the offseason even without a team</p>
</div>

<!-- Position summary -->
<div style="display:flex; gap:0.75rem; margin-bottom:1rem; flex-wrap:wrap;">
{% set ns = namespace(sp=0,rp=0,cl=0,bat=0) %}
{% for p in free_agents %}
    {% if p.position == 'SP' %}{% set ns.sp = ns.sp + 1 %}
    {% elif p.position == 'RP' %}{% set ns.rp = ns.rp + 1 %}
    {% elif p.position == 'CL' %}{% set ns.cl = ns.cl + 1 %}
    {% else %}{% set ns.bat = ns.bat + 1 %}{% endif %}
{% endfor %}
<div class="card" style="padding:0.5rem 1rem; flex:1; min-width:100px; text-align:center;">
    <div style="font-size:1.3rem; font-weight:700; color:var(--gold);">{{ ns.sp }}</div>
    <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Starters</div>
</div>
<div class="card" style="padding:0.5rem 1rem; flex:1; min-width:100px; text-align:center;">
    <div style="font-size:1.3rem; font-weight:700; color:var(--gold);">{{ ns.rp }}</div>
    <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Relievers</div>
</div>
<div class="card" style="padding:0.5rem 1rem; flex:1; min-width:100px; text-align:center;">
    <div style="font-size:1.3rem; font-weight:700; color:var(--gold);">{{ ns.cl }}</div>
    <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Closers</div>
</div>
<div class="card" style="padding:0.5rem 1rem; flex:1; min-width:100px; text-align:center;">
    <div style="font-size:1.3rem; font-weight:700; color:var(--gold);">{{ ns.bat }}</div>
    <div style="font-size:0.7rem; color:var(--text-muted); text-transform:uppercase;">Batters</div>
</div>
</div>

<!-- Filters -->
<div style="display:flex; gap:0.5rem; margin-bottom:1.5rem; flex-wrap:wrap; align-items:center;">
    <a href="/free-agents?pos=all&sort={{ sort_by }}" class="btn {{ 'btn-gold' if pos_filter == 'all' else '' }}" style="font-size:0.8rem;">All</a>
    {% for pos in positions %}
    <a href="/free-agents?pos={{ pos }}&sort={{ sort_by }}" class="btn {{ 'btn-gold' if pos_filter == pos else '' }}" style="font-size:0.8rem;">{{ pos }}</a>
    {% endfor %}
    <span style="color:var(--text-muted); margin:0 0.5rem;">|</span>
    <a href="/free-agents?pos={{ pos_filter }}&sort=overall" class="btn {{ 'btn-gold' if sort_by == 'overall' else '' }}" style="font-size:0.75rem;">Best OVR</a>
    <a href="/free-agents?pos={{ pos_filter }}&sort=potential" class="btn {{ 'btn-gold' if sort_by == 'potential' else '' }}" style="font-size:0.75rem;">Best POT</a>
    <a href="/free-agents?pos={{ pos_filter }}&sort=age" class="btn {{ 'btn-gold' if sort_by == 'age' else '' }}" style="font-size:0.75rem;">Youngest</a>
    <a href="/free-agents?pos={{ pos_filter }}&sort=age_old" class="btn {{ 'btn-gold' if sort_by == 'age_old' else '' }}" style="font-size:0.75rem;">Oldest</a>
</div>

{% if free_agents %}
<div class="card">
<table class="stats-table" style="font-size:0.85rem;">
    <tr>
        <th>Player</th><th>Pos</th><th>Age</th><th>OVR</th><th>POT</th>
        <th>B/T</th><th>Type</th><th>Career</th><th style="text-align:center;">Sign</th>
    </tr>
    {% for p in free_agents %}
    <tr>
        <td><a href="/player/{{ p.id }}" class="player-name">{{ p.first_name }} {{ p.last_name }}</a></td>
        <td><span class="badge badge-pos" style="font-size:0.65rem;">{{ p.position }}</span></td>
        <td>{{ season.year - p.birth_year }}</td>
        <td><span class="badge-ovr {{ ovr_class(p.overall) }}" style="font-size:0.75rem; padding:0.1rem 0.4rem;">{{ p.overall }}</span></td>
        <td style="color:var(--purple); font-weight:600;">{{ p.potential }}</td>
        <td style="font-size:0.8rem;">{{ p.bats }}/{{ p.throws }}</td>
        <td style="font-size:0.7rem; color:var(--text-muted);">
            {% if p.personality and p.personality != 'normal' %}
            <span style="color:{% if p.personality in ('leader','clutch') %}var(--green){% elif p.personality == 'hothead' %}var(--red){% else %}var(--text-secondary){% endif %};">{{ p.personality|title }}</span>
            {% else %}&mdash;{% endif %}
        </td>
        <td style="font-size:0.75rem; color:var(--text-secondary);">
            {% if p.position in ('SP','RP','CL') %}
                {{ p.career_w or 0 }}W {{ p.career_sv or 0 }}SV {{ p.career_k or 0 }}K
            {% else %}
                {% if p.career_ab and p.career_ab > 0 %}.{{ '%03d' | format((p.career_h * 1000 // p.career_ab)|int) }} {% endif %}{{ p.career_hr or 0 }}HR
            {% endif %}
        </td>
        <td style="text-align:center;">
            <form method="post" action="/free-agents/sign/{{ p.id }}" style="display:inline;">
                <select name="team_id" style="font-size:0.7rem; padding:2px; background:var(--bg-dark); color:var(--text-primary); border:1px solid var(--border); border-radius:3px;">
                    <option value="">Team...</option>
                </select>
                <button type="submit" class="btn btn-sm" style="font-size:0.65rem; padding:2px 6px; margin-left:2px;">Sign</button>
            </form>
        </td>
    </tr>
    {% endfor %}
</table>
</div>

<script>
// Populate team dropdowns
fetch('/api/teams').then(r=>r.json()).then(teams=>{
    document.querySelectorAll('select[name=team_id]').forEach(sel=>{
        teams.forEach(t=>{
            const opt=document.createElement('option');
            opt.value=t.id;
            opt.textContent=t.abbreviation;
            sel.appendChild(opt);
        });
    });
});
</script>
{% else %}
<div class="card" style="text-align:center; padding:3rem;">
    <div style="font-size:2rem; margin-bottom:0.5rem;">🤝</div>
    <h2 style="font-family:'Oswald',sans-serif; color:var(--text-muted);">No Free Agents</h2>
    <p style="color:var(--text-muted); font-size:0.9rem;">All players are currently signed to teams.</p>
</div>
{% endif %}
'''


# =========================================================================
# FREE AGENT SIGNING
# =========================================================================
@app.route('/free-agents/sign/<int:player_id>', methods=['POST'])
def sign_free_agent(player_id):
    team_id = request.form.get('team_id')
    if not team_id:
        return redirect('/free-agents')
    
    conn = get_db()
    season = get_current_season(conn)
    player = conn.execute('SELECT * FROM players WHERE id=? AND is_free_agent=1', (player_id,)).fetchone()
    team = conn.execute('SELECT * FROM teams WHERE id=?', (team_id,)).fetchone()
    
    if player and team:
        # Sign: 1-year league minimum
        conn.execute('''
            UPDATE players SET team_id=?, is_free_agent=0, contract_years=1, contract_salary=500000,
                roster_status='active', loyalty=0, team_tenure=0
            WHERE id=?
        ''', (team_id, player_id))
        
        # Transaction record
        if season:
            conn.execute('''
                INSERT INTO transactions (season_id, type, player_id, to_team_id, details)
                VALUES (?, 'free_agent_signing', ?, ?, ?)
            ''', (season['id'], player_id, int(team_id),
                  f"{player['first_name']} {player['last_name']} signs with {team['name']}"))
            
            conn.execute('''
                INSERT INTO news (season_id, game_day, headline, category, related_team_id, related_player_id)
                VALUES (?, ?, ?, 'transaction', ?, ?)
            ''', (season['id'], season['current_day'] or 0,
                  f"✍️ {player['first_name']} {player['last_name']} ({player['position']}, {player['overall']} OVR) signs with {team['name']}",
                  int(team_id), player_id))
        
        from finance import calculate_team_payroll
        calculate_team_payroll(conn, int(team_id))
        conn.commit()
    
    conn.close()
    return redirect('/free-agents')


# =========================================================================
# DEV POOL MANAGEMENT (Promote / Release minors)
# =========================================================================
@app.route('/team/<int:team_id>/promote/<int:player_id>', methods=['POST'])
def promote_minor(team_id, player_id):
    """Promote a minor league player to the active roster."""
    conn = get_db()
    season = get_current_season(conn)
    player = conn.execute(
        "SELECT * FROM players WHERE id=? AND team_id=? AND roster_status='minors'",
        (player_id, team_id)
    ).fetchone()
    
    if player:
        # Check active roster size
        active_count = conn.execute(
            "SELECT COUNT(*) FROM players WHERE team_id=? AND roster_status='active' AND is_active=1 AND is_retired=0",
            (team_id,)
        ).fetchone()[0]
        
        if active_count >= 26:
            # Too many — flash a message or just redirect
            conn.close()
            return redirect(f'/team/{team_id}')
        
        conn.execute("UPDATE players SET roster_status='active', dev_level=NULL WHERE id=?", (player_id,))
        
        if season:
            team_name = conn.execute('SELECT name FROM teams WHERE id=?', (team_id,)).fetchone()['name']
            conn.execute('''
                INSERT INTO transactions (season_id, type, player_id, to_team_id, details)
                VALUES (?, 'promotion', ?, ?, ?)
            ''', (season['id'], player_id, team_id,
                  f"{player['first_name']} {player['last_name']} called up from minors"))
            conn.execute('''
                INSERT INTO news (season_id, game_day, headline, category, related_team_id, related_player_id)
                VALUES (?, ?, ?, 'minors', ?, ?)
            ''', (season['id'], season['current_day'] or 0,
                  f"&#127919; {team_name} call up {player['first_name']} {player['last_name']} ({player['position']}, {player['overall']} OVR) from the minors",
                  team_id, player_id))
        
        conn.commit()
    
    conn.close()
    return redirect(f'/team/{team_id}')


@app.route('/team/<int:team_id>/release-minor/<int:player_id>', methods=['POST'])
def release_minor(team_id, player_id):
    """Release a minor league player from the organization."""
    conn = get_db()
    season = get_current_season(conn)
    player = conn.execute(
        "SELECT * FROM players WHERE id=? AND team_id=? AND roster_status='minors'",
        (player_id, team_id)
    ).fetchone()
    
    if player:
        conn.execute('''
            UPDATE players SET team_id=NULL, is_free_agent=1, roster_status='active',
                contract_years=0, loyalty=0, team_tenure=0
            WHERE id=?
        ''', (player_id,))
        
        if season:
            team_name = conn.execute('SELECT name FROM teams WHERE id=?', (team_id,)).fetchone()['name']
            conn.execute('''
                INSERT INTO transactions (season_id, type, player_id, from_team_id, details)
                VALUES (?, 'release', ?, ?, ?)
            ''', (season['id'], player_id, team_id,
                  f"{player['first_name']} {player['last_name']} released from minors"))
        
        conn.commit()
    
    conn.close()
    return redirect(f'/team/{team_id}')


# =========================================================================
# API: Teams list for signing dropdown
# =========================================================================
@app.route('/api/teams')
def api_teams():
    conn = get_db()
    teams = conn.execute('SELECT id, name, abbreviation, primary_color FROM teams ORDER BY name').fetchall()
    conn.close()
    return jsonify([dict(t) for t in teams])


# =========================================================================
# TRANSACTIONS
# =========================================================================
@app.route('/transactions')
def transactions_page():
    conn = get_db()
    season = get_current_season(conn)
    if not season:
        conn.close()
        return redirect('/admin')
    
    trades = conn.execute('''
        SELECT tr.*, p.first_name, p.last_name, p.position, p.overall,
               ft.name as from_name, ft.abbreviation as from_abbr,
               tt.name as to_name, tt.abbreviation as to_abbr
        FROM transactions tr
        JOIN players p ON tr.player_id = p.id
        LEFT JOIN teams ft ON tr.from_team_id = ft.id
        LEFT JOIN teams tt ON tr.to_team_id = tt.id
        WHERE tr.season_id = ?
        ORDER BY tr.id DESC
    ''', (season['id'],)).fetchall()
    
    # Get trade news
    trade_news = conn.execute('''
        SELECT * FROM news WHERE season_id = ? AND category = 'trade'
        ORDER BY id DESC LIMIT 20
    ''', (season['id'],)).fetchall()
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', TRANSACTIONS_CONTENT
    ), page='transactions', title='Transactions',
       season=season, trades=trades, trade_news=trade_news)


TRANSACTIONS_CONTENT = '''
<div class="page-header">
    <h1>{{ season.year }} Transactions</h1>
    <p>{{ trades|length }} moves this season</p>
</div>

{% if trade_news %}
<div class="card" style="margin-bottom:1.5rem;">
    <div class="card-header">Trade Headlines</div>
    {% for n in trade_news %}
    <div style="padding:0.6rem 1rem; border-bottom:1px solid var(--border); font-size:0.9rem;
                {{ 'color:var(--gold); font-weight:600;' if 'BLOCKBUSTER' in n.headline or 'Recap' in n.headline else '' }}">
        <span style="color:var(--text-muted); font-size:0.75rem; margin-right:0.5rem;">Day {{ n.game_day }}</span>
        {{ n.headline }}
    </div>
    {% endfor %}
</div>
{% endif %}

{% if trades %}
<div class="card">
    <div class="card-header">All Transactions</div>
    <table class="stats-table">
        <tr><th>Day</th><th>Type</th><th>Player</th><th>Pos</th><th>OVR</th><th>From</th><th>To</th><th>Details</th></tr>
        {% for t in trades %}
        <tr>
            <td style="color:var(--text-muted);">{{ t.game_day }}</td>
            <td><span class="badge" style="background:rgba(212,168,67,0.2); color:var(--gold); font-size:0.7rem;">{{ t.type|upper }}</span></td>
            <td><a href="/player/{{ t.player_id }}" class="player-name">{{ t.first_name }} {{ t.last_name }}</a></td>
            <td><span class="badge badge-pos" style="font-size:0.65rem;">{{ t.position }}</span></td>
            <td style="font-family:'Source Code Pro',monospace;">{{ t.overall }}</td>
            <td style="color:var(--text-secondary);">{{ t.from_abbr or '-' }}</td>
            <td style="color:var(--gold);">{{ t.to_abbr or '-' }}</td>
            <td style="font-size:0.8rem; color:var(--text-muted);">{{ t.details or '' }}</td>
        </tr>
        {% endfor %}
    </table>
</div>
{% else %}
<div class="card empty-state">
    <p>No transactions yet this season.</p>
    <p style="color:var(--text-muted); font-size:0.85rem;">Trades happen automatically during the season. Check back after Day 60!</p>
</div>
{% endif %}
'''


# =========================================================================
# RETIRED PLAYERS
# =========================================================================
@app.route('/retired')
def retired_page():
    conn = get_db()
    season = get_current_season(conn)
    
    retired = conn.execute('''
        SELECT p.*, t.name as team_name, t.abbreviation as team_abbr,
               t.primary_color as team_color
        FROM players p
        LEFT JOIN teams t ON p.team_id = t.id
        WHERE p.is_retired = 1
        ORDER BY p.retirement_season DESC, p.overall DESC
    ''').fetchall()
    
    # Get retirement headlines
    retirement_news = conn.execute('''
        SELECT n.*, p.first_name, p.last_name, p.id as pid
        FROM news n
        LEFT JOIN players p ON n.related_player_id = p.id
        WHERE n.category = 'retirement'
        ORDER BY n.season_id DESC, n.id DESC
    ''').fetchall()
    
    # Get career stats for each retired player
    from career_stats import get_career_totals_batting, get_career_totals_pitching
    retired_data = []
    for r in retired:
        rd = dict(r)
        is_pitcher = rd['position'] in ('SP', 'RP', 'CL')
        if is_pitcher:
            totals = get_career_totals_pitching(conn, rd['id'])
        else:
            totals = get_career_totals_batting(conn, rd['id'])
        rd['is_pitcher'] = is_pitcher
        rd['totals'] = dict(totals) if totals else {}
        retired_data.append(rd)
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', RETIRED_CONTENT
    ), page='retired', title='Retired Players',
       season=season, retired_data=retired_data, retirement_news=retirement_news,
       format_ip=format_ip)


RETIRED_CONTENT = '''
<div class="page-header">
    <h1>&#128075; Retired Players</h1>
    <p>{{ retired_data|length }} player{{ 's' if retired_data|length != 1 else '' }} have hung up the cleats</p>
</div>

<div class="tabs">
    <div class="tab active" onclick="showRTab('headlines')">Headlines</div>
    <div class="tab" onclick="showRTab('players')">All Retired ({{ retired_data|length }})</div>
</div>

<!-- Headlines Tab -->
<div id="rtab-headlines">
{% if retirement_news %}
<div class="card">
    <div class="card-header">&#128240; Retirement Headlines</div>
    {% for n in retirement_news %}
    <div style="padding:0.6rem 1rem; border-bottom:1px solid var(--border);">
        <div style="font-weight:500; font-size:0.9rem; color:#cc8888;">
            &#128075; {{ n.headline }}
        </div>
        <div style="font-size:0.7rem; color:var(--text-muted); margin-top:2px;">
            {% if n.pid %}
            <a href="/player/{{ n.pid }}" style="color:var(--accent);">View Career</a> &bull;
            {% endif %}
            Season {{ n.season_id }}
        </div>
    </div>
    {% endfor %}
</div>
{% else %}
<div class="card empty-state">
    <div style="font-size:3rem; margin-bottom:1rem;">&#128075;</div>
    <p>No retirements yet. Play through seasons to see players retire.</p>
</div>
{% endif %}
</div>

<!-- All Retired Tab -->
<div id="rtab-players" style="display:none;">
{% if retired_data %}

{% set batters = retired_data|selectattr('is_pitcher', 'false')|list %}
{% set pitchers = retired_data|selectattr('is_pitcher', 'true')|list %}

{% if batters %}
<div class="card" style="margin-bottom:1rem;">
    <div class="card-header">Position Players ({{ batters|length }})</div>
    <div style="overflow-x:auto;">
    <table class="stats-table">
        <tr><th>Player</th><th>Pos</th><th>Team</th><th>OVR</th><th>Career</th><th>AVG</th><th>H</th><th>HR</th><th>RBI</th><th>R</th></tr>
        {% for p in batters %}
        <tr>
            <td><a href="/player/{{ p.id }}" class="player-name">{{ p.first_name }} {{ p.last_name }}</a></td>
            <td><span class="badge badge-pos" style="font-size:0.65rem;">{{ p.position }}</span></td>
            <td style="color:{{ p.team_color or 'var(--text-muted)' }};">{{ p.team_abbr or 'FA' }}</td>
            <td style="font-family:'Source Code Pro',monospace; font-weight:600;">{{ p.overall }}</td>
            <td style="font-size:0.8rem; color:var(--text-muted);">{{ p.debut_season }}&ndash;{{ p.retirement_season or '?' }}</td>
            <td style="font-family:'Source Code Pro',monospace;">{% if p.totals.get('avg') %}.{{ '%03d' | format((p.totals.avg * 1000)|int) }}{% else %}.000{% endif %}</td>
            <td style="font-family:'Source Code Pro',monospace;">{{ p.totals.get('hits', 0) }}</td>
            <td style="font-family:'Source Code Pro',monospace;">{{ p.totals.get('home_runs', 0) }}</td>
            <td style="font-family:'Source Code Pro',monospace;">{{ p.totals.get('rbi', 0) }}</td>
            <td style="font-family:'Source Code Pro',monospace;">{{ p.totals.get('runs', 0) }}</td>
        </tr>
        {% endfor %}
    </table>
    </div>
</div>
{% endif %}

{% if pitchers %}
<div class="card">
    <div class="card-header">Pitchers ({{ pitchers|length }})</div>
    <div style="overflow-x:auto;">
    <table class="stats-table">
        <tr><th>Player</th><th>Pos</th><th>Team</th><th>OVR</th><th>Career</th><th>W</th><th>L</th><th>ERA</th><th>K</th><th>SV</th></tr>
        {% for p in pitchers %}
        <tr>
            <td><a href="/player/{{ p.id }}" class="player-name">{{ p.first_name }} {{ p.last_name }}</a></td>
            <td><span class="badge badge-pos" style="font-size:0.65rem;">{{ p.position }}</span></td>
            <td style="color:{{ p.team_color or 'var(--text-muted)' }};">{{ p.team_abbr or 'FA' }}</td>
            <td style="font-family:'Source Code Pro',monospace; font-weight:600;">{{ p.overall }}</td>
            <td style="font-size:0.8rem; color:var(--text-muted);">{{ p.debut_season }}&ndash;{{ p.retirement_season or '?' }}</td>
            <td style="font-family:'Source Code Pro',monospace;">{{ p.totals.get('wins', 0) }}</td>
            <td style="font-family:'Source Code Pro',monospace;">{{ p.totals.get('losses', 0) }}</td>
            <td style="font-family:'Source Code Pro',monospace;">{{ '%.2f' | format(p.totals.get('era', 0)) }}</td>
            <td style="font-family:'Source Code Pro',monospace;">{{ p.totals.get('strikeouts', 0) }}</td>
            <td style="font-family:'Source Code Pro',monospace;">{{ p.totals.get('saves', 0) }}</td>
        </tr>
        {% endfor %}
    </table>
    </div>
</div>
{% endif %}

{% else %}
<div class="card empty-state">
    <div style="font-size:3rem; margin-bottom:1rem;">&#128075;</div>
    <p>No retired players yet.</p>
</div>
{% endif %}
</div>

<script>
function showRTab(tab) {
    document.getElementById('rtab-headlines').style.display = tab === 'headlines' ? '' : 'none';
    document.getElementById('rtab-players').style.display = tab === 'players' ? '' : 'none';
    document.querySelectorAll('.tabs .tab').forEach((t, i) => {
        t.classList.toggle('active', (i === 0 && tab === 'headlines') || (i === 1 && tab === 'players'));
    });
}
</script>
'''


# =========================================================================
# OFFSEASON SUMMARY (shown after World Series)
# =========================================================================
@app.route('/offseason-summary/<int:season_id>')
def offseason_summary(season_id):
    conn = get_db()
    season = get_current_season(conn)
    
    # Get the season year from the old season
    old_season = conn.execute('SELECT year FROM seasons WHERE id = ?', (season_id,)).fetchone()
    old_year = old_season['year'] if old_season else '????'
    
    # World Series champion
    champion = None
    ws = conn.execute('''
        SELECT ps.*, t.name as team_name, t.abbreviation as team_abbr, t.primary_color as team_color
        FROM playoff_series ps
        JOIN teams t ON ps.winner_team_id = t.id
        WHERE ps.season_id = ? AND ps.round = 'world_series' AND ps.winner_team_id IS NOT NULL
    ''', (season_id,)).fetchone()
    if ws:
        champion = dict(ws)
    
    # Retirement news for this season
    retirements = conn.execute('''
        SELECT n.headline, p.id as pid, p.first_name, p.last_name, p.position,
               p.overall, p.debut_season, p.retirement_season, t.name as team_name
        FROM news n
        LEFT JOIN players p ON n.related_player_id = p.id
        LEFT JOIN teams t ON p.team_id = t.id
        WHERE n.season_id = ? AND n.category = 'retirement'
        ORDER BY p.overall DESC
    ''', (season_id,)).fetchall()
    
    # Extensions
    extensions = conn.execute('''
        SELECT headline FROM news 
        WHERE season_id = ? AND category IN ('extension', 'extension_buzz')
        ORDER BY id DESC LIMIT 15
    ''', (season_id,)).fetchall()
    
    # Free agency signings
    signings = conn.execute('''
        SELECT headline FROM news
        WHERE season_id = ? AND category IN ('signing', 'free_agency')
        ORDER BY id DESC LIMIT 15
    ''', (season_id,)).fetchall()
    
    # Promotions
    promotions = conn.execute('''
        SELECT headline FROM news
        WHERE season_id = ? AND category = 'promotion'
        ORDER BY id DESC LIMIT 10
    ''', (season_id,)).fetchall()
    
    # Cuts/releases
    cuts = conn.execute('''
        SELECT headline FROM news
        WHERE season_id = ? AND category = 'roster'
        ORDER BY id DESC LIMIT 10
    ''', (season_id,)).fetchall()
    
    # HOF inductions from new season
    hof = conn.execute('''
        SELECT headline FROM news
        WHERE season_id = ? AND category = 'hof'
        ORDER BY id DESC
    ''', (season['id'] if season else season_id,)).fetchall()
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', OFFSEASON_SUMMARY_CONTENT
    ), page='season', title=f'{old_year} Offseason Summary',
       season=season, old_year=old_year, champion=champion,
       retirements=retirements, extensions=extensions, signings=signings,
       promotions=promotions, cuts=cuts, hof=hof)


OFFSEASON_SUMMARY_CONTENT = '''
<div style="text-align:center; margin:2rem 0 1.5rem;">
    <div style="font-family:'Oswald',sans-serif; font-size:0.9rem; text-transform:uppercase; letter-spacing:3px; color:var(--text-muted);">{{ old_year }} Season Complete</div>
    <h1 style="font-family:'Oswald',sans-serif; font-size:2.2rem; letter-spacing:2px; margin:0.25rem 0;">OFFSEASON REPORT</h1>
</div>

{% if champion %}
<div class="card" style="border:1px solid var(--gold); background:rgba(212,168,67,0.05); text-align:center; margin-bottom:1.5rem; padding:1.5rem;">
    <div style="font-size:2rem;">&#127942;</div>
    <div style="font-family:'Oswald',sans-serif; font-size:1.5rem; color:var(--gold); text-transform:uppercase; letter-spacing:2px;">
        {{ champion.team_name }}
    </div>
    <div style="color:var(--text-muted); font-size:0.9rem;">{{ old_year }} World Series Champions</div>
</div>
{% endif %}

<!-- RETIREMENTS — Featured prominently -->
{% if retirements %}
<div class="card" style="margin-bottom:1.5rem; border-left:3px solid #cc8888;">
    <div class="card-header" style="color:#cc8888;">&#128075; Retirements ({{ retirements|length }})</div>
    {% for r in retirements %}
    <div style="padding:0.6rem 1rem; border-bottom:1px solid var(--border); display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
        <div>
            <div style="font-weight:500; color:#cc8888; font-size:0.9rem;">{{ r.headline }}</div>
            <div style="font-size:0.75rem; color:var(--text-muted); margin-top:2px;">
                {{ r.position }} &bull; {{ r.overall }} OVR
                {% if r.debut_season %} &bull; {{ r.debut_season }}&ndash;{{ r.retirement_season or old_year }}{% endif %}
                {% if r.team_name %} &bull; {{ r.team_name }}{% endif %}
            </div>
        </div>
        {% if r.pid %}
        <a href="/player/{{ r.pid }}" class="btn btn-sm" style="font-size:0.7rem;">View Career</a>
        {% endif %}
    </div>
    {% endfor %}
</div>
{% endif %}

<!-- HOF Inductions -->
{% if hof %}
<div class="card" style="margin-bottom:1.5rem; border-left:3px solid var(--gold);">
    <div class="card-header" style="color:var(--gold);">&#127942; Hall of Fame Inductions</div>
    {% for h in hof %}
    <div style="padding:0.5rem 1rem; border-bottom:1px solid var(--border); color:var(--gold); font-weight:500; font-size:0.9rem;">
        {{ h.headline }}
    </div>
    {% endfor %}
</div>
{% endif %}

<!-- Extensions -->
{% if extensions %}
<div class="card" style="margin-bottom:1.5rem;">
    <div class="card-header">&#128588; Contract Extensions ({{ extensions|length }})</div>
    {% for e in extensions %}
    <div style="padding:0.4rem 1rem; border-bottom:1px solid var(--border); font-size:0.85rem; color:var(--text-secondary);">
        {{ e.headline }}
    </div>
    {% endfor %}
</div>
{% endif %}

<!-- Free Agency -->
{% if signings %}
<div class="card" style="margin-bottom:1.5rem;">
    <div class="card-header">&#9999; Free Agency Signings ({{ signings|length }})</div>
    {% for s in signings %}
    <div style="padding:0.4rem 1rem; border-bottom:1px solid var(--border); font-size:0.85rem; color:#88bbcc;">
        {{ s.headline }}
    </div>
    {% endfor %}
</div>
{% endif %}

<!-- Promotions -->
{% if promotions %}
<div class="card" style="margin-bottom:1.5rem;">
    <div class="card-header">&#128640; Prospect Promotions ({{ promotions|length }})</div>
    {% for p in promotions %}
    <div style="padding:0.4rem 1rem; border-bottom:1px solid var(--border); font-size:0.85rem; color:var(--green);">
        {{ p.headline }}
    </div>
    {% endfor %}
</div>
{% endif %}

<!-- Cuts -->
{% if cuts %}
<div class="card" style="margin-bottom:1.5rem;">
    <div class="card-header">&#128203; Roster Moves ({{ cuts|length }})</div>
    {% for c in cuts %}
    <div style="padding:0.4rem 1rem; border-bottom:1px solid var(--border); font-size:0.85rem; color:var(--text-muted);">
        {{ c.headline }}
    </div>
    {% endfor %}
</div>
{% endif %}

<div style="text-align:center; margin:2rem 0;">
    <a href="/season" class="btn btn-gold" style="font-size:1.1rem; padding:0.75rem 2.5rem; letter-spacing:1px;">
        &#9654; Continue to {{ old_year + 1 }} Season
    </a>
    <div style="margin-top:0.75rem;">
        <a href="/retired" style="color:var(--text-muted); font-size:0.85rem;">View All Retired Players &rarr;</a>
    </div>
</div>
'''


# =========================================================================
# PLAYOFFS
# =========================================================================
@app.route('/playoffs')
def playoffs_page():
    conn = get_db()
    season = get_current_season(conn)
    if not season:
        conn.close()
        return redirect('/admin')
    
    bracket = get_playoff_bracket(conn, season['id'])
    active_series = get_current_active_series(conn, season['id'])
    champion = get_world_series_champion(conn, season['id'])
    
    # Get seeds for display
    seeds = determine_playoff_seeds(conn, season['id'])
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', PLAYOFFS_CONTENT
    ), page='season', title='Playoffs',
       season=season, bracket=bracket, active_series=active_series,
       champion=champion, seeds=seeds)


PLAYOFFS_CONTENT = '''
<div class="page-header">
    <h1>{{ season.year }} Playoffs</h1>
    <p>
        {% if champion %}
            <span style="color:var(--gold); font-size:1.2rem;">&#127942; {{ champion.name }} are World Series Champions! &#127942;</span>
        {% else %}
            MLB-Format Postseason
        {% endif %}
    </p>
</div>

{% if champion %}
<div class="card" style="text-align:center; padding:3rem; border:2px solid var(--gold); background:rgba(212,168,67,0.05);">
    <div style="font-size:4rem; margin-bottom:1rem;">&#127942;</div>
    <h2 style="font-family:'Oswald',sans-serif; color:var(--gold); font-size:2.5rem; text-transform:uppercase; letter-spacing:3px;">
        {{ champion.name }}
    </h2>
    <div style="font-family:'Barlow Condensed',sans-serif; font-size:1.3rem; color:var(--text-secondary); margin-top:0.5rem;">
        {{ season.year }} World Series Champions
    </div>
</div>
{% endif %}

{% if season.phase == 'offseason' %}
<div style="text-align:center; margin:2rem 0;">
    <a href="/season/new-season" class="btn btn-gold" style="font-size:1.1rem; padding:0.75rem 2rem;">&#x1f4c5; Start {{ season.year + 1 }} Season</a>
</div>
{% elif season.phase == 'preseason' %}
<div style="text-align:center; margin:2rem 0;">
    <a href="/season" class="btn btn-gold" style="font-size:1.1rem; padding:0.75rem 2rem;">&#9654; Go to {{ season.year }} Season</a>
</div>
{% endif %}

<!-- Active Series -->
{% if active_series %}
<div class="card" style="margin-bottom:1.5rem;">
    <div class="card-header">Active Series</div>
    <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(350px, 1fr)); gap:1rem;">
        {% for s in active_series %}
        <div style="background:var(--bg-primary); border:1px solid var(--border); border-radius:8px; padding:1.25rem;">
            <div style="font-size:0.75rem; color:var(--text-muted); text-transform:uppercase; letter-spacing:1px; margin-bottom:0.5rem;">
                {{ s.round|replace('_', ' ')|title }}
                {% if s.league_abbr %} &bull; {{ s.league_abbr }}{% endif %}
                &bull; Best of {{ s.series_length }}
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <div>
                    <div style="font-family:'Barlow Condensed',sans-serif; font-weight:600; font-size:1.1rem;">
                        (#{{ s.home_seed }}) {{ s.home_name }}
                    </div>
                    <div style="font-family:'Barlow Condensed',sans-serif; font-size:1.1rem; color:var(--text-secondary);">
                        (#{{ s.away_seed }}) {{ s.away_name }}
                    </div>
                </div>
                <div style="text-align:center;">
                    <div style="font-family:'Source Code Pro',monospace; font-size:1.5rem; font-weight:700;">
                        {{ s.home_wins }} - {{ s.away_wins }}
                    </div>
                </div>
                <div>
                    <a href="/playoffs/live-game/{{ s.id }}" class="btn btn-sm btn-gold">&#9654; Watch Game {{ s.home_wins + s.away_wins + 1 }}</a>
                    <a href="/playoffs/sim-game/{{ s.id }}" class="btn btn-sm" style="font-size:0.7rem;">&#9889; Instant</a>
                </div>
            </div>
        </div>
        {% endfor %}
    </div>
    <div style="margin-top:1rem; text-align:center;">
        <a href="/playoffs/sim-all" class="btn">&#9889; Quick Sim All Active Series</a>
    </div>
</div>
{% endif %}

<!-- Full Bracket -->
{% for round_name, round_label in [('wild_card', 'Wild Card Round (Best-of-3)'), ('division_series', 'Division Series (Best-of-5)'), ('championship_series', 'Championship Series (Best-of-7)'), ('world_series', 'World Series (Best-of-7)')] %}
{% if bracket[round_name] %}
<div class="card" style="margin-bottom:1rem;">
    <div class="card-header">{{ round_label }}</div>
    <div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(300px, 1fr)); gap:0.75rem;">
        {% for s in bracket[round_name] %}
        <div style="background:var(--bg-primary); border:1px solid {{ 'var(--gold)' if s.winner_team_id else 'var(--border)' }}; border-radius:8px; padding:1rem; {{ 'opacity:0.6;' if s.winner_team_id else '' }}">
            {% if s.league_abbr %}
            <div style="font-size:0.7rem; color:var(--text-muted); margin-bottom:0.25rem;">{{ s.league_abbr }}</div>
            {% endif %}
            <div style="display:flex; justify-content:space-between; align-items:center; padding:0.25rem 0; {{ 'font-weight:700; color:var(--gold);' if s.winner_team_id == s.home_team_id else '' }}">
                <span>({{ s.home_seed }}) {{ s.home_name }}</span>
                <span style="font-family:'Source Code Pro',monospace;">{{ s.home_wins }}</span>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; padding:0.25rem 0; {{ 'font-weight:700; color:var(--gold);' if s.winner_team_id == s.away_team_id else '' }}">
                <span>({{ s.away_seed }}) {{ s.away_name }}</span>
                <span style="font-family:'Source Code Pro',monospace;">{{ s.away_wins }}</span>
            </div>
            {% if s.winner_team_id %}
            <div style="font-size:0.75rem; color:var(--green); margin-top:0.25rem;">
                &#10003; {{ s.home_name if s.winner_team_id == s.home_team_id else s.away_name }} advance
            </div>
            {% endif %}
        </div>
        {% endfor %}
    </div>
</div>
{% endif %}
{% endfor %}

<!-- Seedings Reference -->
{% if seeds %}
<div class="card">
    <div class="card-header">Playoff Seedings</div>
    <div class="grid-2">
        {% for lid, seeded in seeds.items() %}
        <div>
            <h3 style="font-family:'Oswald',sans-serif; color:var(--{{ 'gold' if seeded[0].league_abbr == 'GL' else 'silver' }}); margin-bottom:0.5rem;">
                {{ seeded[0].league_abbr }}
            </h3>
            {% for s in seeded %}
            <div style="display:flex; justify-content:space-between; padding:0.35rem 0; border-bottom:1px solid var(--border); font-size:0.9rem;">
                <span>
                    <span style="color:var(--text-muted);">#{{ s.seed }}</span>
                    {{ s.team_name }}
                    {% if s.is_div_winner %}<span style="font-size:0.7rem; color:var(--gold);">DIV</span>{% else %}<span style="font-size:0.7rem; color:var(--text-muted);">WC</span>{% endif %}
                </span>
                <span style="font-family:'Source Code Pro',monospace; color:var(--text-secondary);">{{ s.wins }}-{{ s.losses }}</span>
            </div>
            {% endfor %}
        </div>
        {% endfor %}
    </div>
</div>
{% endif %}

{% if not active_series and not champion %}
<div class="card" style="text-align:center; padding:2rem;">
    <p style="color:var(--text-secondary);">No active series. Waiting for round to advance.</p>
    <a href="/playoffs/advance" class="btn btn-gold" style="margin-top:1rem;">Advance to Next Round</a>
</div>
{% endif %}
'''


@app.route('/playoffs/start')
def playoffs_start():
    """Initialize the playoff bracket."""
    conn = get_db()
    season = get_current_season(conn)
    if season:
        initialize_playoffs(conn, season['id'])
    conn.close()
    return redirect('/playoffs')


@app.route('/playoffs/sim-game/<int:series_id>')
def playoffs_sim_game(series_id):
    """Instant sim one playoff game."""
    conn = get_db()
    try:
        season = get_current_season(conn)
        series = conn.execute('SELECT * FROM playoff_series WHERE id = ?', (series_id,)).fetchone()
        if not series or series['winner_team_id']:
            return redirect('/playoffs')
        game_id, result = simulate_playoff_game(conn, series, season['id'], quick=True)
        advance_playoff_round(conn, season['id'])
    finally:
        conn.close()
    return redirect(f'/game/{game_id}')


@app.route('/playoffs/live-game/<int:series_id>')
def playoffs_live_game(series_id):
    """Animated play-by-play for a playoff game."""
    conn = get_db()
    try:
        season = get_current_season(conn)
        series = conn.execute('SELECT * FROM playoff_series WHERE id = ?', (series_id,)).fetchone()
        if not series or series['winner_team_id']:
            return redirect('/playoffs')
        game_id, result = simulate_playoff_game(conn, series, season['id'])
        advance_playoff_round(conn, season['id'])
        
        game = conn.execute('''
            SELECT g.*, ht.name as home_name, at.name as away_name,
                   ht.abbreviation as home_abbr, at.abbreviation as away_abbr,
                   ht.primary_color as home_color, at.primary_color as away_color
            FROM games g
            JOIN teams ht ON g.home_team_id = ht.id
            JOIN teams at ON g.away_team_id = at.id
            WHERE g.id = ?
        ''', (game_id,)).fetchone()
        
        play_log = []
        if game['play_by_play']:
            try:
                play_log = json.loads(game['play_by_play'])
            except Exception:
                play_log = []
    finally:
        conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', LIVE_GAME_CONTENT
    ), page='playoffs', title=f"{game['away_name']} @ {game['home_name']} — Playoff Live",
       game=game, play_log=play_log, play_log_json=json.dumps(play_log))


@app.route('/playoffs/sim-all')
def playoffs_sim_all():
    """Quick sim all active series to completion."""
    conn = get_db()
    try:
        season = get_current_season(conn)
        if not season:
            return redirect('/playoffs')
        
        max_rounds = 200
        for _ in range(max_rounds):
            active = get_current_active_series(conn, season['id'])
            if not active:
                result = advance_playoff_round(conn, season['id'])
                if not result:
                    break
                if result == 'champion':
                    break
                active = get_current_active_series(conn, season['id'])
                if not active:
                    break
            
            for series in active:
                simulate_playoff_game(conn, series, season['id'], quick=True)
            
            advance_playoff_round(conn, season['id'])
            conn.commit()
    finally:
        conn.close()
    return redirect('/playoffs')


@app.route('/playoffs/advance')
def playoffs_advance():
    """Advance to the next playoff round."""
    conn = get_db()
    season = get_current_season(conn)
    if season:
        advance_playoff_round(conn, season['id'])
    conn.close()
    return redirect('/playoffs')


@app.route('/season/start-playoffs')
def season_start_playoffs():
    """Transition from regular season to playoffs."""
    conn = get_db()
    season = get_current_season(conn)
    if season:
        # Calculate end-of-season awards (MVP, Cy Young, etc.)
        calculate_season_awards(conn, season['id'])
        # Initialize playoff bracket
        initialize_playoffs(conn, season['id'])
    conn.close()
    return redirect('/playoffs')


@app.route('/season/new-season')
def season_new_season():
    """Start a new season with full offseason process."""
    conn = get_db()
    season = get_current_season(conn)
    old_season_id = None
    if season:
        # Guard: only advance from offseason phase
        if season['phase'] not in ('offseason',):
            conn.close()
            return redirect('/season')
        
        old_season_id = season['id']
        new_year = season['year'] + 1
        
        # Calculate end-of-season awards
        try:
            calculate_season_awards(conn, season['id'])
        except Exception as e:
            print(f"Awards calculation error (non-fatal): {e}")
        
        # Run full offseason (contracts, aging, prospects, free agency, roster management)
        try:
            summary = run_full_offseason(conn, season['id'], new_year)
            print(f"Offseason: {len(summary.get('extensions',[]))} extensions, "
                  f"{len(summary.get('expired_contracts',[]))} contracts expired, "
                  f"{len(summary.get('retirements',[]))} retirements, "
                  f"{len(summary.get('promoted',[]))} promoted, "
                  f"{len(summary.get('signings',[]))} signings")
        except Exception as e:
            print(f"Offseason error (continuing anyway): {e}")
            import traceback
            traceback.print_exc()
        
        conn.close()
        
        # Create new season (this MUST succeed for progression)
        try:
            create_season(new_year)
        except Exception as e:
            print(f"Create season error: {e}")
            # Force-create if something went wrong
            conn = get_db()
            existing = conn.execute('SELECT * FROM seasons WHERE year = ?', (new_year,)).fetchone()
            if not existing:
                conn.execute('UPDATE seasons SET is_current = 0')
                conn.execute('INSERT INTO seasons (year, phase, current_day, is_current) VALUES (?, ?, ?, ?)',
                             (new_year, 'preseason', 0, 1))
                teams = conn.execute('SELECT id FROM teams').fetchall()
                season_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
                for team in teams:
                    conn.execute('INSERT INTO standings (season_id, team_id) VALUES (?, ?)',
                                 (season_id, team['id']))
                conn.commit()
            conn.close()
        
        # Process HOF inductions (5-year retirement requirement)
        try:
            conn = get_db()
            new_season = get_current_season(conn)
            if new_season:
                process_hof_inductions(conn, new_season['id'])
            conn.close()
        except Exception as e:
            print(f"HOF error (non-fatal): {e}")
    else:
        conn.close()
        return redirect('/season')
    
    # Show offseason summary with retirements, signings, etc.
    return redirect(f'/offseason-summary/{old_season_id}')


# =========================================================================
# GAME DETAIL / BOX SCORE
# =========================================================================
@app.route('/game/<int:game_id>')
def game_detail(game_id):
    conn = get_db()
    
    game = conn.execute('''
        SELECT g.*, ht.name as home_name, ht.abbreviation as home_abbr, ht.primary_color as home_color,
               at.name as away_name, at.abbreviation as away_abbr, at.primary_color as away_color,
               ht.id as home_tid, at.id as away_tid
        FROM games g
        JOIN teams ht ON g.home_team_id = ht.id
        JOIN teams at ON g.away_team_id = at.id
        WHERE g.id = ?
    ''', (game_id,)).fetchone()
    
    if not game:
        conn.close()
        return "Game not found", 404
    
    # Box score - batting
    home_batting = conn.execute('''
        SELECT gb.*, p.first_name, p.last_name, p.position
        FROM game_batting gb
        JOIN players p ON gb.player_id = p.id
        WHERE gb.game_id = ? AND gb.team_id = ?
        ORDER BY gb.batting_order
    ''', (game_id, game['home_team_id'])).fetchall()
    
    away_batting = conn.execute('''
        SELECT gb.*, p.first_name, p.last_name, p.position
        FROM game_batting gb
        JOIN players p ON gb.player_id = p.id
        WHERE gb.game_id = ? AND gb.team_id = ?
        ORDER BY gb.batting_order
    ''', (game_id, game['away_team_id'])).fetchall()
    
    # Box score - pitching
    home_pitching = conn.execute('''
        SELECT gp.*, p.first_name, p.last_name
        FROM game_pitching gp
        JOIN players p ON gp.player_id = p.id
        WHERE gp.game_id = ? AND gp.team_id = ?
        ORDER BY gp.is_starter DESC, gp.id
    ''', (game_id, game['home_team_id'])).fetchall()
    
    away_pitching = conn.execute('''
        SELECT gp.*, p.first_name, p.last_name
        FROM game_pitching gp
        JOIN players p ON gp.player_id = p.id
        WHERE gp.game_id = ? AND gp.team_id = ?
        ORDER BY gp.is_starter DESC, gp.id
    ''', (game_id, game['away_team_id'])).fetchall()
    
    # Play-by-play
    play_log = []
    if game['play_by_play']:
        try:
            play_log = json.loads(game['play_by_play'])
        except Exception:
            pass
    
    # Line score
    inning_scores = None
    if game['inning_scores']:
        try:
            inning_scores = json.loads(game['inning_scores'])
        except Exception:
            pass
    
    # Fallback: reconstruct from play-by-play if inning_scores not stored
    if not inning_scores and play_log:
        try:
            away_inn = {}
            home_inn = {}
            for entry in play_log:
                inn = entry.get('inning', 0)
                runs = entry.get('runs', 0)
                if runs and inn:
                    half = entry.get('half', '')
                    if half == 'top':
                        away_inn[inn] = away_inn.get(inn, 0) + runs
                    elif half == 'bottom':
                        home_inn[inn] = home_inn.get(inn, 0) + runs
            max_inn = game['innings']
            inning_scores = {
                'away': [away_inn.get(i, 0) for i in range(1, max_inn + 1)],
                'home': [home_inn.get(i, 0) for i in range(1, max_inn + 1)]
            }
        except Exception:
            pass
    
    # Detect pitching achievements from box score data
    def _detect_achievements(pitching_list):
        """Detect CG/SHO/NH/PG from a team's pitching lines."""
        if not pitching_list:
            return None
        if len(pitching_list) == 1:
            p = pitching_list[0]
            ip_outs = p['innings_pitched_outs']
            if ip_outs >= 27:  # 9+ IP = complete game
                ha = p['hits_allowed']
                ra = p['runs_allowed']
                bb = p['walks']
                hbp = p.get('hit_batters', 0)
                if ha == 0 and bb == 0 and hbp == 0:
                    return 'PERFECT GAME'
                elif ha == 0:
                    return 'NO-HITTER'
                elif ra == 0:
                    return 'CG SHUTOUT'
                else:
                    return 'COMPLETE GAME'
        else:
            # Combined shutout: multiple pitchers, 0 total runs
            total_r = sum(p['runs_allowed'] for p in pitching_list)
            if total_r == 0:
                return 'COMBINED SHUTOUT'
        return None
    
    home_achievement = _detect_achievements(home_pitching)
    away_achievement = _detect_achievements(away_pitching)
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', GAME_DETAIL_CONTENT
    ), page='season', title=f"{game['away_name']} @ {game['home_name']}",
       game=game, home_batting=home_batting, away_batting=away_batting,
       home_pitching=home_pitching, away_pitching=away_pitching,
       play_log=play_log, format_ip=format_ip,
       home_achievement=home_achievement, away_achievement=away_achievement,
       inning_scores=inning_scores)


LIVE_GAME_CONTENT = '''
<a href="/season" style="color:var(--text-secondary); font-size:0.9rem;">&larr; Back to Season</a>

<!-- Live Scoreboard -->
<div class="card" style="margin-top:1rem; margin-bottom:0.75rem;">
    <div id="live-status" style="text-align:center; font-family:'Oswald',sans-serif; font-size:0.9rem; color:var(--gold); text-transform:uppercase; letter-spacing:2px; margin-bottom:0.5rem;">
        &#9679; LIVE — PREGAME
    </div>
    
    <div style="display:flex; justify-content:center; align-items:center; gap:3rem; padding:0.5rem 0;">
        <div style="text-align:center;">
            <div style="font-family:'Oswald',sans-serif; font-size:1.3rem; text-transform:uppercase; letter-spacing:2px; color:{{ game.away_color }};">
                {{ game.away_name }}
            </div>
            <div id="away-score" class="live-score" style="color:var(--text-muted);">0</div>
        </div>
        <div style="text-align:center;">
            <div id="live-inning" style="font-family:'Source Code Pro',monospace; font-size:0.85rem; color:var(--text-muted);">
                &#9650; 1st
            </div>
            <div style="font-family:'Oswald',sans-serif; color:var(--text-muted); font-size:1.5rem;">@</div>
            <div id="live-outs" style="font-family:'Source Code Pro',monospace; font-size:0.75rem; color:var(--text-muted);">
                0 out
            </div>
        </div>
        <div style="text-align:center;">
            <div style="font-family:'Oswald',sans-serif; font-size:1.3rem; text-transform:uppercase; letter-spacing:2px; color:{{ game.home_color }};">
                {{ game.home_name }}
            </div>
            <div id="home-score" class="live-score" style="color:var(--text-muted);">0</div>
        </div>
    </div>
    
    <!-- Speed Controls -->
    <div style="display:flex; justify-content:center; gap:0.5rem; padding:0.5rem 0; border-top:1px solid var(--border); margin-top:0.5rem;">
        <button class="btn btn-sm" onclick="setSpeed(2000)" id="spd-slow">&#128034; Slow</button>
        <button class="btn btn-sm btn-gold" onclick="setSpeed(800)" id="spd-normal">&#9654; Normal</button>
        <button class="btn btn-sm" onclick="setSpeed(250)" id="spd-fast">&#9889; Fast</button>
        <button class="btn btn-sm" onclick="setSpeed(50)" id="spd-instant">&#x23E9; Instant</button>
        <button class="btn btn-sm" onclick="togglePause()" id="btn-pause">&#10074;&#10074; Pause</button>
    </div>
</div>

<!-- Diamond + Matchup Panel -->
<div class="card" style="margin-bottom:0.75rem; padding:1rem;">
    <div style="display:flex; align-items:center; justify-content:center; gap:2rem; flex-wrap:wrap;">
        
        <!-- Pitcher Info -->
        <div style="text-align:center; min-width:120px;">
            <div style="font-size:0.65rem; text-transform:uppercase; letter-spacing:1px; color:var(--text-muted); margin-bottom:2px;">Pitching</div>
            <div id="pitcher-name" style="font-family:'Oswald',sans-serif; font-size:1rem; color:var(--text-primary);">—</div>
            <div id="pitch-count" style="font-family:'Source Code Pro',monospace; font-size:0.7rem; color:var(--text-muted); margin-top:2px;">0 pitches</div>
        </div>
        
        <!-- Baseball Diamond SVG -->
        <div style="position:relative; width:140px; height:155px;">
            <svg viewBox="0 0 140 140" width="140" height="140">
                <!-- Diamond shape -->
                <polygon points="70,15 125,70 70,125 15,70" fill="none" stroke="rgba(255,255,255,0.12)" stroke-width="1.5"/>
                <!-- Base paths -->
                <line x1="70" y1="125" x2="125" y2="70" stroke="rgba(255,255,255,0.08)" stroke-width="8"/>
                <line x1="125" y1="70" x2="70" y2="15" stroke="rgba(255,255,255,0.08)" stroke-width="8"/>
                <line x1="70" y1="15" x2="15" y2="70" stroke="rgba(255,255,255,0.08)" stroke-width="8"/>
                <line x1="15" y1="70" x2="70" y2="125" stroke="rgba(255,255,255,0.08)" stroke-width="8"/>
                
                <!-- Home plate -->
                <polygon points="70,122 64,128 70,134 76,128" fill="rgba(255,255,255,0.5)"/>
                
                <!-- 1st base -->
                <rect id="base1" x="118" y="63" width="14" height="14" rx="2" transform="rotate(45,125,70)" fill="rgba(255,255,255,0.15)" stroke="rgba(255,255,255,0.3)" stroke-width="1"/>
                <!-- 2nd base -->
                <rect id="base2" x="63" y="8" width="14" height="14" rx="2" transform="rotate(45,70,15)" fill="rgba(255,255,255,0.15)" stroke="rgba(255,255,255,0.3)" stroke-width="1"/>
                <!-- 3rd base -->
                <rect id="base3" x="8" y="63" width="14" height="14" rx="2" transform="rotate(45,15,70)" fill="rgba(255,255,255,0.15)" stroke="rgba(255,255,255,0.3)" stroke-width="1"/>
                
                <!-- Runner dots (hidden by default) -->
                <circle id="runner1" cx="125" cy="70" r="6" fill="var(--gold)" opacity="0" style="transition: opacity 0.3s;"/>
                <circle id="runner2" cx="70" cy="15" r="6" fill="var(--gold)" opacity="0" style="transition: opacity 0.3s;"/>
                <circle id="runner3" cx="15" cy="70" r="6" fill="var(--gold)" opacity="0" style="transition: opacity 0.3s;"/>
            </svg>
            <!-- Runner name labels -->
            <div id="lbl1" style="position:absolute; right:-5px; top:50%; transform:translateY(-50%); font-size:0.55rem; color:var(--gold); font-family:'Source Code Pro',monospace; opacity:0; transition:opacity 0.3s; white-space:nowrap;"></div>
            <div id="lbl2" style="position:absolute; top:-5px; left:50%; transform:translateX(-50%); font-size:0.55rem; color:var(--gold); font-family:'Source Code Pro',monospace; opacity:0; transition:opacity 0.3s; white-space:nowrap;"></div>
            <div id="lbl3" style="position:absolute; left:-5px; top:50%; transform:translateY(-50%); font-size:0.55rem; color:var(--gold); font-family:'Source Code Pro',monospace; opacity:0; transition:opacity 0.3s; white-space:nowrap;"></div>
            
            <!-- Count Indicator (B-S-O) -->
            <div style="position:absolute; bottom:-8px; left:50%; transform:translateX(-50%); display:flex; flex-direction:column; gap:3px; background:rgba(0,0,0,0.4); border-radius:6px; padding:4px 8px;">
                <div style="display:flex; align-items:center; gap:3px;">
                    <span style="font-size:0.55rem; font-family:'Source Code Pro',monospace; color:#4caf50; width:10px;">B</span>
                    <div id="ball1" class="count-dot count-ball"></div>
                    <div id="ball2" class="count-dot count-ball"></div>
                    <div id="ball3" class="count-dot count-ball"></div>
                    <div id="ball4" class="count-dot count-ball"></div>
                </div>
                <div style="display:flex; align-items:center; gap:3px;">
                    <span style="font-size:0.55rem; font-family:'Source Code Pro',monospace; color:#f44336; width:10px;">S</span>
                    <div id="strike1" class="count-dot count-strike"></div>
                    <div id="strike2" class="count-dot count-strike"></div>
                    <div id="strike3" class="count-dot count-strike"></div>
                </div>
                <div style="display:flex; align-items:center; gap:3px;">
                    <span style="font-size:0.55rem; font-family:'Source Code Pro',monospace; color:var(--gold); width:10px;">O</span>
                    <div id="out1" class="count-dot count-out"></div>
                    <div id="out2" class="count-dot count-out"></div>
                    <div id="out3" class="count-dot count-out"></div>
                </div>
            </div>
        </div>
        
        <!-- Batter Info -->
        <div style="text-align:center; min-width:120px;">
            <div style="font-size:0.65rem; text-transform:uppercase; letter-spacing:1px; color:var(--text-muted); margin-bottom:2px;">At Bat</div>
            <div id="batter-name" style="font-family:'Oswald',sans-serif; font-size:1rem; color:var(--text-primary);">—</div>
        </div>
    </div>
</div>

<!-- Current Play Display (newest on top) -->
<div class="card" style="overflow:hidden;">
    <div class="card-header">&#127918; Play-by-Play</div>
    <div id="pbp-feed" style="max-height:400px; overflow-y:auto; display:flex; flex-direction:column-reverse;">
        <div id="pbp-inner">
            <div class="pbp-play visible inning" style="text-align:center;">Game is starting...</div>
        </div>
    </div>
</div>

<div style="text-align:center; margin-top:1rem;">
    <a href="/game/{{ game.id }}" class="btn" id="box-link" style="display:none;">&#128202; View Full Box Score</a>
</div>

<style>
    #pbp-feed { scrollbar-width:thin; scrollbar-color:var(--border) transparent; }
    #pbp-inner { display:flex; flex-direction:column-reverse; }
    .pbp-play { padding:0.5rem 0.75rem; border-bottom:1px solid rgba(255,255,255,0.04); font-size:0.85rem; opacity:0; transform:translateY(-8px); transition:opacity 0.25s, transform 0.25s; }
    .pbp-play.visible { opacity:1; transform:translateY(0); }
    .pbp-play.inning { background:rgba(255,255,255,0.03); font-family:'Oswald',sans-serif; font-size:0.8rem; color:var(--gold); text-transform:uppercase; letter-spacing:1px; text-align:center; }
    .pbp-play.hr { background:rgba(255,200,0,0.08); color:var(--gold); font-weight:600; }
    .pbp-play.walkoff { background:rgba(255,200,0,0.12); color:var(--gold); font-weight:700; font-size:1rem; }
    .pbp-play.score { background:rgba(76,175,80,0.06); }
    .pbp-play.pitch { color:var(--text-muted); font-size:0.8rem; padding:0.3rem 0.75rem; font-family:'Source Code Pro',monospace; }
    .pbp-play.at-bat { color:var(--text-secondary); font-weight:500; border-top:1px solid rgba(255,255,255,0.06); padding-top:0.6rem; margin-top:0.2rem; }
    .pbp-play.pitching-change { color:var(--accent); font-style:italic; }
    .pbp-play.commentary { color:var(--text-muted); font-style:italic; font-size:0.8rem; }
    .pbp-play.strikeout { color:#e57373; }
    .pbp-play.out { color:var(--text-muted); }
    .pbp-play.steal { color:var(--accent); }
    .pbp-play.caught { color:#e57373; }
    
    .base-active { fill: var(--gold) !important; opacity: 1 !important; }
    .base-lit { fill: var(--gold) !important; stroke: var(--gold) !important; }
    
    .count-dot { width:7px; height:7px; border-radius:50%; border:1px solid rgba(255,255,255,0.25); background:transparent; transition:background 0.15s; }
    .count-dot.lit.count-ball { background:#4caf50; border-color:#4caf50; }
    .count-dot.lit.count-strike { background:#f44336; border-color:#f44336; }
    .count-dot.lit.count-out { background:var(--gold); border-color:var(--gold); }
</style>

<script>
const plays = {{ play_log_json|safe }};
let idx = 0, speed = 800, paused = false, outs = 0;
let homeScore = 0, awayScore = 0, currentInning = 1, currentHalf = 'top';
let curBatter = null, curPitcher = null;
let balls = 0, strikes = 0, pitchCount = 0;
const inner = document.getElementById('pbp-inner');
const awayEl = document.getElementById('away-score');
const homeEl = document.getElementById('home-score');
const inningEl = document.getElementById('live-inning');
const outsEl = document.getElementById('live-outs');
const statusEl = document.getElementById('live-status');
const batterEl = document.getElementById('batter-name');
const pitcherEl = document.getElementById('pitcher-name');
const pitchCountEl = document.getElementById('pitch-count');

function flashScore(el) {
    el.classList.remove('flash');
    void el.offsetWidth;
    el.classList.add('flash');
}

function setSpeed(s) {
    speed = s;
    document.querySelectorAll('[id^="spd-"]').forEach(b => b.classList.remove('btn-gold'));
    if (s === 2000) document.getElementById('spd-slow').classList.add('btn-gold');
    else if (s === 800) document.getElementById('spd-normal').classList.add('btn-gold');
    else if (s === 250) document.getElementById('spd-fast').classList.add('btn-gold');
    else document.getElementById('spd-instant').classList.add('btn-gold');
}

function togglePause() {
    paused = !paused;
    document.getElementById('btn-pause').innerHTML = paused ? '&#9654; Play' : '&#10074;&#10074; Pause';
    if (!paused) showNext();
}

function ordinal(n) {
    const s = ['th','st','nd','rd'], v = n % 100;
    return n + (s[(v-20)%10] || s[v] || s[0]);
}

function updateDiamond(p) {
    // Update batter/pitcher names
    if (p.bn) { curBatter = p.bn; batterEl.textContent = p.bn; }
    if (p.pn) { curPitcher = p.pn; pitcherEl.textContent = p.pn; }
    
    // Update bases if data present
    if (p.b1 !== undefined) {
        const r1 = document.getElementById('runner1');
        const r2 = document.getElementById('runner2');
        const r3 = document.getElementById('runner3');
        const base1 = document.getElementById('base1');
        const base2 = document.getElementById('base2');
        const base3 = document.getElementById('base3');
        const l1 = document.getElementById('lbl1');
        const l2 = document.getElementById('lbl2');
        const l3 = document.getElementById('lbl3');
        
        if (p.b1) { r1.style.opacity='1'; base1.classList.add('base-lit'); l1.textContent=p.b1; l1.style.opacity='1'; }
        else { r1.style.opacity='0'; base1.classList.remove('base-lit'); l1.style.opacity='0'; }
        if (p.b2) { r2.style.opacity='1'; base2.classList.add('base-lit'); l2.textContent=p.b2; l2.style.opacity='1'; }
        else { r2.style.opacity='0'; base2.classList.remove('base-lit'); l2.style.opacity='0'; }
        if (p.b3) { r3.style.opacity='1'; base3.classList.add('base-lit'); l3.textContent=p.b3; l3.style.opacity='1'; }
        else { r3.style.opacity='0'; base3.classList.remove('base-lit'); l3.style.opacity='0'; }
    }
    
    // Update out dots
    const o1 = document.getElementById('out1');
    const o2 = document.getElementById('out2');
    const o3 = document.getElementById('out3');
    o1.classList.toggle('lit', outs >= 1);
    o2.classList.toggle('lit', outs >= 2);
    o3.classList.toggle('lit', outs >= 3);
    
    // Update ball dots
    for (let i = 1; i <= 4; i++) {
        document.getElementById('ball' + i).classList.toggle('lit', balls >= i);
    }
    // Update strike dots
    for (let i = 1; i <= 3; i++) {
        document.getElementById('strike' + i).classList.toggle('lit', strikes >= i);
    }
    
    // Update pitch count
    pitchCountEl.textContent = pitchCount + ' pitch' + (pitchCount !== 1 ? 'es' : '');
}

function showNext() {
    if (paused || idx >= plays.length) {
        if (idx >= plays.length) gameOver();
        return;
    }
    
    const p = plays[idx];
    idx++;
    
    // Update inning tracker
    if (p.e === 'inning_start') {
        currentInning = p.i;
        currentHalf = p.h;
        outs = 0;
        balls = 0; strikes = 0;
        const arrow = p.h === 'top' ? '&#9650;' : '&#9660;';
        inningEl.innerHTML = arrow + ' ' + ordinal(p.i);
        outsEl.textContent = '0 out';
        statusEl.innerHTML = '&#9679; LIVE — ' + (p.h === 'top' ? 'Top' : 'Bot') + ' ' + ordinal(p.i);
    }
    
    // Reset count on new at-bat
    if (p.e === 'at_bat_start') {
        balls = 0; strikes = 0;
    }
    
    // Track count from pitch events
    if (p.e === 'pitch') {
        pitchCount++;
        const t = p.t;
        const ballMatch = t.match(/Ball (\\d)/);
        const strikeMatch = t.match(/Strike (\\d)/);
        const countMatch = t.match(/(\\d)-(\\d)\\.$/);
        if (ballMatch) { balls = parseInt(ballMatch[1]); }
        else if (strikeMatch) { strikes = parseInt(strikeMatch[1]); }
        else if (countMatch) { balls = parseInt(countMatch[1]); strikes = parseInt(countMatch[2]); }
    }
    
    // Outcome events count as a pitch too, then reset count
    if (['strikeout','walk','hbp','single','double','triple','home_run','out','double_play','sac_fly'].includes(p.e)) {
        pitchCount++;
        balls = 0; strikes = 0;
    }
    
    // Reset pitch count on pitching change
    if (p.e === 'pitching_change') {
        pitchCount = 0;
    }
    
    // Track outs from event type
    if (['strikeout','out','sac_fly','caught_stealing'].includes(p.e)) {
        outs = Math.min(3, outs + 1);
        outsEl.textContent = outs + ' out' + (outs !== 1 ? 's' : '');
    } else if (p.e === 'double_play') {
        outs = Math.min(3, outs + 2);
        outsEl.textContent = outs + ' out' + (outs !== 1 ? 's' : '');
    }
    
    // Track score changes
    if (p.r && p.r > 0) {
        if (currentHalf === 'top') {
            awayScore += p.r;
            awayEl.textContent = awayScore;
            flashScore(awayEl);
        } else {
            homeScore += p.r;
            homeEl.textContent = homeScore;
            flashScore(homeEl);
        }
    }
    
    // Update the diamond visual
    updateDiamond(p);
    
    // Create play element — INSERT AT TOP (prepend)
    const div = document.createElement('div');
    let cls = 'pbp-play';
    if (p.e === 'inning_start') cls += ' inning';
    else if (p.e === 'home_run') cls += ' hr';
    else if (p.e === 'walkoff') cls += ' walkoff';
    else if (p.e === 'pitch') cls += ' pitch';
    else if (p.e === 'at_bat_start') cls += ' at-bat';
    else if (p.e === 'commentary') cls += ' commentary';
    else if (p.e === 'stolen_base') cls += ' steal';
    else if (p.e === 'caught_stealing') cls += ' caught';
    else if (p.e === 'pitching_change') cls += ' pitching-change';
    else if (p.r && p.r > 0) cls += ' score';
    else if (p.e === 'strikeout') cls += ' strikeout';
    else if (['out','double_play','groundout','flyout','lineout','pop_out','foul_out'].includes(p.e)) cls += ' out';
    div.className = cls;
    div.textContent = p.t;
    
    // Prepend — newest plays appear at the top
    inner.prepend(div);
    
    // Animate in
    requestAnimationFrame(() => {
        requestAnimationFrame(() => { div.classList.add('visible'); });
    });
    
    // Keep feed from getting too long (trim old plays)
    while (inner.children.length > 60) {
        inner.removeChild(inner.lastChild);
    }
    
    // Determine delay for next play
    let delay = speed;
    if (p.e === 'pitch') delay = speed * 0.4;
    else if (p.e === 'at_bat_start') delay = speed * 0.6;
    else if (p.e === 'commentary') delay = speed * 0.8;
    else if (p.e === 'inning_start') delay = speed * 1.5;
    else if (p.e === 'home_run') delay = speed * 2.5;
    else if (p.e === 'walkoff') delay = speed * 3;
    else if (p.e === 'pitching_change') delay = speed * 1.2;
    else if (p.r && p.r > 0) delay = speed * 1.5;
    else if (p.e === 'stolen_base' || p.e === 'caught_stealing') delay = speed * 1.2;
    
    setTimeout(showNext, delay);
}

function gameOver() {
    statusEl.innerHTML = '&#9745; FINAL';
    statusEl.style.color = 'var(--text-primary)';
    awayEl.textContent = {{ game.away_score }};
    homeEl.textContent = {{ game.home_score }};
    
    const winner = {{ game.home_score }} > {{ game.away_score }} ? '{{ game.home_name }}' : '{{ game.away_name }}';
    const div = document.createElement('div');
    div.className = 'pbp-play visible';
    div.style.cssText = 'text-align:center; font-family:Oswald,sans-serif; font-size:1.2rem; color:var(--gold); padding:1rem; letter-spacing:2px;';
    div.textContent = 'FINAL: ' + winner + ' Win, {{ game.away_score }}-{{ game.home_score }}';
    inner.prepend(div);
    
    document.getElementById('box-link').style.display = 'inline-block';
}

// Start after brief delay
setTimeout(showNext, 1500);
</script>
'''


GAME_DETAIL_CONTENT = '''
<a href="/season" style="color:var(--text-secondary); font-size:0.9rem;">&larr; Back to Season</a>

<!-- Scoreboard -->
<div class="card" style="margin-top:1rem; margin-bottom:1.5rem;">
    {% if game.headline %}
    <div style="font-family:'Oswald',sans-serif; font-size:1.2rem; color:var(--gold); text-transform:uppercase; letter-spacing:1px; margin-bottom:1rem;">
        {{ game.headline }}
    </div>
    {% endif %}
    
    <div style="display:flex; justify-content:center; align-items:center; gap:3rem; padding:1.5rem 0;">
        <div style="text-align:center;">
            <div style="font-family:'Oswald',sans-serif; font-size:1.5rem; text-transform:uppercase; letter-spacing:2px;
                        color:{{ 'var(--green)' if game.away_score > game.home_score else 'var(--text-secondary)' }};">
                {{ game.away_name }}
            </div>
            <div style="font-family:'Source Code Pro',monospace; font-size:3rem; font-weight:700;
                        color:{{ 'var(--text-primary)' if game.away_score > game.home_score else 'var(--text-muted)' }};">
                {{ game.away_score }}
            </div>
        </div>
        <div style="font-family:'Oswald',sans-serif; color:var(--text-muted); font-size:1.5rem;">@</div>
        <div style="text-align:center;">
            <div style="font-family:'Oswald',sans-serif; font-size:1.5rem; text-transform:uppercase; letter-spacing:2px;
                        color:{{ 'var(--green)' if game.home_score > game.away_score else 'var(--text-secondary)' }};">
                {{ game.home_name }}
            </div>
            <div style="font-family:'Source Code Pro',monospace; font-size:3rem; font-weight:700;
                        color:{{ 'var(--text-primary)' if game.home_score > game.away_score else 'var(--text-muted)' }};">
                {{ game.home_score }}
            </div>
        </div>
    </div>
    <div style="text-align:center; color:var(--text-muted); font-size:0.85rem;">
        Day {{ game.game_day }} &bull; {{ game.innings }} innings &bull; Final
    </div>
    
    {% if home_achievement or away_achievement %}
    <div style="text-align:center; margin-top:0.8rem;">
        {% if away_achievement %}
        <span style="display:inline-block; padding:4px 14px; border-radius:4px; font-family:'Oswald',sans-serif; font-size:0.85rem; font-weight:700; letter-spacing:1px; margin:0 4px;
            {% if away_achievement == 'PERFECT GAME' %}background:linear-gradient(135deg,#d4a843,#fff); color:#1a1a2e;
            {% elif away_achievement == 'NO-HITTER' %}background:rgba(255,77,79,0.25); color:#ff4d4f;
            {% elif away_achievement == 'CG SHUTOUT' %}background:rgba(82,196,26,0.2); color:var(--green);
            {% elif away_achievement == 'COMPLETE GAME' %}background:rgba(212,168,67,0.2); color:var(--gold);
            {% elif away_achievement == 'COMBINED SHUTOUT' %}background:rgba(138,43,226,0.15); color:#ba68c8;
            {% endif %}">{{ game.away_abbr }} {{ away_achievement }}</span>
        {% endif %}
        {% if home_achievement %}
        <span style="display:inline-block; padding:4px 14px; border-radius:4px; font-family:'Oswald',sans-serif; font-size:0.85rem; font-weight:700; letter-spacing:1px; margin:0 4px;
            {% if home_achievement == 'PERFECT GAME' %}background:linear-gradient(135deg,#d4a843,#fff); color:#1a1a2e;
            {% elif home_achievement == 'NO-HITTER' %}background:rgba(255,77,79,0.25); color:#ff4d4f;
            {% elif home_achievement == 'CG SHUTOUT' %}background:rgba(82,196,26,0.2); color:var(--green);
            {% elif home_achievement == 'COMPLETE GAME' %}background:rgba(212,168,67,0.2); color:var(--gold);
            {% elif home_achievement == 'COMBINED SHUTOUT' %}background:rgba(138,43,226,0.15); color:#ba68c8;
            {% endif %}">{{ game.home_abbr }} {{ home_achievement }}</span>
        {% endif %}
    </div>
    {% endif %}
</div>

<!-- Line Score -->
{% if inning_scores %}
<div class="card" style="margin-bottom:1.5rem; overflow-x:auto;">
    <table class="stats-table" style="min-width:100%; text-align:center;">
        <tr>
            <th style="text-align:left; min-width:60px;"></th>
            {% for i in range(1, inning_scores.away|length + 1) %}
            <th style="min-width:28px; font-size:0.75rem; color:var(--text-muted);">{{ i }}</th>
            {% endfor %}
            <th style="min-width:32px; border-left:2px solid var(--border); font-weight:700;">R</th>
            <th style="min-width:32px;">H</th>
            <th style="min-width:32px;">E</th>
        </tr>
        <tr style="{{ 'font-weight:700; color:var(--text-primary);' if game.away_score > game.home_score else 'color:var(--text-secondary);' }}">
            <td style="text-align:left; font-family:'Oswald',sans-serif; font-size:0.85rem; letter-spacing:1px;">{{ game.away_abbr }}</td>
            {% for s in inning_scores.away %}
            <td style="font-family:'Source Code Pro',monospace; font-size:0.85rem; {{ 'color:var(--gold); font-weight:700;' if s > 0 else '' }}">{{ s }}</td>
            {% endfor %}
            <td style="border-left:2px solid var(--border); font-family:'Source Code Pro',monospace; font-size:0.95rem; font-weight:700;">{{ game.away_score }}</td>
            <td style="font-family:'Source Code Pro',monospace; font-size:0.85rem;">{{ away_batting|sum(attribute='hits') }}</td>
            <td style="font-family:'Source Code Pro',monospace; font-size:0.85rem;">0</td>
        </tr>
        <tr style="{{ 'font-weight:700; color:var(--text-primary);' if game.home_score > game.away_score else 'color:var(--text-secondary);' }}">
            <td style="text-align:left; font-family:'Oswald',sans-serif; font-size:0.85rem; letter-spacing:1px;">{{ game.home_abbr }}</td>
            {% for s in inning_scores.home %}
            <td style="font-family:'Source Code Pro',monospace; font-size:0.85rem; {{ 'color:var(--gold); font-weight:700;' if s > 0 else '' }}">{{ s }}</td>
            {% endfor %}
            {% if inning_scores.home|length < inning_scores.away|length %}
            <td style="font-family:'Source Code Pro',monospace; font-size:0.85rem; color:var(--text-muted);">X</td>
            {% endif %}
            <td style="border-left:2px solid var(--border); font-family:'Source Code Pro',monospace; font-size:0.95rem; font-weight:700;">{{ game.home_score }}</td>
            <td style="font-family:'Source Code Pro',monospace; font-size:0.85rem;">{{ home_batting|sum(attribute='hits') }}</td>
            <td style="font-family:'Source Code Pro',monospace; font-size:0.85rem;">0</td>
        </tr>
    </table>
</div>
{% endif %}

<div class="tabs">
    <div class="tab active" onclick="showGTab('box')">Box Score</div>
    <div class="tab" onclick="showGTab('pbp')">Play-by-Play ({{ play_log|length }})</div>
</div>

<!-- Box Score -->
<div id="gtab-box">
<div class="grid-2">
    <!-- Away Batting -->
    <div class="card">
        <div class="card-header">{{ game.away_name }} Batting</div>
        <table class="stats-table">
            <tr><th>#</th><th>Name</th><th>Pos</th><th>AB</th><th>R</th><th>H</th><th>2B</th><th>3B</th><th>HR</th><th>RBI</th><th>BB</th><th>SO</th></tr>
            {% for b in away_batting %}
            <tr>
                <td>{{ b.batting_order }}</td>
                <td><a href="/player/{{ b.player_id }}" class="player-name">{{ b.first_name[0] }}. {{ b.last_name }}</a></td>
                <td><span class="badge badge-pos" style="font-size:0.65rem;">{{ b.position }}</span></td>
                <td>{{ b.at_bats }}</td>
                <td>{{ b.runs }}</td>
                <td>{{ b.hits }}</td>
                <td>{{ b.doubles }}</td>
                <td>{{ b.triples }}</td>
                <td style="{{ 'color:var(--gold); font-weight:700;' if b.home_runs > 0 else '' }}">{{ b.home_runs }}</td>
                <td>{{ b.rbi }}</td>
                <td>{{ b.walks }}</td>
                <td>{{ b.strikeouts }}</td>
            </tr>
            {% endfor %}
        </table>
    </div>
    
    <!-- Home Batting -->
    <div class="card">
        <div class="card-header">{{ game.home_name }} Batting</div>
        <table class="stats-table">
            <tr><th>#</th><th>Name</th><th>Pos</th><th>AB</th><th>R</th><th>H</th><th>2B</th><th>3B</th><th>HR</th><th>RBI</th><th>BB</th><th>SO</th></tr>
            {% for b in home_batting %}
            <tr>
                <td>{{ b.batting_order }}</td>
                <td><a href="/player/{{ b.player_id }}" class="player-name">{{ b.first_name[0] }}. {{ b.last_name }}</a></td>
                <td><span class="badge badge-pos" style="font-size:0.65rem;">{{ b.position }}</span></td>
                <td>{{ b.at_bats }}</td>
                <td>{{ b.runs }}</td>
                <td>{{ b.hits }}</td>
                <td>{{ b.doubles }}</td>
                <td>{{ b.triples }}</td>
                <td style="{{ 'color:var(--gold); font-weight:700;' if b.home_runs > 0 else '' }}">{{ b.home_runs }}</td>
                <td>{{ b.rbi }}</td>
                <td>{{ b.walks }}</td>
                <td>{{ b.strikeouts }}</td>
            </tr>
            {% endfor %}
        </table>
    </div>
    
    <!-- Away Pitching -->
    <div class="card">
        <div class="card-header">{{ game.away_name }} Pitching
        {% if away_achievement %}<span style="float:right; font-size:0.7rem; padding:2px 8px; border-radius:3px; font-weight:700; letter-spacing:1px;
            {% if away_achievement == 'PERFECT GAME' %}background:linear-gradient(135deg,#d4a843,#fff); color:#1a1a2e;
            {% elif away_achievement == 'NO-HITTER' %}background:rgba(255,77,79,0.2); color:#ff4d4f;
            {% elif away_achievement == 'CG SHUTOUT' %}background:rgba(82,196,26,0.15); color:var(--green);
            {% elif away_achievement == 'COMPLETE GAME' %}background:rgba(212,168,67,0.15); color:var(--gold);
            {% elif away_achievement == 'COMBINED SHUTOUT' %}background:rgba(138,43,226,0.12); color:var(--purple);
            {% endif %}">{{ away_achievement }}</span>{% endif %}
        </div>
        <table class="stats-table">
            <tr><th>Name</th><th>IP</th><th>H</th><th>R</th><th>ER</th><th>BB</th><th>SO</th><th>HR</th><th>Dec</th></tr>
            {% for p in away_pitching %}
            <tr>
                <td><a href="/player/{{ p.player_id }}" class="player-name">{{ p.first_name[0] }}. {{ p.last_name }}</a></td>
                <td>{{ format_ip(p.innings_pitched_outs) }}</td>
                <td>{{ p.hits_allowed }}</td>
                <td>{{ p.runs_allowed }}</td>
                <td>{{ p.earned_runs }}</td>
                <td>{{ p.walks }}</td>
                <td>{{ p.strikeouts }}</td>
                <td>{{ p.home_runs_allowed }}</td>
                <td style="font-weight:700; color:{{ 'var(--green)' if p.decision == 'W' else 'var(--red)' if p.decision == 'L' else 'var(--gold)' if p.decision == 'S' else 'var(--text-muted)' }};">
                    {{ p.decision or '' }}
                </td>
            </tr>
            {% endfor %}
        </table>
    </div>
    
    <!-- Home Pitching -->
    <div class="card">
        <div class="card-header">{{ game.home_name }} Pitching
        {% if home_achievement %}<span style="float:right; font-size:0.7rem; padding:2px 8px; border-radius:3px; font-weight:700; letter-spacing:1px;
            {% if home_achievement == 'PERFECT GAME' %}background:linear-gradient(135deg,#d4a843,#fff); color:#1a1a2e;
            {% elif home_achievement == 'NO-HITTER' %}background:rgba(255,77,79,0.2); color:#ff4d4f;
            {% elif home_achievement == 'CG SHUTOUT' %}background:rgba(82,196,26,0.15); color:var(--green);
            {% elif home_achievement == 'COMPLETE GAME' %}background:rgba(212,168,67,0.15); color:var(--gold);
            {% elif home_achievement == 'COMBINED SHUTOUT' %}background:rgba(138,43,226,0.12); color:var(--purple);
            {% endif %}">{{ home_achievement }}</span>{% endif %}
        </div>
        <table class="stats-table">
            <tr><th>Name</th><th>IP</th><th>H</th><th>R</th><th>ER</th><th>BB</th><th>SO</th><th>HR</th><th>Dec</th></tr>
            {% for p in home_pitching %}
            <tr>
                <td><a href="/player/{{ p.player_id }}" class="player-name">{{ p.first_name[0] }}. {{ p.last_name }}</a></td>
                <td>{{ format_ip(p.innings_pitched_outs) }}</td>
                <td>{{ p.hits_allowed }}</td>
                <td>{{ p.runs_allowed }}</td>
                <td>{{ p.earned_runs }}</td>
                <td>{{ p.walks }}</td>
                <td>{{ p.strikeouts }}</td>
                <td>{{ p.home_runs_allowed }}</td>
                <td style="font-weight:700; color:{{ 'var(--green)' if p.decision == 'W' else 'var(--red)' if p.decision == 'L' else 'var(--gold)' if p.decision == 'S' else 'var(--text-muted)' }};">
                    {{ p.decision or '' }}
                </td>
            </tr>
            {% endfor %}
        </table>
    </div>
</div>
</div>

<!-- Play-by-Play -->
<div id="gtab-pbp" style="display:none;">
<div class="card">
    <div class="card-header">Play-by-Play</div>
    {% if play_log %}
    <div style="max-height:700px; overflow-y:auto;">
        {% for p in play_log %}
        <div style="padding:{{ '0.15rem 0.8rem 0.15rem 2.5rem; font-size:0.78rem; color:var(--text-muted); font-family:Source Code Pro,monospace; border-bottom:none;' if p.e == 'pitch' else '0.4rem 0.8rem; border-bottom:1px solid var(--border); font-size:0.85rem;' }}
                    {{ 'background:rgba(212,168,67,0.06); font-weight:700; color:var(--gold); text-align:center; font-family:Oswald,sans-serif; letter-spacing:1px;' if p.e == 'inning_start' else '' }}
                    {{ 'color:var(--gold); font-weight:700; font-size:1.05rem; background:rgba(212,168,67,0.08);' if p.e == 'home_run' else '' }}
                    {{ 'color:var(--green); font-weight:700; font-size:1.1rem; text-align:center; background:rgba(63,185,80,0.08);' if p.e == 'walkoff' else '' }}
                    {{ 'color:var(--text-primary); font-weight:500; border-top:1px solid rgba(255,255,255,0.04); padding-top:0.6rem; margin-top:0.2rem;' if p.e == 'at_bat_start' else '' }}
                    {{ 'color:var(--text-muted); font-style:italic; text-align:center; border-bottom:none;' if p.e == 'commentary' else '' }}
                    {{ 'color:#88ccbb; font-weight:500;' if p.e == 'stolen_base' else '' }}
                    {{ 'color:#cc8866;' if p.e == 'caught_stealing' else '' }}
                    {{ 'color:var(--text-secondary); font-style:italic; background:rgba(255,255,255,0.02);' if p.e == 'pitching_change' else '' }}
                    {{ 'color:var(--green); font-weight:500;' if p.e not in ('pitch','inning_start','home_run','walkoff','at_bat_start','commentary','stolen_base','caught_stealing','pitching_change','strikeout','out','double_play') and p.r|default(0) > 0 else '' }}
                    {{ 'color:#cc6666;' if p.e == 'strikeout' else '' }}
                    {{ 'color:var(--text-muted);' if p.e in ('out','double_play') else '' }}">
            {{ p.t }}
        </div>
        {% endfor %}
    </div>
    {% else %}
    <div class="empty-state">
        <p>No play-by-play available for quick-simmed games.</p>
        <p style="font-size:0.8rem; color:var(--text-muted);">Use the "Watch" button on the season page to get full play-by-play.</p>
    </div>
    {% endif %}
</div>
</div>

<script>
function showGTab(tab) {
    document.getElementById('gtab-box').style.display = tab === 'box' ? '' : 'none';
    document.getElementById('gtab-pbp').style.display = tab === 'pbp' ? '' : 'none';
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    event.target.classList.add('active');
}
</script>
'''


# =========================================================================
# AWARDS
# =========================================================================
@app.route('/awards')
def awards_page():
    conn = get_db()
    season = get_current_season(conn)
    
    # Get all seasons with awards
    seasons_list = conn.execute('SELECT * FROM seasons ORDER BY year DESC').fetchall()
    
    # Get selected season or current
    sel_year = request.args.get('year', type=int)
    sel_season = None
    if sel_year:
        sel_season = conn.execute('SELECT * FROM seasons WHERE year = ?', (sel_year,)).fetchone()
    if not sel_season and season:
        sel_season = season
    
    awards = []
    if sel_season:
        awards = get_season_awards(conn, sel_season['id'])
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', AWARDS_CONTENT
    ), page='awards', title='Awards',
       season=season, sel_season=sel_season, seasons_list=seasons_list,
       awards=awards, AWARD_NAMES=AWARD_NAMES)


AWARDS_CONTENT = '''
<div class="page-header">
    <h1>Season Awards</h1>
    <div style="margin-top:0.5rem;">
        <form style="display:inline;">
            <select name="year" onchange="this.form.submit()" style="background:var(--bg-card); color:var(--text-primary); border:1px solid var(--border); padding:0.4rem 0.8rem; border-radius:4px; font-family:inherit;">
                {% for s in seasons_list %}
                <option value="{{ s.year }}" {{ 'selected' if sel_season and s.year == sel_season.year else '' }}>{{ s.year }} Season</option>
                {% endfor %}
            </select>
        </form>
    </div>
</div>

{% if awards %}
<div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(320px, 1fr)); gap:1rem;">
    {% for a in awards %}
    <div class="card" style="border-left:3px solid var(--gold);">
        <div style="font-size:0.75rem; color:var(--gold); text-transform:uppercase; letter-spacing:1px; margin-bottom:0.5rem;">
            &#127942; {{ AWARD_NAMES.get(a.award_type, a.award_type|replace('_',' ')|title) }}
        </div>
        {% if a.first_name %}
        <div style="font-family:'Oswald',sans-serif; font-size:1.3rem;">
            <a href="/player/{{ a.player_id }}" style="color:var(--text-primary);">{{ a.first_name }} {{ a.last_name }}</a>
        </div>
        <div style="color:var(--text-secondary); font-size:0.85rem;">
            {{ a.position }} &bull; {{ a.team_name or '' }}
        </div>
        {% elif a.team_name %}
        <div style="font-family:'Oswald',sans-serif; font-size:1.3rem; color:var(--text-primary);">{{ a.team_name }}</div>
        {% endif %}
    </div>
    {% endfor %}
</div>
{% else %}
<div class="card"><div class="empty-state">No awards yet for this season. Awards are given at the end of the regular season.</div></div>
{% endif %}
'''


# =========================================================================
# HALL OF FAME
# =========================================================================
@app.route('/hall-of-fame')
def hof_page():
    conn = get_db()
    season = get_current_season(conn)
    
    hof_members = get_hall_of_fame(conn)
    
    # Get career stats for each HOF member
    hof_data = []
    for m in hof_members:
        is_pitcher = m['position'] in ('SP', 'RP', 'CL')
        if is_pitcher:
            totals = get_career_totals_pitching(conn, m['id'])
        else:
            totals = get_career_totals_batting(conn, m['id'])
        hof_data.append({**dict(m), 'is_pitcher': is_pitcher, 'totals': dict(totals) if totals else {}})
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', HOF_CONTENT
    ), page='hof', title='Hall of Fame',
       season=season, hof_data=hof_data, format_ip=format_ip)


HOF_CONTENT = '''
<div class="page-header">
    <h1>&#127942; Hall of Fame</h1>
    <p>{{ hof_data|length }} inducted member{{ 's' if hof_data|length != 1 else '' }}</p>
</div>

{% if hof_data %}
<div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(380px, 1fr)); gap:1rem;">
    {% for m in hof_data %}
    <div class="card" style="border:1px solid var(--gold); background:rgba(212,168,67,0.03);">
        <div style="display:flex; justify-content:space-between; align-items:flex-start;">
            <div>
                <div style="font-family:'Oswald',sans-serif; font-size:1.4rem; color:var(--gold);">
                    <a href="/player/{{ m.id }}" style="color:var(--gold);">{{ m.first_name }} {{ m.last_name }}</a>
                </div>
                <div style="color:var(--text-secondary); font-size:0.85rem;">
                    {{ m.position }} &bull; {{ m.last_team or 'Unknown' }}
                    &bull; {{ m.debut_season }}&ndash;{{ m.retirement_season or '?' }}
                </div>
            </div>
            <div style="text-align:right;">
                <div style="font-size:0.75rem; color:var(--text-muted);">Inducted</div>
                <div style="color:var(--gold); font-weight:600;">{{ m.induction_year }}</div>
            </div>
        </div>
        {% if m.totals %}
        <div style="margin-top:0.75rem; font-family:'Source Code Pro',monospace; font-size:0.8rem; color:var(--text-secondary); line-height:1.8;">
            {% if m.is_pitcher %}
            {{ m.totals.get('seasons', 0) }} seasons &bull;
            {{ m.totals.get('wins', 0) }}-{{ m.totals.get('losses', 0) }} W-L &bull;
            {{ '%.2f' | format(m.totals.get('era', 0)) }} ERA &bull;
            {{ m.totals.get('strikeouts', 0) }} K &bull;
            {{ m.totals.get('saves', 0) }} SV
            {% else %}
            {{ m.totals.get('seasons', 0) }} seasons &bull;
            .{{ '%03d' | format((m.totals.get('avg', 0) * 1000)|int) }} AVG &bull;
            {{ m.totals.get('hits', 0) }} H &bull;
            {{ m.totals.get('home_runs', 0) }} HR &bull;
            {{ m.totals.get('rbi', 0) }} RBI &bull;
            {{ m.totals.get('runs', 0) }} R
            {% endif %}
        </div>
        {% endif %}
    </div>
    {% endfor %}
</div>
{% else %}
<div class="card" style="text-align:center; padding:3rem;">
    <div style="font-size:3rem; margin-bottom:1rem;">&#127942;</div>
    <h2 style="font-family:'Oswald',sans-serif; color:var(--text-secondary);">The Hall Awaits</h2>
    <p style="color:var(--text-muted); margin-top:0.5rem;">
        Players are inducted after retirement based on career milestones.<br>
        Play through multiple seasons to see legends emerge.
    </p>
</div>
{% endif %}
'''


# =========================================================================
# SEASON HISTORY
# =========================================================================
@app.route('/history')
def history_page():
    conn = get_db()
    season = get_current_season(conn)
    
    past_seasons = get_all_seasons_history(conn)
    
    # Get awards for each past season, preprocessed
    history = []
    for ps in past_seasons:
        awards = get_season_awards(conn, ps['id'])
        row = dict(ps)
        row['gl_mvp'] = next((a for a in awards if a['award_type'] == 'mvp_gl'), None)
        row['sl_mvp'] = next((a for a in awards if a['award_type'] == 'mvp_sl'), None)
        row['gl_cy'] = next((a for a in awards if a['award_type'] == 'cy_young_gl'), None)
        row['sl_cy'] = next((a for a in awards if a['award_type'] == 'cy_young_sl'), None)
        history.append(row)
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', HISTORY_CONTENT
    ), page='history', title='League History', season=season, history=history)


HISTORY_CONTENT = '''
<div class="page-header">
    <h1>League History</h1>
    <p>{{ history|length }} completed season{{ 's' if history|length != 1 else '' }}</p>
</div>

{% if history %}
<div class="card">
    <div style="overflow-x:auto;">
    <table class="stats-table">
        <tr>
            <th>Year</th>
            <th>&#127942; Champion</th>
            <th>GL MVP</th>
            <th>SL MVP</th>
            <th>GL Cy Young</th>
            <th>SL Cy Young</th>
        </tr>
        {% for h in history %}
        <tr>
            <td style="color:var(--gold); font-weight:700;"><a href="/awards?year={{ h.year }}" style="color:var(--gold);">{{ h.year }}</a></td>
            <td style="font-weight:600;">{{ h.champion or '—' }}</td>
            <td>{% if h.gl_mvp %}<a href="/player/{{ h.gl_mvp.player_id }}" class="player-name">{{ h.gl_mvp.first_name[0] }}. {{ h.gl_mvp.last_name }}</a> <span style="color:var(--text-muted); font-size:0.8rem;">({{ h.gl_mvp.team_abbr }})</span>{% else %}—{% endif %}</td>
            <td>{% if h.sl_mvp %}<a href="/player/{{ h.sl_mvp.player_id }}" class="player-name">{{ h.sl_mvp.first_name[0] }}. {{ h.sl_mvp.last_name }}</a> <span style="color:var(--text-muted); font-size:0.8rem;">({{ h.sl_mvp.team_abbr }})</span>{% else %}—{% endif %}</td>
            <td>{% if h.gl_cy %}<a href="/player/{{ h.gl_cy.player_id }}" class="player-name">{{ h.gl_cy.first_name[0] }}. {{ h.gl_cy.last_name }}</a> <span style="color:var(--text-muted); font-size:0.8rem;">({{ h.gl_cy.team_abbr }})</span>{% else %}—{% endif %}</td>
            <td>{% if h.sl_cy %}<a href="/player/{{ h.sl_cy.player_id }}" class="player-name">{{ h.sl_cy.first_name[0] }}. {{ h.sl_cy.last_name }}</a> <span style="color:var(--text-muted); font-size:0.8rem;">({{ h.sl_cy.team_abbr }})</span>{% else %}—{% endif %}</td>
        </tr>
        {% endfor %}
    </table>
    </div>
</div>
{% else %}
<div class="card" style="text-align:center; padding:3rem;">
    <div style="font-size:3rem; margin-bottom:1rem;">&#128218;</div>
    <h2 style="font-family:'Oswald',sans-serif; color:var(--text-secondary);">No History Yet</h2>
    <p style="color:var(--text-muted);">Complete a full season (162 games + playoffs) to see it recorded here.</p>
</div>
{% endif %}
'''


# =========================================================================
# RECORD BOOK
# =========================================================================
@app.route('/records')
def records_page():
    from models import format_ip
    conn = get_db()
    season = get_current_season(conn)
    
    mode = request.args.get('mode', 'season')  # season, career, team, franchise
    
    # Only load data for the active tab (saves ~50-70 queries per page load)
    season_bat = season_pit = None
    career_bat = career_pit = None
    team_records = None
    franchise_bat = franchise_pit = franchise_team = None
    franchise_team_id = request.args.get('team', type=int)
    all_teams = conn.execute('SELECT id, name, abbreviation, primary_color FROM teams ORDER BY name').fetchall()
    
    # Championship data (used in team and franchise tabs)
    champ_counts = None
    franchise_champs = None
    
    if mode == 'season':
        season_bat, season_pit = get_all_single_season_records(conn, limit=5)
    elif mode == 'career':
        career_bat, career_pit = get_all_career_records(conn, limit=5)
    elif mode == 'team':
        team_records = get_team_season_records(conn, limit=5)
        # Championship leaderboard
        champ_counts = conn.execute('''
            SELECT t.id, t.name, t.abbreviation, t.primary_color,
                   SUM(CASE WHEN a.award_type = 'world_series_champion' THEN 1 ELSE 0 END) as ws,
                   SUM(CASE WHEN a.award_type = 'league_champion' THEN 1 ELSE 0 END) as pennants,
                   SUM(CASE WHEN a.award_type = 'division_champion' THEN 1 ELSE 0 END) as divisions
            FROM teams t
            LEFT JOIN awards a ON a.team_id = t.id AND a.award_type IN ('world_series_champion', 'league_champion', 'division_champion')
            GROUP BY t.id
            HAVING ws > 0 OR pennants > 0 OR divisions > 0
            ORDER BY ws DESC, pennants DESC, divisions DESC
        ''').fetchall()
    elif mode == 'franchise' and franchise_team_id:
        franchise_team = conn.execute('SELECT * FROM teams WHERE id = ?', (franchise_team_id,)).fetchone()
        franchise_bat = get_franchise_batting_records(conn, franchise_team_id, limit=5)
        franchise_pit = get_franchise_pitching_records(conn, franchise_team_id, limit=5)
        franchise_champs = {
            'ws': conn.execute('''SELECT s.year FROM awards a JOIN seasons s ON a.season_id=s.id
                WHERE a.team_id=? AND a.award_type='world_series_champion' ORDER BY s.year''',
                (franchise_team_id,)).fetchall(),
            'pennants': conn.execute('''SELECT s.year FROM awards a JOIN seasons s ON a.season_id=s.id
                WHERE a.team_id=? AND a.award_type='league_champion' ORDER BY s.year''',
                (franchise_team_id,)).fetchall(),
            'divisions': conn.execute('''SELECT s.year FROM awards a JOIN seasons s ON a.season_id=s.id
                WHERE a.team_id=? AND a.award_type='division_champion' ORDER BY s.year''',
                (franchise_team_id,)).fetchall(),
        }
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', RECORDS_CONTENT
    ), page='records', title='Record Book', season=season,
       mode=mode, format_ip=format_ip,
       season_bat=season_bat, season_pit=season_pit,
       career_bat=career_bat, career_pit=career_pit,
       team_records=team_records,
       franchise_team=franchise_team, franchise_bat=franchise_bat,
       franchise_pit=franchise_pit, all_teams=all_teams,
       franchise_team_id=franchise_team_id,
       champ_counts=champ_counts, franchise_champs=franchise_champs)


RECORDS_CONTENT = '''
<div class="page-header">
    <h1>&#127942; UBL Record Book</h1>
    <p>The definitive history of the Universal Baseball League</p>
</div>

<!-- Mode Tabs -->
<div style="display:flex; gap:0.5rem; margin-bottom:1.5rem; flex-wrap:wrap;">
    <a href="/records?mode=season" class="btn {{ 'btn-gold' if mode == 'season' }}" style="text-decoration:none;">&#9918; Single-Season Records</a>
    <a href="/records?mode=career" class="btn {{ 'btn-gold' if mode == 'career' }}" style="text-decoration:none;">&#128200; Career Records</a>
    <a href="/records?mode=team" class="btn {{ 'btn-gold' if mode == 'team' }}" style="text-decoration:none;">&#127969; Team Records</a>
    <a href="/records?mode=franchise{{ '&team=' ~ franchise_team_id if franchise_team_id }}" class="btn {{ 'btn-gold' if mode == 'franchise' }}" style="text-decoration:none;">&#127944; Franchise Records</a>
</div>

{% if mode == 'season' %}
<!-- ========== SINGLE-SEASON RECORDS ========== -->
<h2 style="font-family:'Oswald',sans-serif; font-size:1.3rem; text-transform:uppercase; letter-spacing:2px; color:var(--gold); margin-bottom:1rem;">
    &#9918; All-Time Single-Season Records — Batting
</h2>
<div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(420px, 1fr)); gap:1rem; margin-bottom:2rem;">
{% for stat_key, data in season_bat.items() %}
<div class="card" style="padding:1rem;">
    <div style="font-family:'Oswald',sans-serif; font-weight:600; font-size:0.85rem; text-transform:uppercase; letter-spacing:1px; color:var(--gold); margin-bottom:0.75rem; padding-bottom:0.4rem; border-bottom:1px solid var(--border);">
        {{ data.label }}
    </div>
    {% if data.rows %}
    <table style="width:100%; font-size:0.82rem; border-collapse:collapse;">
        {% for r in data.rows %}
        <tr style="border-bottom:1px solid var(--border); {{ 'background:rgba(212,168,67,0.06);' if loop.index == 1 }}">
            <td style="padding:0.35rem 0; width:20px; color:{{ 'var(--gold)' if loop.index == 1 else 'var(--text-muted)' }}; font-weight:700;">{{ loop.index }}</td>
            <td style="padding:0.35rem 0.3rem;">
                <a href="/player/{{ r.id }}" class="player-name" style="font-family:'Barlow',sans-serif; font-weight:600; font-size:0.85rem;">{{ r.first_name }} {{ r.last_name }}</a>
            </td>
            <td style="padding:0.35rem 0.3rem; color:var(--text-muted); font-size:0.78rem;">
                <span style="color:{{ r.primary_color }}; font-weight:600;">{{ r.abbreviation }}</span> {{ r.year }}
            </td>
            <td style="padding:0.35rem 0; text-align:right; font-family:'Source Code Pro',monospace; font-weight:700; font-size:0.9rem;
                {{ 'color:var(--gold);' if loop.index == 1 else '' }}">
                {% if data.fmt == 'avg' %}{{ "%.3f"|format(r.stat_val) }}{% else %}{{ r.stat_val|int }}{% endif %}
            </td>
        </tr>
        {% endfor %}
    </table>
    {% else %}
    <div style="color:var(--text-muted); font-size:0.85rem; text-align:center; padding:1rem;">No data yet</div>
    {% endif %}
</div>
{% endfor %}
</div>

<h2 style="font-family:'Oswald',sans-serif; font-size:1.3rem; text-transform:uppercase; letter-spacing:2px; color:var(--silver); margin-bottom:1rem;">
    &#9918; All-Time Single-Season Records — Pitching
</h2>
<div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(420px, 1fr)); gap:1rem; margin-bottom:2rem;">
{% for stat_key, data in season_pit.items() %}
<div class="card" style="padding:1rem; {{ 'border:1px solid rgba(255,77,79,0.25);' if stat_key == 'no_hitters' else 'border:1px solid rgba(212,168,67,0.25);' if stat_key == 'perfect_games' else '' }}">
    <div style="font-family:'Oswald',sans-serif; font-weight:600; font-size:0.85rem; text-transform:uppercase; letter-spacing:1px; margin-bottom:0.75rem; padding-bottom:0.4rem; border-bottom:1px solid var(--border);
        {{ 'color:var(--red);' if stat_key == 'no_hitters' else 'color:var(--gold);' if stat_key == 'perfect_games' else 'color:var(--silver);' }}">
        {{ '🚫 ' if stat_key == 'no_hitters' else '💎 ' if stat_key == 'perfect_games' else '' }}{{ data.label }}
    </div>
    {% set ns = namespace(has_data=false) %}
    {% if stat_key in ('no_hitters', 'perfect_games') %}
        {% for r in data.rows if r.stat_val > 0 %}{% if loop.first %}{% set ns.has_data = true %}{% endif %}{% endfor %}
    {% else %}
        {% if data.rows %}{% set ns.has_data = true %}{% endif %}
    {% endif %}
    {% if ns.has_data %}
    <table style="width:100%; font-size:0.82rem; border-collapse:collapse;">
        {% for r in data.rows %}
        {% if stat_key not in ('no_hitters', 'perfect_games') or r.stat_val > 0 %}
        <tr style="border-bottom:1px solid var(--border); {{ 'background:rgba(88,166,255,0.06);' if loop.index == 1 }}">
            <td style="padding:0.35rem 0; width:20px; color:{{ 'var(--silver)' if loop.index == 1 else 'var(--text-muted)' }}; font-weight:700;">{{ loop.index }}</td>
            <td style="padding:0.35rem 0.3rem;">
                <a href="/player/{{ r.id }}" class="player-name" style="font-family:'Barlow',sans-serif; font-weight:600; font-size:0.85rem;">{{ r.first_name }} {{ r.last_name }}</a>
            </td>
            <td style="padding:0.35rem 0.3rem; color:var(--text-muted); font-size:0.78rem;">
                <span style="color:{{ r.primary_color }}; font-weight:600;">{{ r.abbreviation }}</span> {{ r.year }}
            </td>
            <td style="padding:0.35rem 0; text-align:right; font-family:'Source Code Pro',monospace; font-weight:700; font-size:0.9rem;
                {{ 'color:var(--red);' if stat_key == 'no_hitters' else 'color:var(--gold);' if stat_key == 'perfect_games' else 'color:var(--silver);' if loop.index == 1 else '' }}">
                {% if data.fmt == 'era' %}{{ "%.2f"|format(r.stat_val) }}{% elif data.fmt == 'ip' %}{{ format_ip(r.stat_val) }}{% else %}{{ r.stat_val|int }}{% endif %}
            </td>
        </tr>
        {% endif %}
        {% endfor %}
    </table>
    {% else %}
    <div style="color:var(--text-muted); font-size:0.85rem; text-align:center; padding:1rem;">None yet</div>
    {% endif %}
</div>
{% endfor %}
</div>

{% elif mode == 'career' %}
<!-- ========== CAREER RECORDS ========== -->
<h2 style="font-family:'Oswald',sans-serif; font-size:1.3rem; text-transform:uppercase; letter-spacing:2px; color:var(--gold); margin-bottom:1rem;">
    &#128200; All-Time Career Records — Batting
</h2>
<div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(420px, 1fr)); gap:1rem; margin-bottom:2rem;">
{% for stat_key, data in career_bat.items() %}
<div class="card" style="padding:1rem;">
    <div style="font-family:'Oswald',sans-serif; font-weight:600; font-size:0.85rem; text-transform:uppercase; letter-spacing:1px; color:var(--gold); margin-bottom:0.75rem; padding-bottom:0.4rem; border-bottom:1px solid var(--border);">
        {{ data.label }}
    </div>
    {% if data.rows %}
    <table style="width:100%; font-size:0.82rem; border-collapse:collapse;">
        {% for r in data.rows %}
        <tr style="border-bottom:1px solid var(--border); {{ 'background:rgba(212,168,67,0.06);' if loop.index == 1 }}">
            <td style="padding:0.35rem 0; width:20px; color:{{ 'var(--gold)' if loop.index == 1 else 'var(--text-muted)' }}; font-weight:700;">{{ loop.index }}</td>
            <td style="padding:0.35rem 0.3rem;">
                <a href="/player/{{ r.id }}" class="player-name" style="font-family:'Barlow',sans-serif; font-weight:600; font-size:0.85rem;">{{ r.first_name }} {{ r.last_name }}</a>
                {% if r.is_retired %}<span style="color:var(--text-muted); font-size:0.7rem; margin-left:4px;">RET</span>{% endif %}
            </td>
            <td style="padding:0.35rem 0.3rem; color:var(--text-muted); font-size:0.78rem;">
                <span style="color:{{ r.primary_color }}; font-weight:600;">{{ r.abbreviation }}</span>
                &bull; {{ r.seasons }} yr
            </td>
            <td style="padding:0.35rem 0; text-align:right; font-family:'Source Code Pro',monospace; font-weight:700; font-size:0.9rem;
                {{ 'color:var(--gold);' if loop.index == 1 else '' }}">
                {% if data.fmt == 'avg' %}{{ "%.3f"|format(r.stat_val) }}{% else %}{{ r.stat_val|int }}{% endif %}
            </td>
        </tr>
        {% endfor %}
    </table>
    {% else %}
    <div style="color:var(--text-muted); font-size:0.85rem; text-align:center; padding:1rem;">No data yet</div>
    {% endif %}
</div>
{% endfor %}
</div>

<h2 style="font-family:'Oswald',sans-serif; font-size:1.3rem; text-transform:uppercase; letter-spacing:2px; color:var(--silver); margin-bottom:1rem;">
    &#128200; All-Time Career Records — Pitching
</h2>
<div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(420px, 1fr)); gap:1rem; margin-bottom:2rem;">
{% for stat_key, data in career_pit.items() %}
<div class="card" style="padding:1rem; {{ 'border:1px solid rgba(255,77,79,0.25);' if stat_key == 'no_hitters' else 'border:1px solid rgba(212,168,67,0.25);' if stat_key == 'perfect_games' else '' }}">
    <div style="font-family:'Oswald',sans-serif; font-weight:600; font-size:0.85rem; text-transform:uppercase; letter-spacing:1px; margin-bottom:0.75rem; padding-bottom:0.4rem; border-bottom:1px solid var(--border);
        {{ 'color:var(--red);' if stat_key == 'no_hitters' else 'color:var(--gold);' if stat_key == 'perfect_games' else 'color:var(--silver);' }}">
        {{ '🚫 ' if stat_key == 'no_hitters' else '💎 ' if stat_key == 'perfect_games' else '' }}{{ data.label }}
    </div>
    {% set ns = namespace(has_data=false) %}
    {% if stat_key in ('no_hitters', 'perfect_games') %}
        {% for r in data.rows if r.stat_val > 0 %}{% if loop.first %}{% set ns.has_data = true %}{% endif %}{% endfor %}
    {% else %}
        {% if data.rows %}{% set ns.has_data = true %}{% endif %}
    {% endif %}
    {% if ns.has_data %}
    <table style="width:100%; font-size:0.82rem; border-collapse:collapse;">
        {% for r in data.rows %}
        {% if stat_key not in ('no_hitters', 'perfect_games') or r.stat_val > 0 %}
        <tr style="border-bottom:1px solid var(--border); {{ 'background:rgba(88,166,255,0.06);' if loop.index == 1 }}">
            <td style="padding:0.35rem 0; width:20px; color:{{ 'var(--silver)' if loop.index == 1 else 'var(--text-muted)' }}; font-weight:700;">{{ loop.index }}</td>
            <td style="padding:0.35rem 0.3rem;">
                <a href="/player/{{ r.id }}" class="player-name" style="font-family:'Barlow',sans-serif; font-weight:600; font-size:0.85rem;">{{ r.first_name }} {{ r.last_name }}</a>
                {% if r.is_retired %}<span style="color:var(--text-muted); font-size:0.7rem; margin-left:4px;">RET</span>{% endif %}
            </td>
            <td style="padding:0.35rem 0.3rem; color:var(--text-muted); font-size:0.78rem;">
                <span style="color:{{ r.primary_color }}; font-weight:600;">{{ r.abbreviation }}</span>
                &bull; {{ r.seasons }} yr
            </td>
            <td style="padding:0.35rem 0; text-align:right; font-family:'Source Code Pro',monospace; font-weight:700; font-size:0.9rem;
                {{ 'color:var(--red);' if stat_key == 'no_hitters' else 'color:var(--gold);' if stat_key == 'perfect_games' else 'color:var(--silver);' if loop.index == 1 else '' }}">
                {% if data.fmt == 'era' %}{{ "%.2f"|format(r.stat_val) }}{% elif data.fmt == 'ip' %}{{ format_ip(r.stat_val) }}{% else %}{{ r.stat_val|int }}{% endif %}
            </td>
        </tr>
        {% endif %}
        {% endfor %}
    </table>
    {% else %}
    <div style="color:var(--text-muted); font-size:0.85rem; text-align:center; padding:1rem;">None yet</div>
    {% endif %}
</div>
{% endfor %}
</div>

{% elif mode == 'team' %}
<!-- ========== CHAMPIONSHIP LEADERBOARD ========== -->
{% if champ_counts %}
<div class="card" style="margin-bottom:1.5rem; border:1px solid rgba(212,168,67,0.2);">
    <div class="card-header" style="color:var(--gold);">&#127942; Championship History</div>
    <div style="overflow-x:auto;">
    <table class="stats-table">
        <tr><th>#</th><th>Team</th><th style="text-align:center;">&#127942; WS Titles</th><th style="text-align:center;">&#127941; Pennants</th><th style="text-align:center;">&#128200; Div Titles</th><th style="text-align:center;">Total</th></tr>
        {% for c in champ_counts %}
        <tr style="{{ 'background:rgba(212,168,67,0.06);' if loop.index <= 3 }}">
            <td style="color:{{ 'var(--gold)' if loop.index == 1 else 'var(--text-muted)' }}; font-weight:700;">{{ loop.index }}</td>
            <td><a href="/team/{{ c.id }}" style="color:{{ c.primary_color }}; font-weight:700;">{{ c.name }}</a></td>
            <td style="text-align:center; font-family:'Source Code Pro',monospace; font-weight:700; color:var(--gold);">{{ c.ws or 0 }}</td>
            <td style="text-align:center; font-family:'Source Code Pro',monospace; color:var(--text-secondary);">{{ c.pennants or 0 }}</td>
            <td style="text-align:center; font-family:'Source Code Pro',monospace; color:var(--text-muted);">{{ c.divisions or 0 }}</td>
            <td style="text-align:center; font-family:'Source Code Pro',monospace; font-weight:600;">{{ (c.ws or 0) + (c.pennants or 0) + (c.divisions or 0) }}</td>
        </tr>
        {% endfor %}
    </table>
    </div>
</div>
{% endif %}

<!-- ========== TEAM SEASON RECORDS ========== -->
<h2 style="font-family:'Oswald',sans-serif; font-size:1.3rem; text-transform:uppercase; letter-spacing:2px; color:var(--gold); margin-bottom:1rem;">
    &#127969; Team Season Records
</h2>
<div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(420px, 1fr)); gap:1rem; margin-bottom:2rem;">
{% for stat_key, data in team_records.items() %}
<div class="card" style="padding:1rem;">
    <div style="font-family:'Oswald',sans-serif; font-weight:600; font-size:0.85rem; text-transform:uppercase; letter-spacing:1px; color:var(--gold); margin-bottom:0.75rem; padding-bottom:0.4rem; border-bottom:1px solid var(--border);">
        {{ data.label }}
    </div>
    {% if data.rows %}
    <table style="width:100%; font-size:0.82rem; border-collapse:collapse;">
        {% for r in data.rows %}
        <tr style="border-bottom:1px solid var(--border); {{ 'background:rgba(212,168,67,0.06);' if loop.index == 1 }}">
            <td style="padding:0.35rem 0; width:20px; color:{{ 'var(--gold)' if loop.index == 1 else 'var(--text-muted)' }}; font-weight:700;">{{ loop.index }}</td>
            <td style="padding:0.35rem 0.3rem;">
                <a href="/team/{{ r.team_id }}" style="font-family:'Barlow',sans-serif; font-weight:700; font-size:0.9rem; color:{{ r.primary_color }};">{{ r.team_name }}</a>
            </td>
            <td style="padding:0.35rem 0.3rem; color:var(--text-muted); font-size:0.78rem;">{{ r.year }}</td>
            <td style="padding:0.35rem 0; text-align:right; font-family:'Source Code Pro',monospace; font-weight:700; font-size:0.9rem;">
                {% if stat_key in ('best_pct', 'worst_pct') %}
                    {{ r.wins }}-{{ r.losses }} ({{ "%.3f"|format(r.win_pct) }})
                {% elif stat_key == 'wins' %}
                    {{ r.wins }}-{{ r.losses }}
                {% elif stat_key == 'losses' %}
                    {{ r.wins }}-{{ r.losses }}
                {% elif stat_key in ('rs',) %}
                    {{ r.runs_scored }}
                {% else %}
                    {{ r.runs_allowed }}
                {% endif %}
            </td>
        </tr>
        {% endfor %}
    </table>
    {% else %}
    <div style="color:var(--text-muted); font-size:0.85rem; text-align:center; padding:1rem;">Need completed seasons</div>
    {% endif %}
</div>
{% endfor %}
</div>

{% elif mode == 'franchise' %}
<!-- ========== FRANCHISE RECORDS ========== -->
<div style="margin-bottom:1.5rem;">
    <div style="display:flex; align-items:center; gap:1rem; flex-wrap:wrap;">
        <span style="font-family:'Oswald',sans-serif; color:var(--text-secondary); text-transform:uppercase; letter-spacing:1px; font-size:0.9rem;">Select Team:</span>
        <div style="display:flex; flex-wrap:wrap; gap:0.4rem;">
        {% for t in all_teams %}
            <a href="/records?mode=franchise&team={{ t.id }}" 
               style="padding:0.25rem 0.6rem; border-radius:4px; font-size:0.8rem; font-weight:700; text-decoration:none;
                      font-family:'Barlow Condensed',sans-serif; letter-spacing:0.5px;
                      {{ 'background:' ~ t.primary_color ~ '; color:#fff;' if franchise_team_id == t.id else 'background:var(--bg-card); color:var(--text-secondary); border:1px solid var(--border);' }}">
                {{ t.abbreviation }}
            </a>
        {% endfor %}
        </div>
    </div>
</div>

{% if franchise_team %}
<h2 style="font-family:'Oswald',sans-serif; font-size:1.5rem; text-transform:uppercase; letter-spacing:2px; margin-bottom:1rem;">
    <span style="color:{{ franchise_team.primary_color }};">{{ franchise_team.name }}</span>
    <span style="color:var(--text-muted); font-weight:400; font-size:1rem;"> Franchise Records</span>
</h2>

{% if franchise_champs %}
{% set fc_ws = franchise_champs.ws|length %}
{% set fc_pen = franchise_champs.pennants|length %}
{% set fc_div = franchise_champs.divisions|length %}
{% if fc_ws or fc_pen or fc_div %}
<div class="card" style="margin-bottom:1.5rem; padding:1rem; border:1px solid rgba(212,168,67,0.2); background:rgba(212,168,67,0.03);">
    <div style="font-family:'Oswald',sans-serif; font-size:0.8rem; text-transform:uppercase; letter-spacing:1px; color:var(--text-muted); margin-bottom:0.5rem;">Championship History</div>
    <div style="display:flex; flex-wrap:wrap; gap:1.5rem;">
        {% if fc_ws %}
        <div>
            <span style="font-size:1.3rem;">&#127942;</span>
            <span style="font-family:'Oswald',sans-serif; color:var(--gold); font-size:1.2rem; font-weight:700;">{{ fc_ws }}&times; World Series</span>
            <div style="font-size:0.75rem; color:var(--text-muted); margin-top:2px;">{{ franchise_champs.ws|map(attribute='year')|join(', ') }}</div>
        </div>
        {% endif %}
        {% if fc_pen %}
        <div>
            <span style="font-size:1.1rem;">&#127941;</span>
            <span style="font-family:'Oswald',sans-serif; color:var(--text-secondary); font-size:1rem;">{{ fc_pen }}&times; Pennant</span>
            <div style="font-size:0.75rem; color:var(--text-muted); margin-top:2px;">{{ franchise_champs.pennants|map(attribute='year')|join(', ') }}</div>
        </div>
        {% endif %}
        {% if fc_div %}
        <div>
            <span style="font-size:0.95rem;">&#128200;</span>
            <span style="font-family:'Oswald',sans-serif; color:var(--text-muted); font-size:0.95rem;">{{ fc_div }}&times; Division</span>
            <div style="font-size:0.75rem; color:var(--text-muted); margin-top:2px;">{{ franchise_champs.divisions|map(attribute='year')|join(', ') }}</div>
        </div>
        {% endif %}
    </div>
</div>
{% endif %}
{% endif %}

<h3 style="font-family:'Oswald',sans-serif; font-size:1rem; text-transform:uppercase; letter-spacing:1px; color:var(--gold); margin-bottom:0.75rem;">Batting</h3>
<div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(420px, 1fr)); gap:1rem; margin-bottom:2rem;">
{% for stat_key, data in franchise_bat.items() %}
<div class="card" style="padding:1rem; border-left:3px solid {{ franchise_team.primary_color }};">
    <div style="font-family:'Oswald',sans-serif; font-weight:600; font-size:0.85rem; text-transform:uppercase; letter-spacing:1px; color:var(--gold); margin-bottom:0.75rem; padding-bottom:0.4rem; border-bottom:1px solid var(--border);">
        {{ data.label }}
    </div>
    {% if data.rows %}
    <table style="width:100%; font-size:0.82rem; border-collapse:collapse;">
        {% for r in data.rows %}
        <tr style="border-bottom:1px solid var(--border); {{ 'background:rgba(212,168,67,0.06);' if loop.index == 1 }}">
            <td style="padding:0.35rem 0; width:20px; color:{{ 'var(--gold)' if loop.index == 1 else 'var(--text-muted)' }}; font-weight:700;">{{ loop.index }}</td>
            <td style="padding:0.35rem 0.3rem;">
                <a href="/player/{{ r.id }}" class="player-name" style="font-family:'Barlow',sans-serif; font-weight:600; font-size:0.85rem;">{{ r.first_name }} {{ r.last_name }}</a>
            </td>
            <td style="padding:0.35rem 0.3rem; color:var(--text-muted); font-size:0.78rem;">{{ r.year }}</td>
            <td style="padding:0.35rem 0; text-align:right; font-family:'Source Code Pro',monospace; font-weight:700; font-size:0.9rem;
                {{ 'color:var(--gold);' if loop.index == 1 else '' }}">
                {% if data.fmt == 'avg' %}{{ "%.3f"|format(r.stat_val) }}{% else %}{{ r.stat_val|int }}{% endif %}
            </td>
        </tr>
        {% endfor %}
    </table>
    {% else %}
    <div style="color:var(--text-muted); font-size:0.85rem; text-align:center; padding:0.5rem;">No data yet</div>
    {% endif %}
</div>
{% endfor %}
</div>

<h3 style="font-family:'Oswald',sans-serif; font-size:1rem; text-transform:uppercase; letter-spacing:1px; color:var(--silver); margin-bottom:0.75rem;">Pitching</h3>
<div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(420px, 1fr)); gap:1rem; margin-bottom:2rem;">
{% for stat_key, data in franchise_pit.items() %}
<div class="card" style="padding:1rem; {{ 'border-left:3px solid var(--red);' if stat_key == 'no_hitters' else 'border-left:3px solid var(--gold);' if stat_key == 'perfect_games' else 'border-left:3px solid ' ~ franchise_team.primary_color ~ ';' }}">
    <div style="font-family:'Oswald',sans-serif; font-weight:600; font-size:0.85rem; text-transform:uppercase; letter-spacing:1px; margin-bottom:0.75rem; padding-bottom:0.4rem; border-bottom:1px solid var(--border);
        {{ 'color:var(--red);' if stat_key == 'no_hitters' else 'color:var(--gold);' if stat_key == 'perfect_games' else 'color:var(--silver);' }}">
        {{ '🚫 ' if stat_key == 'no_hitters' else '💎 ' if stat_key == 'perfect_games' else '' }}{{ data.label }}
    </div>
    {% set ns = namespace(has_data=false) %}
    {% if stat_key in ('no_hitters', 'perfect_games') %}
        {% for r in data.rows if r.stat_val > 0 %}{% if loop.first %}{% set ns.has_data = true %}{% endif %}{% endfor %}
    {% else %}
        {% if data.rows %}{% set ns.has_data = true %}{% endif %}
    {% endif %}
    {% if ns.has_data %}
    <table style="width:100%; font-size:0.82rem; border-collapse:collapse;">
        {% for r in data.rows %}
        {% if stat_key not in ('no_hitters', 'perfect_games') or r.stat_val > 0 %}
        <tr style="border-bottom:1px solid var(--border); {{ 'background:rgba(88,166,255,0.06);' if loop.index == 1 }}">
            <td style="padding:0.35rem 0; width:20px; color:{{ 'var(--silver)' if loop.index == 1 else 'var(--text-muted)' }}; font-weight:700;">{{ loop.index }}</td>
            <td style="padding:0.35rem 0.3rem;">
                <a href="/player/{{ r.id }}" class="player-name" style="font-family:'Barlow',sans-serif; font-weight:600; font-size:0.85rem;">{{ r.first_name }} {{ r.last_name }}</a>
            </td>
            <td style="padding:0.35rem 0.3rem; color:var(--text-muted); font-size:0.78rem;">{{ r.year }}</td>
            <td style="padding:0.35rem 0; text-align:right; font-family:'Source Code Pro',monospace; font-weight:700; font-size:0.9rem;
                {{ 'color:var(--red);' if stat_key == 'no_hitters' else 'color:var(--gold);' if stat_key == 'perfect_games' else 'color:var(--silver);' if loop.index == 1 else '' }}">
                {% if data.fmt == 'era' %}{{ "%.2f"|format(r.stat_val) }}{% elif data.fmt == 'ip' %}{{ format_ip(r.stat_val) }}{% else %}{{ r.stat_val|int }}{% endif %}
            </td>
        </tr>
        {% endif %}
        {% endfor %}
    </table>
    {% else %}
    <div style="color:var(--text-muted); font-size:0.85rem; text-align:center; padding:0.5rem;">None yet</div>
    {% endif %}
</div>
{% endfor %}
</div>

{% else %}
<div class="card" style="text-align:center; padding:3rem;">
    <div style="font-size:3rem; margin-bottom:1rem;">&#127944;</div>
    <h2 style="font-family:'Oswald',sans-serif; color:var(--text-secondary);">Select a Team Above</h2>
    <p style="color:var(--text-muted);">Choose a franchise to view their all-time records.</p>
</div>
{% endif %}
{% endif %}
'''


# =========================================================================
# DRAFT
# =========================================================================
@app.route('/draft')
def draft_page():
    from draft import get_draft_order, get_available_prospects, get_draft_results, generate_draft_class
    conn = get_db()
    season = get_current_season(conn)
    if not season:
        conn.close()
        return redirect('/admin')
    
    # Check if draft class exists for current or previous season
    draft_season_id = season['id']
    prospect_count = conn.execute(
        'SELECT COUNT(*) FROM draft_prospects WHERE season_id = ?', (season['id'],)
    ).fetchone()[0]
    
    # If no draft class for current season, check previous season
    if prospect_count == 0:
        prev = conn.execute('SELECT id FROM seasons WHERE year = ?', (season['year'] - 1,)).fetchone()
        if prev:
            prev_count = conn.execute(
                'SELECT COUNT(*) FROM draft_prospects WHERE season_id = ?', (prev['id'],)
            ).fetchone()[0]
            if prev_count > 0:
                # Migrate draft class to current season
                conn.execute('UPDATE draft_prospects SET season_id = ? WHERE season_id = ? AND is_drafted = 0',
                            (season['id'], prev['id']))
                conn.commit()
                prospect_count = conn.execute(
                    'SELECT COUNT(*) FROM draft_prospects WHERE season_id = ?', (season['id'],)
                ).fetchone()[0]
    
    # Check draft progress
    picks_made = conn.execute(
        'SELECT COUNT(*) FROM draft_picks WHERE season_id = ?', (season['id'],)
    ).fetchone()[0]
    
    draft_order = get_draft_order(conn, season['id'])
    
    # Get prospects for board
    prospects = []
    if prospect_count > 0:
        prospects = get_available_prospects(conn, season['id'], limit=50)
    
    # Get completed picks
    completed_picks = get_draft_results(conn, season['id'])
    
    # Current pick info
    total_rounds = 7
    total_picks = len(draft_order) * total_rounds
    current_round = (picks_made // len(draft_order)) + 1 if draft_order else 1
    current_team_idx = picks_made % len(draft_order) if draft_order else 0
    current_team = draft_order[current_team_idx] if current_team_idx < len(draft_order) and draft_order else None
    draft_complete = picks_made >= total_picks
    
    conn.close()
    
    return render_template_string(MAIN_TEMPLATE.replace(
        '{% block content %}{% endblock %}', DRAFT_CONTENT
    ), page='season', title='UBL Draft',
       season=season, prospect_count=prospect_count, picks_made=picks_made,
       draft_order=draft_order, prospects=prospects, completed_picks=completed_picks,
       current_round=current_round, current_team=current_team,
       draft_complete=draft_complete, total_rounds=total_rounds,
       total_picks=total_picks, ovr_class=ovr_class_filter)


@app.route('/draft/generate', methods=['POST'])
def draft_generate():
    from draft import generate_draft_class
    conn = get_db()
    season = get_current_season(conn)
    if season:
        generate_draft_class(conn, season['id'])
    conn.close()
    return redirect('/draft')


@app.route('/draft/pick', methods=['POST'])
def draft_make_pick():
    from draft import get_draft_order, auto_pick_for_team
    conn = get_db()
    season = get_current_season(conn)
    if not season:
        conn.close()
        return jsonify({'error': 'No season'}), 400
    
    draft_order = get_draft_order(conn, season['id'])
    picks_made = conn.execute(
        'SELECT COUNT(*) FROM draft_picks WHERE season_id = ?', (season['id'],)
    ).fetchone()[0]
    
    total_picks = len(draft_order) * 5
    if picks_made >= total_picks:
        conn.close()
        return jsonify({'done': True})
    
    round_num = (picks_made // len(draft_order)) + 1
    team_idx = picks_made % len(draft_order)
    team = draft_order[team_idx]
    
    pick = auto_pick_for_team(conn, season['id'], team['team_id'], round_num, picks_made + 1)
    conn.close()
    
    if pick:
        return jsonify({
            'pick': pick,
            'picks_made': picks_made + 1,
            'total_picks': total_picks,
            'round': round_num,
            'done': picks_made + 1 >= total_picks,
        })
    return jsonify({'error': 'No pick available'}), 400


@app.route('/draft/sim-round', methods=['POST'])
def draft_sim_round():
    from draft import get_draft_order, auto_pick_for_team
    conn = get_db()
    season = get_current_season(conn)
    if not season:
        conn.close()
        return redirect('/draft')
    
    draft_order = get_draft_order(conn, season['id'])
    picks_made = conn.execute(
        'SELECT COUNT(*) FROM draft_picks WHERE season_id = ?', (season['id'],)
    ).fetchone()[0]
    
    current_round = (picks_made // len(draft_order)) + 1
    target_end = current_round * len(draft_order)
    
    while picks_made < target_end and picks_made < len(draft_order) * 5:
        round_num = (picks_made // len(draft_order)) + 1
        team_idx = picks_made % len(draft_order)
        team = draft_order[team_idx]
        auto_pick_for_team(conn, season['id'], team['team_id'], round_num, picks_made + 1)
        picks_made += 1
    
    conn.close()
    return redirect('/draft')


@app.route('/draft/sim-all', methods=['POST'])
def draft_sim_all():
    from draft import get_draft_order, auto_pick_for_team
    conn = get_db()
    season = get_current_season(conn)
    if not season:
        conn.close()
        return redirect('/draft')
    
    draft_order = get_draft_order(conn, season['id'])
    picks_made = conn.execute(
        'SELECT COUNT(*) FROM draft_picks WHERE season_id = ?', (season['id'],)
    ).fetchone()[0]
    total_picks = len(draft_order) * 5
    
    while picks_made < total_picks:
        round_num = (picks_made // len(draft_order)) + 1
        team_idx = picks_made % len(draft_order)
        team = draft_order[team_idx]
        auto_pick_for_team(conn, season['id'], team['team_id'], round_num, picks_made + 1)
        picks_made += 1
    
    conn.close()
    return redirect('/draft')


DRAFT_CONTENT = '''
<div class="page-header" style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap;">
    <div>
        <h1>{{ season.year }} UBL Draft</h1>
        <p>{{ picks_made }} of {{ total_picks }} picks made &bull; Round {{ current_round }} of {{ total_rounds }}</p>
    </div>
    <div style="display:flex; gap:0.5rem; flex-wrap:wrap;">
        {% if prospect_count == 0 %}
        <form method="post" action="/draft/generate"><button class="btn btn-gold" type="submit">Generate Draft Class (210 Prospects)</button></form>
        {% elif not draft_complete %}
        <button class="btn btn-gold" id="btn-start-draft" onclick="startLiveDraft()">&#9654; Live Draft</button>
        <form method="post" action="/draft/sim-round" style="display:inline;"><button class="btn" type="submit">Sim Round {{ current_round }}</button></form>
        <form method="post" action="/draft/sim-all" style="display:inline;"><button class="btn" type="submit">Sim Entire Draft</button></form>
        {% else %}
        <span style="color:var(--green); font-weight:600;">&#10003; Draft Complete</span>
        {% endif %}
    </div>
</div>

{% if not draft_complete and prospect_count > 0 and current_team %}
<!-- On The Clock -->
<div id="on-the-clock" class="card" style="border:2px solid var(--gold); margin-bottom:1.5rem; text-align:center; padding:1.5rem;">
    <div style="font-size:0.8rem; color:var(--gold); text-transform:uppercase; letter-spacing:2px;">On The Clock</div>
    <div style="font-family:'Oswald',sans-serif; font-size:2rem; margin:0.5rem 0;" id="otc-team">{{ current_team.name }}</div>
    <div style="color:var(--text-secondary);">Round {{ current_round }} &bull; Pick #{{ picks_made + 1 }}</div>
    <div id="draft-timer" style="font-family:'Source Code Pro',monospace; font-size:2.5rem; color:var(--gold); margin:0.75rem 0;">0:30</div>
    <div id="draft-status" style="color:var(--text-muted); font-size:0.9rem;"></div>
</div>
{% endif %}

<div style="display:grid; grid-template-columns:1fr 1fr; gap:1.5rem;">
    <!-- Left: Draft Results -->
    <div>
        <div class="card">
            <div class="card-header">Draft Results ({{ completed_picks|length }} picks)</div>
            <div style="max-height:600px; overflow-y:auto;" id="pick-list">
            {% if completed_picks %}
            <table class="stats-table">
                <tr><th>#</th><th>Rd</th><th>Team</th><th>Player</th><th>Pos</th><th>OVR</th><th>POT</th></tr>
                {% for p in completed_picks %}
                <tr style="{{ 'background:rgba(212,168,67,0.06);' if p.round == 1 else '' }}">
                    <td style="color:var(--gold); font-weight:600;">{{ p.pick }}</td>
                    <td>{{ p.round }}</td>
                    <td><span style="color:{{ p.primary_color }}; font-weight:600;">{{ p.team_abbr }}</span></td>
                    <td><a href="/player/{{ p.player_id }}" class="player-name">{{ p.first_name }} {{ p.last_name }}</a></td>
                    <td><span class="badge badge-pos" style="font-size:0.65rem;">{{ p.position }}</span></td>
                    <td><span class="badge-ovr {{ ovr_class(p.overall) }}" style="font-size:0.75rem; padding:0.1rem 0.4rem;">{{ p.overall }}</span></td>
                    <td style="color:var(--purple); font-weight:600;">{{ p.potential }}</td>
                </tr>
                {% endfor %}
            </table>
            {% else %}
            <div class="empty-state">No picks yet</div>
            {% endif %}
            </div>
        </div>
    </div>
    
    <!-- Right: Available Prospects -->
    <div>
        <div class="card">
            <div class="card-header" id="prospect-header">Top Available Prospects ({{ prospects|length }})</div>
            <div style="max-height:600px; overflow-y:auto;" id="prospect-board">
            {% if prospects %}
            <table class="stats-table">
                <tr><th>#</th><th>Name</th><th>Pos</th><th>Age</th><th>OVR</th><th>POT</th><th>Scouting</th></tr>
                {% for p in prospects %}
                <tr id="prospect-{{ p.id }}">
                    <td style="color:var(--text-muted);">{{ loop.index }}</td>
                    <td style="font-weight:600;">{{ p.first_name }} {{ p.last_name }}</td>
                    <td><span class="badge badge-pos" style="font-size:0.65rem;">{{ p.position }}</span></td>
                    <td>{{ season.year - p.birth_year }}</td>
                    <td><span class="badge-ovr {{ ovr_class(p.overall) }}" style="font-size:0.75rem; padding:0.1rem 0.4rem;">{{ p.overall }}</span></td>
                    <td style="color:var(--purple); font-weight:600;">{{ p.potential }}</td>
                    <td style="font-size:0.75rem; color:var(--text-secondary); max-width:200px;">{{ p.scouting_report[:80] }}{% if p.scouting_report|length > 80 %}...{% endif %}</td>
                </tr>
                {% endfor %}
            </table>
            {% elif prospect_count == 0 %}
            <div class="empty-state">Generate the draft class first</div>
            {% else %}
            <div class="empty-state">All prospects drafted!</div>
            {% endif %}
            </div>
        </div>
    </div>
</div>

{% if not draft_complete and prospect_count > 0 %}
<!-- Draft Order Reference -->
<div class="card" style="margin-top:1.5rem;">
    <div class="card-header">Draft Order</div>
    <div style="display:flex; flex-wrap:wrap; gap:0.5rem; padding:0.5rem;">
        {% for t in draft_order %}
        <div id="order-{{ t.team_id }}" style="padding:0.3rem 0.6rem; border-radius:4px; font-size:0.8rem; font-weight:600;
            {{ 'background:var(--gold); color:var(--bg-dark);' if current_team and t.team_id == current_team.team_id else 'background:var(--bg-dark); color:var(--text-secondary); border:1px solid var(--border);' }}">
            {{ loop.index }}. {{ t.abbreviation }}
        </div>
        {% endfor %}
    </div>
</div>
{% endif %}

<script>
let draftInterval = null;
let timerInterval = null;

function startLiveDraft() {
    document.getElementById('btn-start-draft').disabled = true;
    document.getElementById('btn-start-draft').textContent = 'Draft In Progress...';
    makePick();
}

function makePick() {
    // Timer countdown
    let seconds = 3;
    const timerEl = document.getElementById('draft-timer');
    if (timerEl) {
        timerInterval = setInterval(() => {
            seconds--;
            if (timerEl) timerEl.textContent = '0:' + String(seconds).padStart(2, '0');
            if (seconds <= 0) clearInterval(timerInterval);
        }, 1000);
    }
    
    setTimeout(() => {
        clearInterval(timerInterval);
        fetch('/draft/pick', { method: 'POST' })
            .then(r => r.json())
            .then(data => {
                if (data.error) return;
                
                const pick = data.pick;
                // Add to pick list
                const list = document.getElementById('pick-list');
                const table = list.querySelector('table') || (() => {
                    const t = document.createElement('table');
                    t.className = 'stats-table';
                    t.innerHTML = '<tr><th>#</th><th>Rd</th><th>Team</th><th>Player</th><th>Pos</th><th>OVR</th><th>POT</th></tr>';
                    list.innerHTML = '';
                    list.appendChild(t);
                    return t;
                })();
                
                const row = document.createElement('tr');
                row.style.animation = 'fadeIn 0.5s';
                row.innerHTML = `
                    <td style="color:var(--gold); font-weight:600;">${pick.pick}</td>
                    <td>${pick.round}</td>
                    <td style="font-weight:600;">${pick.team_name.substring(0,12)}</td>
                    <td><b>${pick.name}</b></td>
                    <td><span class="badge badge-pos" style="font-size:0.65rem;">${pick.position}</span></td>
                    <td>${pick.overall}</td>
                    <td style="color:var(--purple); font-weight:600;">${pick.potential}</td>
                `;
                table.appendChild(row);
                list.scrollTop = list.scrollHeight;
                
                // Update status
                const statusEl = document.getElementById('draft-status');
                if (statusEl) statusEl.innerHTML = `<b>${pick.team_name}</b> select <b>${pick.name}</b> (${pick.position}) — OVR ${pick.overall}, POT ${pick.potential}`;
                
                if (data.done) {
                    const otc = document.getElementById('on-the-clock');
                    if (otc) otc.innerHTML = '<div style="font-size:1.5rem; color:var(--green);">&#10003; Draft Complete!</div>';
                    return;
                }
                
                // Next pick after delay
                setTimeout(makePick, 1500);
            });
    }, 3000);
}
</script>
<style>
@keyframes fadeIn { from { opacity: 0; background: rgba(212,168,67,0.2); } to { opacity: 1; background: transparent; } }
</style>
'''


# =========================================================================
# API ENDPOINTS (for future AJAX use)
# =========================================================================

@app.route('/api/roster/<int:team_id>')
def api_roster(team_id):
    conn = get_db()
    roster = get_team_roster(conn, team_id)
    conn.close()
    return jsonify([dict(p) for p in roster])


@app.route('/api/player/<int:player_id>')
def api_player(player_id):
    conn = get_db()
    player = conn.execute('SELECT * FROM players WHERE id = ?', (player_id,)).fetchone()
    conn.close()
    if not player:
        return jsonify({'error': 'not found'}), 404
    return jsonify(dict(player))


# =========================================================================
# AUTO-SIM CONTROLS
# =========================================================================
@app.route('/auto-sim/start', methods=['POST'])
def auto_sim_start():
    """Enable auto-sim and start the background engine."""
    from auto_sim import start_auto_sim, get_auto_sim_config
    from datetime import datetime
    
    conn = get_db()
    season = get_current_season(conn)
    if not season:
        conn.close()
        return redirect('/season')
    
    current_day = season['current_day'] or 1
    now = datetime.now().isoformat()
    
    # Update config
    conn.execute('''UPDATE auto_sim_config SET 
        enabled = 1, sim_start_date = ?, sim_start_game_day = ?,
        game_days_per_real_day = 15, play_speed_seconds = 8.0''',
        (now, current_day))
    conn.commit()
    conn.close()
    
    # Start background thread
    db_path = os.environ.get('UBL_DB_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ubl.db'))
    start_auto_sim(db_path)
    
    return redirect('/season')


@app.route('/auto-sim/stop', methods=['POST'])
def auto_sim_stop():
    """Stop the auto-sim engine."""
    from auto_sim import stop_auto_sim
    
    conn = get_db()
    conn.execute('UPDATE auto_sim_config SET enabled = 0')
    conn.commit()
    conn.close()
    
    stop_auto_sim()
    return redirect('/season')


@app.route('/auto-sim/config', methods=['POST'])
def auto_sim_config_update():
    """Update auto-sim speed settings."""
    from auto_sim import get_auto_sim_config
    
    conn = get_db()
    speed = request.form.get('speed', type=float, default=8.0)
    days_per = request.form.get('days_per', type=int, default=15)
    
    conn.execute('UPDATE auto_sim_config SET play_speed_seconds = ?, game_days_per_real_day = ?',
                (max(3.0, min(30.0, speed)), max(1, min(50, days_per))))
    conn.commit()
    conn.close()
    return redirect('/season')


@app.route('/api/live-games')
def api_live_games():
    """Get all currently live games for the ticker."""
    from auto_sim import get_live_games
    live = get_live_games()
    result = []
    for sid, g in live.items():
        result.append({
            'schedule_id': sid,
            'home_name': g.get('home_name', '?'),
            'away_name': g.get('away_name', '?'),
            'home_abbr': g.get('home_abbr', '???'),
            'away_abbr': g.get('away_abbr', '???'),
            'home_color': g.get('home_color', '#888'),
            'away_color': g.get('away_color', '#888'),
            'home_id': g.get('home_id'),
            'away_id': g.get('away_id'),
            'home_score': g.get('home_score', 0),
            'away_score': g.get('away_score', 0),
            'inning': g.get('inning', 1),
            'half': g.get('half', 'top'),
            'outs': g.get('outs', 0),
            'status': g.get('status', 'live'),
            'last_play': g.get('last_play', ''),
            'progress': int(g.get('current_idx', 0) / max(g.get('total_plays', 1), 1) * 100),
        })
    return jsonify(result)


@app.route('/api/live-game/<int:schedule_id>')
def api_live_game_detail(schedule_id):
    """Get detailed live game data including recent plays."""
    from auto_sim import get_live_games
    live = get_live_games()
    g = live.get(schedule_id)
    if not g:
        return jsonify({'error': 'not live'}), 404
    
    idx = g.get('current_idx', 0)
    recent_start = max(0, idx - 20)
    recent_plays = g.get('play_log', [])[recent_start:idx + 1]
    
    return jsonify({
        'schedule_id': schedule_id,
        'home_name': g.get('home_name'),
        'away_name': g.get('away_name'),
        'home_score': g.get('home_score', 0),
        'away_score': g.get('away_score', 0),
        'inning': g.get('inning', 1),
        'half': g.get('half', 'top'),
        'status': g.get('status'),
        'recent_plays': recent_plays,
    })


@app.route('/api/auto-sim-status')
def api_auto_sim_status():
    """Get current auto-sim status."""
    from auto_sim import is_auto_sim_running, get_auto_sim_config, get_current_target_game_day
    
    conn = get_db()
    config = get_auto_sim_config(conn)
    season = get_current_season(conn)
    conn.close()
    
    target = get_current_target_game_day(config) if config.get('enabled') else None
    
    return jsonify({
        'running': is_auto_sim_running(),
        'enabled': bool(config.get('enabled')),
        'target_day': target,
        'current_day': season['current_day'] if season else 0,
        'days_per_real_day': config.get('game_days_per_real_day', 15),
        'play_speed': config.get('play_speed_seconds', 8.0),
    })


# =========================================================================
# RUN
# =========================================================================
if __name__ == '__main__':
    import os
    initialize()
    
    # Resume auto-sim if it was enabled
    conn = get_db()
    try:
        config_row = conn.execute('SELECT * FROM auto_sim_config LIMIT 1').fetchone()
        if config_row and config_row['enabled']:
            from auto_sim import start_auto_sim
            db_path = os.environ.get('UBL_DB_PATH', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ubl.db'))
            start_auto_sim(db_path)
            print("  [Auto-Sim] Resumed from previous session")
    except Exception:
        pass
    conn.close()
    
    print("\n" + "="*60)
    print("  UBL - Universal Baseball League")
    print("  Auto-Sim Engine Active")
    print("  http://localhost:5000")
    print("="*60 + "\n")
    app.run(host='0.0.0.0', port=5000, debug=False)
