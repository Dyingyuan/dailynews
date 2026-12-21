# Daily News —— AI、宠物与游戏热点日报

本仓库是 [AIHOT](https://github.com/KKKKhazix/AIHOT) 引擎的定制版，站点名 **Daily News**，把话题从纯 AI
扩展为 **AI + 宠物 + 游戏** 三个方向，并接入了一批中文游戏媒体。

上游引擎、精选流程、聚簇和热度算法都没动，改的是「信源 / 栏目 / 提示词 / 门槛 / 站点文案」这几层。

## 相对上游改了什么

| 文件 | 改动 |
|---|---|
| `industry/taxonomy.ts` | 新增 `pet`（宠物）、`game`（游戏）两个栏目；新增分类标签「宠物动态 / 游戏动态」、主题标签「宠物健康 / 宠物用品 / 主机/PC / 手游 / 电竞」以及同义词映射 |
| `industry/sources.json` | 信源从 18 个扩到 32 个：新增 11 个英文宠物/游戏源 + 3 个中文游戏源（见下表） |
| `industry/prompts/prefilter.md` | 预筛改为三方向宽召回，明确宠物/游戏放行口径 |
| `industry/prompts/selection-score.md` | 打分五轴对所有领域一视同仁，补充宠物/游戏高价值与低价值条目 |
| `industry/prompts/structure.md`、`rules-domain.md` | 主题范围与领域翻译规则改为 AI/宠物/游戏 |
| `industry/selection.ts` | 入选门槛 `{T1: 60, T1_5: 40, T2: 76}`，给新源分出 T1_5 档 |
| `site/site.ts` | 站名 Daily News、标题/描述/关键词/大标题等文案 |
| `setup_env.py`、`start.sh` | 非 Docker 部署用的建库/写 `.env`/启动脚本 |

### 新增信源

**英文（tier = T1_5）**

- 游戏：IGN、GameSpot、VG247、Eurogamer、PC Gamer、Rock Paper Shotgun、Polygon、GamesIndustry.biz
- 宠物：The Guardian · Pets、PetfoodIndustry、Veterinary Practice News

**中文游戏（`web_list` 直抓 HTML，tier = T1_5）**

| id | 页面 | 覆盖 |
|---|---|---|
| `web-gamersky-news` | https://www.gamersky.com/news/ | 主机 / PC / 综合 |
| `web-gamersky-shouyou` | https://shouyou.gamersky.com/ | 手游 |
| `web-17173-news` | https://news.17173.com/ | 网游 / 手游综合 |
| `web-3dmgame-news` | https://www.3dmgame.com/news/ | 主机 / PC / 手游 / 电竞（经 Jina，见下） |

中文 `web_list` 源的配置要点见下文「踩坑记录」。

### 3DM 为什么走 Jina

新加坡机房直连 `www.3dmgame.com` 被它家 CDN（kkddosdns）直接拒，TCP 连接 20 秒超时（HTTP、手机版、子域名全试过）。
但 `r.jina.ai` 能正常渲染它的列表页和正文，所以这个源配成：

```json
{
  "url": "https://r.jina.ai/https://www.3dmgame.com/news/",
  "parseMode": "html",
  "itemSelector": "div.Revision_list ul li",
  "linkSelector": "a.bt",
  "titleSelector": "a.bt",
  "publishedAtSelector": ".bq .time",
  "publishedAtUtcOffset": "+08:00"
}
```

配置方式有三点要注意：

1. **`parseMode: "html"`**——列表页的日期（`<span class="time">2026-12-21 11:29:52</span>`）只有 HTML 里有，
   默认的 Jina Markdown 会把日期丢掉。
2. **`JINA_API_KEY`**——引擎原本要求必须配 Jina key 才会走这条路（`jinaConfigured()`）。正式用法是填真 key
   （`JINA_API_KEY=jina_...`）；本项目 `packages/backend/src/providers/jina.ts` 另打了个小补丁：key 为
   `anonymous` 时请求不带 `Authorization` 头，走 r.jina.ai 的免密钥额度（约 20 次/分钟），没 key 时的应急开关。
3. **`budgets` 表的 jina 行要调大**——默认 `per_minute=5`，一次抓 8 篇正文只能用 4 篇，剩下的
   `body_status=unconfirmed`（没正文 → `prefilter` 返回 null → 永远不会入选）。把它改成
   `per_minute=15, per_hour=100, per_day=500` 就稳了。

正文抓取不用额外配置：`content/extract.ts` 直连失败会自动回落到 Jina（`body_fallback`）。

## 非 Docker 部署（Linux 服务器）

宿主没有 Docker 也能跑，条件是 **Node 24 + PostgreSQL 17 + 一个 OpenAI 兼容的模型 API Key**。

```bash
# 1. 装依赖
apt-get install -y postgresql-17 nodejs npm tmux
npm ci                       # 内存紧张时加 NODE_OPTIONS=--max-old-space-size=1536

# 2. 建库 + 写 .env（会把 DEEPSEEK_API_KEY 从 /root/.hermes/.env 读出来，也可自行改脚本）
python3 setup_env.py

# 3. 迁移 + 种子信源
node --env-file=.env scripts/migrate.ts     # 166 个迁移
node --env-file=.env scripts/seed.ts        # 从 industry/sources.json 增量入库（可重复执行）

# 4. 构建前端
npm run build -w @aihot/web

# 5. 启动（API 默认 3000，被占用时改 .env 的 API_PORT）
bash start.sh                                # 起 postgres（pg_ctl）+ tmux: aihot-api / aihot-worker
```

要点：

- 非 Docker 下 `.env` 必须有 `DATABASE_URL`（`setup_env.py` 已追加）与 `AIHOT_DATA_DIR`；
  `npm run db:migrate` 会读 `.env`。
- API 端口由 `API_PORT` 决定；`SITE_URL` 要改成对外访问地址（RSS / 日报链接会用它）。
- 对外暴露用 Cloudflare quick tunnel 或反代即可，例如
  `cloudflared tunnel --url http://127.0.0.1:3100`。
- 日报在每天 `08:00`（`Asia/Shanghai`，见 `EDITION_TIMES.daily`）由 worker 生成；
  没有可评判的文章时会记 `nothing judged in its window`。

## 踩坑记录

1. **提示词改动必须重启 api + worker。** 提示词在模块加载时就被读走
   （`export const SCORE_SYSTEM = promptText("selection-score")`），改了 `.md` 不重启不生效。
   改完用 `rerun(articleId, "analyze", randomUUID(), "operator")`（`packages/backend/src/admin/content.ts`）重跑评分。
2. **`articles.published_at IS NULL` → `publications.eligible = false` → 永远进不了精选。**
   中文 `web_list` 列表页日期经常只有「12-14」没有年份，要配 `detail` 规则去详情页取完整时间：
   ```json
   {
     "url": "https://shouyou.gamersky.com/",
     "itemSelector": "ul.Rtext li",
     "linkSelector": "a",
     "titleSelector": ".tit a",
     "publishedAtUtcOffset": "+08:00",
     "detail": {
       "publishedAtSelector": ".Mid2L_tit .detail",
       "publishedAtRegex": "(\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}:\\d{2})",
       "maxFetches": 10
     }
   }
   ```
   **`detail.maxFetches` 默认 0，不写就永远不抓详情页。** 一次最多补 10 篇，按列表顺序循环补。
3. **新源评分普遍偏低，进不了精选。** 不要一刀切降 T2 门槛，把新源定为 `T1_5` 分级、
   门槛设 40（`industry/selection.ts`），并确认提示词里五轴对所有领域一视同仁。
4. **中文站连通性（从新加坡机房实测）**：可通 `shouyou.gamersky.com`、`www.gamersky.com/news/`、
   `news.17173.com`；3DM、游研社、游戏葡萄、触乐、机核、GameLook、游侠、多玩、indienova 超时；
   `keylol.com`（SteamCN）RSS 全是加速器/兑换码噪音，不接；TapTap 是 JS 渲染。
5. 修改 `sources.json` 后跑 `node --env-file=.env scripts/seed.ts` 是增量的（输出 `N added, M already there`）；
   若只改 DB 不写 json，下次 seed 会被覆盖，两边要一起改。

## 日常运营

- 加/删信源：改 `industry/sources.json` → 跑 `npm run seed`（或 `node --env-file=.env scripts/seed.ts`）。
- 看后台：`/admin`；精选门槛在 `industry/selection.ts`，栏目/标签在 `industry/taxonomy.ts`。
- 站点对外接口：`/api/v1/items?category=game|pet`、`/api/v1/dailies/latest`、`/feed.xml`、`/openapi-v1.json`。

## 许可

沿用上游 MIT License。原项目 [AIHOT](https://github.com/KKKKhazix/AIHOT) 作者：数字生命卡兹克。
