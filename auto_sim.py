"""
UBL Auto-Sim Engine
Runs games automatically in the background based on real-world time.

Maps game_days to real dates: 15 game-days per real day (configurable).
Games start at their scheduled EST times, spread across the real day.

Example: If game_day 1-15 maps to Feb 20, and games are at 13:05, 19:10 etc,
then game_day 1's 13:05 game starts at real 00:52 EST (1/15th of 24hrs * slot),
and game_day 15's 20:05 game starts at real 23:08 EST.

Each game-day's time window = 24h / game_days_per_real_day = 96 minutes.
Within that window, games are staggered by their scheduled time (8am-8pm mapped
to the window proportionally).
"""
import threading
import time
import random
import json
import traceback
from datetime import datetime, timedelta

# Global state
_sim_thread = None
_sim_running = False
_live_games = {}  # schedule_id -> {'play_log': [...], 'result': {}, 'status': 'live'|'final', 'current_idx': int}


def get_auto_sim_config(conn):
    """Read auto-sim config from DB."""
    row = conn.execute('SELECT * FROM auto_sim_config LIMIT 1').fetchone()
    if row:
        return dict(row)
    return {'enabled': 0, 'game_days_per_real_day': 15, 'sim_start_date': None,
            'sim_start_game_day': 1, 'play_speed_seconds': 8.0}


def get_current_target_game_day(config):
    """Calculate what game_day we should be on based on real elapsed time.
    In date-based mode, this is based on today's date matching schedule dates."""
    if not config.get('sim_start_date'):
        return None
    
    start = datetime.fromisoformat(config['sim_start_date'])
    now = datetime.now()
    elapsed_days = (now - start).total_seconds() / 86400.0
    
    days_per = config.get('game_days_per_real_day', 15)
    target = config.get('sim_start_game_day', 1) + int(elapsed_days * days_per)
    return target


def should_game_start_now(game_date_str, game_time_str):
    """Check if a game should have started based on its real date and time.
    
    If the schedule has a game_date (e.g. '2026-02-20') and game_time (e.g. '19:05'),
    the game starts when the real clock reaches that date+time.
    """
    if not game_date_str:
        return True  # No date = start immediately (fallback mode)
    
    now = datetime.now()
    try:
        game_dt = datetime.fromisoformat(f"{game_date_str}T{game_time_str or '19:05'}:00")
        return now >= game_dt
    except (ValueError, TypeError):
        return True


def get_todays_game_day(conn, season_id):
    """Find the highest game_day that corresponds to today's date.
    Since 15 game-days map to each real day, this returns the last one for today."""
    today = datetime.now().strftime('%Y-%m-%d')
    row = conn.execute(
        'SELECT MAX(game_day) as gd FROM schedule WHERE season_id=? AND game_date=?',
        (season_id, today)
    ).fetchone()
    if row and row['gd']:
        return row['gd']
    # If no games today, find the next day with games
    row = conn.execute(
        'SELECT MIN(game_day) as gd FROM schedule WHERE season_id=? AND game_date>? AND is_played=0',
        (season_id, today)
    ).fetchone()
    return row['gd'] if row and row['gd'] else None


def get_live_games():
    """Get current live game states for the ticker."""
    return dict(_live_games)


