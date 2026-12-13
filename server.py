"""Local multiplayer server. Run with python server.py [host] [port] [database]."""
import hashlib
import json
import re
import sqlite3
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parent
TEAMS = '散户,Claude Pro,Claude Max,Claude Code,API 用户,被封号用户,ChatGPT,Gemini,DeepSeek,本地模型'.split(',')
REGIONS = '未选择,中国,美国,日本,新加坡,韩国,英国,德国,法国,加拿大,澳大利亚,印度,意大利,巴西,马来西亚,其他'.split(',')
online = {}
lock = Lock()


def token(value):
    if not isinstance(value, str) or not re.fullmatch('[a-f0-9]{32}', value):
        raise ValueError
    return value


def leaderboard(payload):
    if not isinstance(payload, dict):
        raise ValueError
    player = '玩家' + hashlib.sha256(token(payload['id']).encode()).hexdigest()[:10]
    batch = payload.get('batch')
    now = int(time.time())
    today = (now + 28800) // 86400
    if batch is not None:
        if not isinstance(batch, dict):
            raise ValueError
        key, n = token(batch['key']), batch['n']
        team, region = batch['team'], batch['region']
        if type(n) is not int or not 1 <= n <= 100 or team not in TEAMS or region not in REGIONS:
            raise ValueError
        with db:
            if not db.execute('SELECT 1 FROM batches WHERE player=? AND id=?', (player, key)).fetchone():
                recent = db.execute('SELECT sum(n) FROM batches WHERE player=? AND ts>?', (player, now-10)).fetchone()[0]
                if (recent or 0) + n > 250:
                    raise OverflowError
                db.execute('INSERT INTO batches VALUES(?,?,?,?)', (player, key, now, n))
                db.execute('''INSERT INTO scores VALUES(?,?,?,?,?)
                    ON CONFLICT(day,player,team,region) DO UPDATE SET hits=hits+excluded.hits''',
                           (today, player, team, region, n))
    online[player] = now
    for name in list(online):
        if now - online[name] > 30:
            del online[name]
    boards = {}
    for days in (1, 7, 0):
        start = today-days+1 if days else 0
        boards[days] = {col: db.execute(
            f'SELECT {col}, sum(hits) FROM scores WHERE day>=? GROUP BY {col} ORDER BY 2 DESC,1 LIMIT 50',
            (start,)).fetchall() for col in ('team', 'region', 'player')}
    total = db.execute('SELECT coalesce(sum(hits),0) FROM scores').fetchone()[0]
    return dict(total=total, online=len(online), alias=player, boards=boards, now=now)


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, mime):
        self.send_response(200)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.split('?')[0] in ('/', '/index.html', '/leaderboard'):
            self.reply((ROOT / 'index.html').read_bytes(), 'text/html')
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != '/api/board' or self.headers.get_content_type() != 'application/json':
            return self.send_error(400)
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 1024:
                raise ValueError
            payload = json.loads(self.rfile.read(length))
            with lock:
                result = leaderboard(payload)
        except (KeyError, ValueError, TypeError, RecursionError):
            return self.send_error(400)
        except OverflowError:
            return self.send_error(429)
        self.reply(json.dumps(result).encode(), 'application/json')


if __name__ == '__main__':
    host = sys.argv[1] if len(sys.argv) > 1 else '127.0.0.1'
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8765
    db = sqlite3.connect(sys.argv[3] if len(sys.argv) > 3 else ROOT / 'pasture.db', check_same_thread=False)
    db.executescript('''CREATE TABLE IF NOT EXISTS batches(player TEXT,id TEXT,ts INTEGER,n INTEGER,PRIMARY KEY(player,id));
        CREATE INDEX IF NOT EXISTS recent ON batches(player,ts);
        CREATE TABLE IF NOT EXISTS scores(day INTEGER,player TEXT,team TEXT,region TEXT,hits INTEGER,
            PRIMARY KEY(day,player,team,region));''')
    with ThreadingHTTPServer((host, port), Handler) as server:
        print(f'http://{host}:{port}/', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            db.close()
