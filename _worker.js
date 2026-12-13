// 公开试玩版的共享榜单。主页由 Pages 直接提供。
const teams = new Set('散户,Claude Pro,Claude Max,Claude Code,API 用户,被封号用户,ChatGPT,Gemini,DeepSeek,本地模型'.split(','))
const regions = new Set('未选择,中国,美国,日本,新加坡,韩国,英国,德国,法国,加拿大,澳大利亚,印度,意大利,巴西,马来西亚,其他'.split(','))
const token = x => typeof x === 'string' && /^[a-f0-9]{32}$/.test(x)
const alias = player => '玩家' + player.slice(0, 10)
const groups = new Set(['team', 'region', 'player'])
const periods = new Set([1, 7, 0])
const receiptLifetime = 7 * 86400

function reply(body, status = 200) {
  return Response.json(body, {status, headers: {'Cache-Control': 'no-store'}})
}

async function playerId(id) {
  const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(id))
  return Array.from(new Uint8Array(bytes, 0, 16), n => n.toString(16).padStart(2, '0')).join('')
}

async function leaderboard(db, {id, batch, detail, group, days}, origin, ctx) {
  const player = await playerId(id)
  const now = Math.floor(Date.now() / 1000)
  const today = Math.floor((now + 28800) / 86400)
  const expired = batch && batch.sentAt < now - receiptLifetime
  // 只缓存当前榜单的公开行，不能把个人代号、在线数或写入确认一起缓存。
  const cache = caches.default
  let key, rows
  if (detail) {
    key = new Request(origin + '/board-cache/v1/' + today + '/' + days + '/' + group + '/' + Math.floor(now / 20))
    if (!batch) {
      try {
        const cached = await cache.match(key)
        if (cached) rows = await cached.json()
      } catch (error) {
        console.warn('读取榜单缓存失败', error.message)
      }
    }
  }
  const statements = [
    db.prepare(`INSERT INTO pasture_online(player, seen) VALUES (?, ?)
      ON CONFLICT(player) DO UPDATE SET seen = excluded.seen
      WHERE pasture_online.seen <= excluded.seen - 8`).bind(player, now)
  ]

  if (batch && !expired) {
    // 同一事务内先更新两个计数，再记批次。重试只返回已确认的成绩。
    const accept = `NOT EXISTS (SELECT 1 FROM pasture_batches WHERE player = ?1 AND token = ?2)
      AND (SELECT COALESCE(SUM(hits), 0) FROM pasture_batches
           WHERE player = ?1 AND received > ?3 - 10) + ?4 <= 250`
    const args = [player, batch.key, now, batch.n]
    statements.push(
      db.prepare(`INSERT INTO pasture_scores(day, player, team, region, hits)
        SELECT ?5, ?1, ?6, ?7, ?4 WHERE ${accept}
        ON CONFLICT(day, player, team, region) DO UPDATE SET hits = hits + excluded.hits`)
        .bind(...args, today, batch.team, batch.region),
      db.prepare(`UPDATE pasture_total SET hits = hits + ?4 WHERE id = 1 AND ${accept}`).bind(...args),
      db.prepare(`INSERT INTO pasture_batches(player, token, received, hits)
        SELECT ?1, ?2, ?3, ?4 WHERE ${accept}`).bind(...args),
      db.prepare('SELECT 1 FROM pasture_batches WHERE player = ? AND token = ?').bind(player, batch.key)
    )
  }
  const receipt = statements.length - 1
  // 仅清理临时信息。每次最多回收一小批，历史成绩和总数保留。
  statements.push(
    db.prepare(`DELETE FROM pasture_online WHERE rowid IN
      (SELECT rowid FROM pasture_online WHERE seen < ? ORDER BY seen LIMIT 8)`).bind(now - 86400),
    db.prepare(`DELETE FROM pasture_batches WHERE rowid IN
      (SELECT rowid FROM pasture_batches WHERE received < ? ORDER BY received LIMIT 16)`).bind(now - receiptLifetime - 600)
  )
  const summary = statements.length
  statements.push(db.prepare(`SELECT hits AS total,
    (SELECT COUNT(*) FROM pasture_online WHERE seen >= ?) AS online FROM pasture_total WHERE id = 1`).bind(now - 30))
  if (detail && !rows) {
    statements.push(db.prepare(`SELECT ${group} AS label, SUM(hits) AS score FROM pasture_scores
      WHERE day >= ? GROUP BY ${group} ORDER BY score DESC, label LIMIT 50`).bind(days ? today - days + 1 : 0))
  }
  const result = await db.batch(statements)
  if (batch && !expired && !result[receipt].results.length) return reply({error:'请稍后再同步'}, 429)
  const counts = result[summary].results[0]
  if (!counts) return reply({error:'请完成数据库初始化'}, 503)
  const response = {...counts, alias:alias(player), now}
  if (expired) response.expired = true
  if (detail) {
    if (!rows) {
      rows = result[summary + 1].results.map(row => [group === 'player' ? alias(row.label) : row.label, row.score])
      const snapshot = Response.json(rows, {headers:{'Cache-Control':'public, max-age=20'}})
      ctx.waitUntil(cache.put(key, snapshot).catch(error => console.warn('保存榜单缓存失败', error.message)))
    }
    response.boards = {[days]:{[group]:rows}}
  }
  return reply(response)
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url)
    if (url.pathname === '/leaderboard/') return Response.redirect(new URL('/leaderboard', url), 302)
    if (url.pathname === '/leaderboard') return env.ASSETS.fetch(new Request(new URL('/', url), request))
    if (url.pathname !== '/api/board') return env.ASSETS.fetch(request)
    if (request.method !== 'POST') return reply({error:'仅限 POST'}, 405)
    const origin = request.headers.get('Origin')
    if (origin && origin !== url.origin) return reply({error:'来源不匹配'}, 403)
    if (request.headers.get('Content-Type')?.split(';')[0].trim() !== 'application/json') {
      return reply({error:'请求格式错误'}, 415)
    }
    if (!request.body) return reply({error:'缺少请求内容'}, 400)
    const reader = request.body.getReader()
    const bytes = new Uint8Array(1024)
    let size = 0
    for (;;) {
      const {done, value} = await reader.read()
      if (done) break
      if (size + value.length > bytes.length) {
        await reader.cancel()
        return reply({error:'请求过大'}, 413)
      }
      bytes.set(value, size)
      size += value.length
    }
    let payload
    try {
      payload = JSON.parse(new TextDecoder().decode(bytes.subarray(0, size)))
    } catch {
      return reply({error:'无法解析请求'}, 400)
    }
    const batch = payload?.batch
    if (!token(payload?.id) || typeof payload.detail !== 'boolean' ||
        (payload.detail && (!groups.has(payload.group) || !periods.has(payload.days))) ||
        (batch != null && (!token(batch.key) || !Number.isInteger(batch.n) || batch.n < 1 || batch.n > 100 ||
         !Number.isSafeInteger(batch.sentAt) || batch.sentAt > Math.floor(Date.now()/1000) + 600 ||
         !teams.has(batch.team) || !regions.has(batch.region)))) {
      return reply({error:'无效的成绩'}, 400)
    }
    if (!env.DB) return reply({error:'尚未绑定 DB'}, 503)
    try {
      return await leaderboard(env.DB, payload, url.origin, ctx)
    } catch (error) {
      console.error('榜单读写失败', error.message)
      return reply({error:'榜单暂时不可用'}, 503)
    }
  }
}
