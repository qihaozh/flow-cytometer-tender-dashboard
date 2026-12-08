# 中国流式细胞仪招投标 / 中标信息看板

一个静态网页看板，汇总中国公开的**流式细胞仪整机**招标、中标/成交、合同公告的表面信息（不下载招标文件），并提供按大区/省份、金额档、品牌、中标单位、时间趋势的统计分析。数据由 GitHub Actions **每周自动抓取更新**并发布到 GitHub Pages。

## 看板功能

页面分为左侧导航的两个页面：**1 · 数据看板**（KPI + 统计图）与 **2 · 明细**（公告表格）；顶部筛选栏在两个页面间共享。每张统计图右上角有放大按钮，可在弹窗中放大查看（Esc 或点击遮罩关闭）。

- **总览指标**：公告数、中标总金额、中位/平均中标金额、采购单位数、中标单位数
- **按地域**：七大区（华东/华南/华北/华中/西南/西北/东北）+ 省份下钻（点击大区柱子即筛选）
- **按金额档**：低 <100 万、中 100–300 万、高 >300 万，金额缺失单列“未公开”
- **按公司**：品牌（BD碧迪、贝克曼库尔特、赛默飞、Cytek、迈瑞、厦泰、安捷伦(艾森)、美天旎、索尼，以及识别到的其他品牌）与**中标单位**（多为代理商）分开统计；品牌 × 大区交叉
- **时间趋势**：月度公告数与金额
- 采购单位 Top 15
- **明细表**：多条件筛选（类型/日期/大区/省份/金额档/品牌）、排序、分页、原文链接，可下载筛选结果 CSV

默认展示“中标/成交”公告（跨平台重复发布的同一结果已去重），可切换为招标公告、合同等。

「开始日期」和「结束日期」可直接输入 `YYYY-MM-DD`，按 Enter 或离开输入框应用；留空可清除对应日期。日期输入框不会弹出日历，只有右侧日历按钮会打开日历（也可用 Tab 聚焦按钮后按 Enter）。日历内可直接选择年份、用左右按钮切换月份，选中具体日期后才应用筛选；可用 Tab 切换控件、方向键移动日期、Enter 确认、Esc 取消。

## 设备维度（型号系列 / 设备类型 / 用途）

三个字段只从**每条公告自身**的标题、标的表格中的型号，以及正文中提到“流式”的短行提取；不从同项目其他公告继承。较长的技术参数段落、含“升级/兼容/参考/不低于”等字样的行不参与匹配，避免把“可升级到光谱流式”这类描述误判。无法识别时记为“未识别”。规则见 `scraper/instruments.py`。

- **型号系列**：子型号归并到系列（CytoFLEX S/LX/V → Beckman CytoFLEX；FACSAria III/Fusion → BD FACSAria；FACSymphony A1/A3 → BD FACSymphony；LSRFortessa X-20 → BD LSRFortessa），但功能、技术或注册属性不同的产品线单独统计：分选型（CytoFLEX SRT、Aurora CS）、光谱型（CytoFLEX mosaic、FACSymphony A5 SE、NovoCyte Opteon）、临床型（DxFLEX、Northern Lights-CLC、NovoCyte Dx/D 系列）。
- **设备类型**：光谱流式 / 传统流式 / 质谱流式。依据优先级：① 识别到的型号系列；② 标题或型号中出现“光谱流式/全光谱/光谱分选”等（“质谱流式”单独归类）；③ 只生产一类设备的品牌（如迈瑞、唯公、优利特等为传统流式）。成像流式（ImageStream、Attune CytPix）计入传统流式。
- **设备用途（推断）**：临床 CLC / 科研 RUO，全部为推断，并在 `usage_basis` 中注明依据：① 型号注册属性（如 DxFLEX、FACSLyric、FACSCanto II、Navios、BriCyte、NL-CLC、NovoCyte Dx 为临床；分选型、光谱型及 CytoFLEX、FACSymphony、LSRFortessa、Attune 等为科研）；② 标题关键词（科研/实验室/学科/平台 → RUO；检验科/临床检验/诊断 → CLC）；③ 采购单位类型（医院/疾控/妇幼/血站 → CLC；大学/学院/研究所/研究院/实验室 → RUO）。

## 数据字段

| 字段 | 说明 |
|---|---|
| `title` / `project_code` | 项目名称 / 项目编号 |
| `buyer` | 采购单位 |
| `province` / `region` | 省份 / 大区 |
| `notice_type` | 招标公告、中标/成交、合同、终止/废标、更正 |
| `publish_date` | 发布日期 |
| `winners` | 中标（成交）单位 |
| `award_amount` / `amount_tier` | 中标金额（元）/ 金额档；`amount_note=sum-of-packages` 表示多包合计 |
| `budget` | 预算金额（若招标公告中可提取，按项目编号关联到结果公告） |
| `brands` / `models` | 品牌 / 型号（仅来自该条公告自身正文的“主要标的信息”等；不会从同项目其他公告带入，因此招标公告通常无品牌） |
| `url` / `source_link` | 平台公告链接 / 原始发布网站链接 |

