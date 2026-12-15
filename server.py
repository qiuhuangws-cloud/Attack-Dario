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
REGIONS = """
    中国 美国 日本 新加坡 韩国 英国 德国 法国 加拿大 澳大利亚 印度 意大利 巴西
    马来西亚 阿尔巴尼亚 阿尔及利亚 阿富汗 阿根廷 阿拉伯联合酋长国 阿鲁巴 阿曼 阿塞拜疆 埃及 埃塞俄比亚 爱尔兰 爱沙尼亚
    安道尔 安哥拉 安圭拉 安提瓜和巴布达 奥地利 奥兰群岛 巴巴多斯 巴布亚新几内亚 巴哈马 巴基斯坦 巴拉圭 巴勒斯坦领土 巴林
    巴拿马 白俄罗斯 百慕大 保加利亚 北马里亚纳群岛 北马其顿 贝宁 比利时 冰岛 波多黎各 波兰 波斯尼亚和黑塞哥维那 玻利维亚
    伯利兹 博茨瓦纳 不丹 布基纳法索 布隆迪 布韦岛 朝鲜 赤道几内亚 丹麦 东帝汶 多哥 多米尼加共和国 多米尼克
    俄罗斯 厄瓜多尔 厄立特里亚 法罗群岛 法属波利尼西亚 法属圭亚那 法属南部领地 法属圣马丁 梵蒂冈 菲律宾 斐济 芬兰 佛得角
    福克兰群岛 冈比亚 刚果（布） 刚果（金） 哥伦比亚 哥斯达黎加 格林纳达 格陵兰 格鲁吉亚 根西岛 古巴 瓜德罗普 关岛
    圭亚那 哈萨克斯坦 海地 荷兰 荷属加勒比区 荷属圣马丁 赫德岛和麦克唐纳群岛 黑山 洪都拉斯 基里巴斯 吉布提 吉尔吉斯斯坦 几内亚
    几内亚比绍 加纳 加蓬 柬埔寨 捷克 津巴布韦 喀麦隆 卡塔尔 开曼群岛 科科斯（基林）群岛 科摩罗 科特迪瓦 科威特
    克罗地亚 肯尼亚 库克群岛 库拉索 拉脱维亚 莱索托 老挝 黎巴嫩 立陶宛 利比里亚 利比亚 列支敦士登 留尼汪
    卢森堡 卢旺达 罗马尼亚 马达加斯加 马恩岛 马尔代夫 马耳他 马拉维 马里 马绍尔群岛 马提尼克 马约特 毛里求斯
    毛里塔尼亚 美国本土外小岛屿 美属萨摩亚 美属维尔京群岛 蒙古 蒙特塞拉特 孟加拉国 秘鲁 密克罗尼西亚 缅甸 摩尔多瓦 摩洛哥 摩纳哥
    莫桑比克 墨西哥 纳米比亚 南非 南极洲 南乔治亚和南桑威奇群岛 南苏丹 瑙鲁 尼加拉瓜 尼泊尔 尼日尔 尼日利亚 纽埃
    挪威 诺福克岛 帕劳 皮特凯恩群岛 葡萄牙 瑞典 瑞士 萨尔瓦多 萨摩亚 塞尔维亚 塞拉利昂 塞内加尔 塞浦路斯
    塞舌尔 沙特阿拉伯 圣巴泰勒米 圣诞岛 圣多美和普林西比 圣赫勒拿 圣基茨和尼维斯 圣卢西亚 圣马力诺 圣皮埃尔和密克隆群岛 圣文森特和格林纳丁斯 斯里兰卡 斯洛伐克
    斯洛文尼亚 斯瓦尔巴和扬马延 斯威士兰 苏丹 苏里南 所罗门群岛 索马里 塔吉克斯坦 台湾 泰国 坦桑尼亚 汤加 特克斯和凯科斯群岛
    特立尼达和多巴哥 突尼斯 图瓦卢 土耳其 土库曼斯坦 托克劳 瓦利斯和富图纳 瓦努阿图 危地马拉 委内瑞拉 文莱 乌干达 乌克兰
    乌拉圭 乌兹别克斯坦 西班牙 西撒哈拉 希腊 新喀里多尼亚 新西兰 匈牙利 叙利亚 牙买加 亚美尼亚 也门 伊拉克
    伊朗 以色列 印度尼西亚 英属维尔京群岛 英属印度洋领地 约旦 越南 赞比亚 泽西岛 乍得 直布罗陀 智利 中非共和国
    中国澳门特别行政区 中国香港特别行政区
    其他
""".split()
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
    days = payload.get('days', 1)
    if type(days) is not int or days not in (1, 7, 0):
        raise ValueError
    batch = payload.get('batch')
    now = int(time.time())
    today = (now + 28800) // 86400
    if batch is not None:
        if not isinstance(batch, dict):
            raise ValueError
        key, n = token(batch['key']), batch['n']
        region = batch['region']
        if region == '自动':
            region = '未选择'
        if type(n) is not int or not 1 <= n <= 100 or (region != '未选择' and region not in REGIONS):
            raise ValueError
        with db:
            if not db.execute('SELECT 1 FROM batches WHERE player=? AND id=?', (player, key)).fetchone():
                recent = db.execute('SELECT sum(n) FROM batches WHERE player=? AND ts>?', (player, now-10)).fetchone()[0]
                if (recent or 0) + n > 250:
                    raise OverflowError
                db.execute('INSERT INTO batches VALUES(?,?,?,?)', (player, key, now, n))
                db.execute('''INSERT INTO scores VALUES(?,?,?,?,?)
                    ON CONFLICT(day,player,team,region) DO UPDATE SET hits=hits+excluded.hits''',
                           (today, '', '', region, n))
    online[player] = now
    for name in list(online):
        if now - online[name] > 30:
            del online[name]
    total = db.execute('SELECT coalesce(sum(hits),0) FROM scores').fetchone()[0]
    response = dict(total=total, online=len(online), autoRegion='未选择', now=now)
    if payload.get('detail', True):
        start = today-days+1 if days else 0
        rows = db.execute('SELECT region, sum(hits) FROM scores WHERE day>=? GROUP BY region ORDER BY 2 DESC,1',
                          (start,)).fetchall()
        response['boards'] = {days: {'region': rows}}
        if payload.get('needRegions'):
            response['regions'] = REGIONS
    return response


PUBLIC_FILES = {
    '/robots.txt': 'text/plain', '/sitemap.xml': 'application/xml',
    '/icon.png': 'image/png', '/cover.png': 'image/png',
}


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, mime, status=200):
        self.send_response(status)
        self.send_header('Content-Type', mime if mime == 'image/png' else mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split('?')[0]
        if path in ('/', '/index.html', '/leaderboard'):
            self.reply((ROOT / 'index.html').read_bytes(), 'text/html')
        elif path in PUBLIC_FILES:
            self.reply((ROOT / path[1:]).read_bytes(), PUBLIC_FILES[path])
        else:
            self.reply((ROOT / '404.html').read_bytes(), 'text/html', 404)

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
