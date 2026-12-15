# 攻击 Dario 的马｜Claude 主题解压小游戏

[免费在线玩《攻击 Dario 的马》](https://attack-dario.pages.dev/) · [查看地区排行榜](https://attack-dario.pages.dev/leaderboard)

等 Claude 额度恢复时，来牧场玩一局。**Attack Dario** 是一款非官方中文网页小游戏，手机和电脑打开就能玩，无需下载。选鸡蛋、番茄、大粪或鞭子，点骑手 Dario 和小马会触发不同的动画和台词。

[![攻击 Dario 的马，橙衣骑手和小马在牧场上奔跑](cover.png)](https://attack-dario.pages.dev/)

## 玩法

两种模式下马都朝前跑，镜头跟随，跑速、起跳间隔和跳跃高度随机变化。选中道具后，直接点 Dario 或马，腾空时也可以命中。

* **无限解压**　打开游戏即可开始，没有时间限制。
* **限时 60 秒**　游戏中的模拟估值从 2500 亿起步，每过 1 秒增加 60 亿，上不封顶。命中降低估值，落空会断连。暂停或切换到后台时，计时和估值增长一起暂停。
* **估值归零**　首次归零触发一次破产动画。Dario 抱头落泪，马扬蹄后垂头慢走。本局估值保持为零，命中和连击继续累计。满 60 秒后展示本局成绩，不判输赢。
* **战绩**　个人纪录和成就保存在当前浏览器，可以复制战报或保存战绩图。

## 音效来源

游戏使用以下 [Creative Commons Zero 1.0（CC0）](https://creativecommons.org/publicdomain/zero/1.0/) 录音片段。人声为角色配音素材。音频经过裁剪、滤波、淡入淡出和音量调整，嵌入网页，离线也可播放。右上角的扬声器可以随时静音。

* 惊呼和叹气选自 sketchygio 的 [Male_Grunts.aiff](https://freesound.org/people/sketchygio/sounds/144907/)。
* 连击时的轻笑选自 moxobna 的 [manlaugh.wav](https://freesound.org/people/moxobna/sounds/44884/)。
* 马嘶和蹄声选自 foxen10 的 [Horse_Whinny.wav](https://freesound.org/people/foxen10/sounds/149024/)。
* 马的喷鼻声选自 o_ciz 的 [Horse(snort)_3.wav](https://freesound.org/people/o_ciz/sounds/475483/)。

## 本机试玩

双击 `index.html` 可以离线游玩。要测试共享榜单，在仓库根目录运行以下命令。

```sh
python server.py
```

用浏览器打开 [本机牧场](http://127.0.0.1:8765/) 或 [排行榜](http://127.0.0.1:8765/leaderboard)。本机服务使用 Python 标准库，首次运行会在本地创建 `pasture.db`。离线文件和网站各自保存个人战绩。

## 部署到 Cloudflare Pages

1. 在 Cloudflare 新建一个空的 D1 数据库，进入控制台，执行 [schema.sql](schema.sql) 初始化表。
2. 在 Pages 中导入本仓库，选择 `main` 作为生产分支。框架选择 `None`，构建输出目录填 `dist`，使用下面的构建命令。

   ```sh
   mkdir -p dist && cp index.html 404.html robots.txt sitemap.xml icon.png cover.png _worker.js _routes.json dist/
   ```

3. 在生产环境为 Pages 项目绑定第一步创建的 D1 数据库，变量名为 `DB`。保存后重新部署。
4. 分别用两个浏览器访问网站，检查双方的命中数是否在 `/leaderboard` 汇总。

使用其他域名部署时，请把 `index.html`、`robots.txt` 和 `sitemap.xml` 中的正式网址改成新站网址。排行榜是首页的弹窗，站点地图只列游戏首页。搜索服务的站点验证文件需由各站点所有者单独配置。

共享计数由 `_worker.js` 处理，路由见 `_routes.json`。直接使用静态托管时，需另行提供 `/api/board` 接口以启用共享榜单。

## 榜单与数据

* 公开榜单只按地区汇总命中次数，支持北京时间今日、近七天和历史累计。旧成绩按原地区合并，未设置的旧记录列为「未指定地区」。
* 公网站默认使用 Cloudflare 提供的国家或地区代码。网络出口可能与实际位置不同，可在「我的地区」手选，也可以切回自动识别。选择保存在当前浏览器，更改仅影响之后的命中。本机 Python 服务没有 Cloudflare 的识别信息，需手选地区。
* 联网时浏览器发送随机标识和带地区的命中批次。服务端用标识摘要去重、限频和统计最近 30 秒同步过的浏览器。新成绩按日期和地区合并写入，游戏数据库不保存原始网络地址。个人战绩仍在本机查看。
* 上报会做批次去重和频率限制。命中由浏览器判定，排行榜用于娱乐。

## 免费额度下的同步策略

* 每次命中立即更新本机记录。页面可见时通常每 20 秒同步一次，单批满 100 次、限时结束、打开榜单或切到后台时提前上报。离开页面可能来不及送达，未确认的批次会在下次访问时重试。
* 只在打开榜单时查询所选时间范围。云端按 20 秒的时间窗口复用同一节点的公开排名。自动识别结果、在线人数和全服总数不放入公共缓存。
* 云端按收到命中时的北京时间入榜。超过 7 天未获确认的旧批次保留本机成绩，不再补计。云端逐步清理过期批次和超过一天的在线记录，累计成绩继续保留。
* 免费额度用完或网络中断时，游戏可以继续在浏览器里运行。共享数据会延迟更新。容量取决于实际使用量，可查看 [Pages Functions 用量](https://developers.cloudflare.com/pages/functions/pricing/) 和 [D1 用量](https://developers.cloudflare.com/d1/platform/pricing/)。

本项目为非官方趣味创作，游戏台词与数值均为虚构。