输出文件：`data/announcements.json`（看板使用）、`data/announcements.csv`（Excel 可直接打开）、`data/meta.json`（更新时间、数量、字段覆盖率）。原始公告正文存于 `data/raw/ggzy/YYYY-MM.jsonl`，便于改进提取规则后离线重建，无需重新抓取。

## 数据来源与过滤规则

- **主来源：全国公共资源交易平台 [ggzy.gov.cn](https://www.ggzy.gov.cn)**。该平台汇集各省公共资源交易中心及政府采购公告（大量公告与中国政府采购网同源），近一年数据走 `/information/pubTradingInfo/getTradList`，更早数据走 `/his/...` 历史接口。关键词：`流式细胞`、`流式分选`、`流式分析仪`，按月分窗口查询（接口单次最多 1000 条）。
- **中国政府采购网 (ccgp.gov.cn)**：实测搜索接口对频繁访问会立即返回“您的访问过于频繁”页面，境外 IP（GitHub Actions）访问首页返回 403，因此暂不作为自动化来源。
- **品类过滤（仅整机）**：标题需包含“流式…仪/系统/设备/分选”等仪器字样；排除维保/维修/保修/租赁/升级/服务/报废转让等项目，排除纯试剂/耗材/抗体项目（含“流式细胞仪试剂/耗材”）。更正公告保留在明细中但不抓正文。规则见 `scraper/filters.py`。
- **礼貌抓取**：单线程、每次请求间隔 1.5–3 秒（可调）、指数退避重试、遇限流长时间等待；以平台公告 ID/URL 增量去重，已抓取正文的公告不会重复请求。
- **一年以前的公告正文（`/his/` 页面）限流更严**：实测本地境内 IP 首次请求即返回 `{"code":800,"message":"您的操作过于频繁。"}`，而 GitHub Actions runner 以约 5 秒间隔可全部抓取。抓取器对 `/his/` 使用单独的慢速会话（`--his-delay`，默认 6 秒）；连续 3 次限流即在本次运行中跳过该端点，未抓到的公告保持“待抓取”，下次运行自动重试。

## 本地运行

```bash
pip install -r requirements.txt

# 历史回溯（约 3 年；列表约 400 次请求，正文约 2000 次请求）
python -m scraper list --since 2023-12-01
python -m scraper details
python -m scraper build

# 增量更新（周更所用命令：重扫最近 45 天列表 + 抓新正文 + 重建）
python -m scraper update --days 45

# 本地预览看板：必须在仓库根目录启动（不要 cd 到 site/，也不要直接双击 index.html），
# 然后打开 http://localhost:8000/site/ 。更新代码或数据后若页面异常，按 Ctrl+F5 强制刷新。
python -m http.server 8000
```

## 每周自动更新与部署

- `.github/workflows/update-data.yml`：每周一 09:00（北京时间）运行 `python -m scraper update`，将 `data/` 变更提交回 `main`，然后调用 Pages 部署。也可在 Actions 页面手动触发（可指定回扫天数）。
- `.github/workflows/pages.yml`：`site/` 或 `data/` 变更推送到 `main` 时，将 `site/` 与 `data/*.json|csv` 组装后发布到 GitHub Pages。
- 首次使用需在仓库 **Settings → Pages → Build and deployment → Source** 选择 **GitHub Actions**。注意：私有仓库使用 GitHub Pages 需要 GitHub Pro/Team 等付费计划；否则可将仓库设为公开，或下载 `site/` + `data/` 自行托管。

### 境外 IP 访问限制与自托管 Runner

已实测：GitHub 托管的境外 runner 可以正常访问 ggzy.gov.cn 的列表接口与公告页；ccgp.gov.cn 首页返回 403。若将来 ggzy 也屏蔽境外 IP，可任选：

1. **自托管 runner（推荐）**：在境内机器上按 *Settings → Actions → Runners → New self-hosted runner* 注册 runner，然后在 *Settings → Secrets and variables → Actions → Variables* 新建变量 `SCRAPER_RUNNER=self-hosted`。周更任务会自动改在该 runner 上运行（部署任务仍在 GitHub 托管 runner 上）。
2. **本地手动/定时运行**：在境内电脑执行 `python -m scraper update`，再 `git add data`、`git commit`、`git push`（可用 Windows 任务计划程序或 cron 每周执行），推送后 `pages.yml` 会自动重新部署。

## 已知限制

- 当前数据（2023-12 ~ 2026-12）：2,340 条原始公告 → 2,144 条流式细胞仪整机相关公告（排除维保 119、试剂耗材 77），其中中标/成交去重后 628 条。中标结果字段提取率：中标单位 95%、中标金额 92%、采购单位 99%、品牌 58%、预算 62%（详见 `data/meta.json`）。
- 中标金额、品牌/型号均为从公告正文自动提取，格式不统一的公告可能缺失或误差；看板中“原文”链接可核对。
- 多包/多品目项目：若无法定位流式细胞仪所在包，金额按各包合计并标注“多包合计”，可能高估流式细胞仪本身金额。
- 投标人数：多数公告不公开，覆盖率约 1%，已从看板和数据中移除。
- 部分平台转载的公告正文只有摘要（如部分产权交易所），字段可能为空。
- 中标单位通常是经销/代理商，与品牌（制造商）分开统计。