def _sim_game_slowly(conn_path, schedule_id, season_id, sched_entry, play_speed):
    """Simulate a single game with slow play-by-play, writing to _live_games.
    
    Uses its own DB connection since this runs in a thread.
    """
    import sqlite3
    from sim_engine import simulate_game
    from stat_recorder import record_game
    
    home_id = sched_entry['home_team_id']
    away_id = sched_entry['away_team_id']
    game_day = sched_entry['game_day']
    
    conn = sqlite3.connect(conn_path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA busy_timeout = 30000')
    
    try:
        home_roster = conn.execute(
            "SELECT * FROM players WHERE team_id=? AND is_active=1 AND is_retired=0 AND roster_status='active'",
            (home_id,)
        ).fetchall()
        away_roster = conn.execute(
            "SELECT * FROM players WHERE team_id=? AND is_active=1 AND is_retired=0 AND roster_status='active'",
            (away_id,)
        ).fetchall()
        
        home_team = conn.execute('SELECT name, abbreviation, primary_color FROM teams WHERE id=?', (home_id,)).fetchone()
        away_team = conn.execute('SELECT name, abbreviation, primary_color FROM teams WHERE id=?', (away_id,)).fetchone()
        home_name = home_team['name']
        away_name = away_team['name']
        
        # Run the full sim (generates all play-by-play)
        result = simulate_game(
            [dict(r) for r in home_roster],
            [dict(r) for r in away_roster],
            quick=False,
            game_day=game_day
        )
        
        play_log = result.get('play_log', [])
        
        # Initialize live game entry
        _live_games[schedule_id] = {
            'schedule_id': schedule_id,
            'home_id': home_id,
            'away_id': away_id,
            'home_name': home_name,
            'away_name': away_name,
            'home_abbr': home_team['abbreviation'],
            'away_abbr': away_team['abbreviation'],
            'home_color': home_team['primary_color'],
            'away_color': away_team['primary_color'],
            'home_score': 0,
            'away_score': 0,
            'inning': 1,
            'half': 'top',
            'outs': 0,
            'status': 'live',
            'play_log': play_log,
            'current_idx': 0,
            'total_plays': len(play_log),
            'last_play': '',
        }
        
        # Drip-feed plays
        for i, play in enumerate(play_log):
            if not _sim_running:
                break
            
            lg = _live_games[schedule_id]
            lg['current_idx'] = i
            
            # Update score from play events
            evt = play.get('e') or play.get('event', '')
            runs = play.get('r') or play.get('runs', 0)
            if runs and runs > 0:
                if play.get('h', play.get('half', '')) == 'top':
                    lg['away_score'] += runs
                else:
                    lg['home_score'] += runs
            
            if evt == 'inning_start':
                lg['inning'] = play.get('i', play.get('inning', 1))
                lg['half'] = play.get('h', play.get('half', 'top'))
                lg['outs'] = 0
            
            # Track outs
            if evt in ('out', 'strikeout', 'caught_stealing', 'sac_fly'):
                lg['outs'] = min(3, lg['outs'] + 1)
            elif evt == 'double_play':
                lg['outs'] = min(3, lg['outs'] + 2)
            
            # Last play text
            txt = play.get('t') or play.get('text', '')
            if txt and evt not in ('inning_start', 'at_bat_start', 'commentary', 'pitch'):
                lg['last_play'] = txt[:120]
            
            # Sleep between plays (but faster for non-action events)
            if evt in ('inning_start', 'at_bat_start', 'commentary'):
                time.sleep(play_speed * 0.3)
            elif evt == 'pitch':
                time.sleep(play_speed * 0.5)
            else:
                time.sleep(play_speed)
        
        # Game complete — record to DB
        _live_games[schedule_id]['status'] = 'final'
        _live_games[schedule_id]['home_score'] = result['home_score']
        _live_games[schedule_id]['away_score'] = result['away_score']
        
        game_id = record_game(
            conn, season_id, sched_entry['id'],
            home_id, away_id, game_day, result,
            home_name, away_name
        )
        conn.commit()
        
        # Clean up live entry after a delay
        time.sleep(120)  # Keep final score visible for 2 minutes
        if schedule_id in _live_games:
            del _live_games[schedule_id]
            
    except Exception as e:
        print(f"  Auto-sim game error (sched {schedule_id}): {e}")
        traceback.print_exc()
        # Fall back to quick sim
        try:
            from stat_recorder import sim_and_record_game
            sim_and_record_game(conn, season_id, sched_entry)
            conn.commit()
        except Exception:
            pass
        if schedule_id in _live_games:
            _live_games[schedule_id]['status'] = 'final'
    finally:
        conn.close()


def _auto_sim_loop(db_path):
    """Main background loop that checks for games to start."""
    global _sim_running
    
    import sqlite3
    from injuries import process_injuries_for_game, recover_injuries, emergency_callup, generate_injury_news
    from news_generator import generate_daily_news
    from trades import execute_trade, run_trade_deadline
    
    print("[Auto-Sim] Background engine started")
    
    last_processed_day = 0
    
    while _sim_running:
        try:
            conn = sqlite3.connect(db_path, timeout=30)
            conn.row_factory = sqlite3.Row
            conn.execute('PRAGMA busy_timeout = 30000')
            
            config = get_auto_sim_config(conn)
            if not config.get('enabled') or not config.get('sim_start_date'):
                conn.close()
                time.sleep(5)
                continue
            
            # Get current season
            season = conn.execute(
                'SELECT * FROM seasons WHERE is_current = 1'
            ).fetchone()
            if not season or season['phase'] not in ('regular_season', 'preseason'):
                conn.close()
                time.sleep(10)
                continue
            
            # What game_day should we be on?
            # First try date-based: find game_day matching today's real date
            today_gd = get_todays_game_day(conn, season['id'])
            target_day = today_gd if today_gd else get_current_target_game_day(config)
            if target_day is None:
                conn.close()
                time.sleep(5)
                continue
            
            current_day = season['current_day'] or 0
            total_days = season['total_days'] or 180
            play_speed = config.get('play_speed_seconds', 8.0)
            
            # Process each game_day up to target
            for gd in range(max(current_day, 1), min(target_day + 1, total_days + 1)):
                if not _sim_running:
                    break
                
                # Advance current_day if needed
                if gd > current_day:
                    conn.execute('UPDATE seasons SET current_day = ? WHERE id = ?',
                                (gd, season['id']))
                    conn.commit()
                    current_day = gd
                
                # Get unplayed games for this day
                unplayed = conn.execute(
                    'SELECT * FROM schedule WHERE season_id=? AND game_day=? AND is_played=0',
                    (season['id'], gd)
                ).fetchall()
                
                if not unplayed:
                    # Day complete — process injuries/trades if not already done
                    if gd > last_processed_day:
                        try:
                            played = conn.execute(
                                'SELECT DISTINCT home_team_id, away_team_id FROM games WHERE season_id=? AND game_day=?',
                                (season['id'], gd)
                            ).fetchall()
                            all_injuries = []
                            all_callups = []
                            for g in played:
                                injuries = process_injuries_for_game(conn, season['id'], gd, g['home_team_id'], g['away_team_id'])
                                all_injuries.extend(injuries)
                                for inj in injuries:
                                    if inj['severity'] != 'minor':
                                        cu = emergency_callup(conn, inj['team_id'], inj['position'])
                                        if cu:
                                            cu['team_name'] = inj['team_name']
                                            all_callups.append(cu)
                            recoveries = recover_injuries(conn, gd)
                            if all_injuries or recoveries or all_callups:
                                generate_injury_news(conn, season['id'], gd, all_injuries, recoveries, all_callups)
                            
                            # Trades
                            trade_deadline = int(total_days * 0.6)
                            if gd <= trade_deadline:
                                trade_chance = 0.08 if gd < trade_deadline - 10 else 0.35
                                if random.random() < trade_chance:
                                    try:
                                        execute_trade(conn, season['id'], gd)
                                    except Exception:
                                        pass
                                if gd == trade_deadline:
                                    try:
                                        run_trade_deadline(conn, season['id'], gd)
                                    except Exception:
                                        pass
                            
                            try:
                                generate_daily_news(conn, season['id'], gd)
                            except Exception:
                                pass
                            
                            conn.commit()
                            last_processed_day = gd
                        except Exception as e:
                            print(f"  [Auto-Sim] Day {gd} processing error: {e}")
                    continue
                
                # Check which games should have started by now (using real dates)
                for sched in unplayed:
                    if not _sim_running:
                        break
                    
                    game_time = sched['game_time'] or '19:05'
                    game_date = sched['game_date'] if 'game_date' in sched.keys() else None
                    
                    # In date-based mode: game starts when real clock matches game_date + game_time
                    # In legacy mode (no game_date): use the old time-mapping approach
                    if game_date:
                        ready = should_game_start_now(game_date, game_time)
                    else:
                        # Fallback: start immediately if we've reached this game_day
                        ready = True
                    
                    if ready:
                        sid = sched['id']
                        if sid not in _live_games:
                            print(f"  [Auto-Sim] Starting game day {gd}: sched {sid} ({game_date} {game_time})")
                            t = threading.Thread(
                                target=_sim_game_slowly,
                                args=(db_path, sid, season['id'], dict(sched), play_speed),
                                daemon=True
                            )
                            t.start()
                            time.sleep(0.5)
            
            conn.close()
            
        except Exception as e:
            print(f"  [Auto-Sim] Loop error: {e}")
            traceback.print_exc()
        
        time.sleep(15)  # Check every 15 seconds
    
    print("[Auto-Sim] Background engine stopped")


def start_auto_sim(db_path):
    """Start the auto-sim background thread."""
    global _sim_thread, _sim_running
    
    if _sim_running:
        print("[Auto-Sim] Already running")
        return False
    
    _sim_running = True
    _sim_thread = threading.Thread(target=_auto_sim_loop, args=(db_path,), daemon=True)
    _sim_thread.start()
    return True


def stop_auto_sim():
    """Stop the auto-sim background thread."""
    global _sim_running
    _sim_running = False
    print("[Auto-Sim] Stop requested")


def is_auto_sim_running():
    """Check if auto-sim is currently running."""
    return _sim_running
