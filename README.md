# IPTV Toolbox

抓取 `https://iptv.cqshushu.com` 的酒店/组播/咪咕直播源，并按内容重分组 + 同名多线路模糊合并，输出 APTV / TVBox 可用的 M3U。

## 功能

| 脚本 | 作用 |
|---|---|
| `scrape.py` | 抓取站点全部 IP 的频道（Playwright 真实 Chrome 绕过 JS 挑战 + 限流重试） |
| `group.py` | 频道重分组 + 同名模糊合并（CCTV1综合/CCTV1/CCTV-1 → CCTV-1；卫视去 4K/HD/SD） |

## 依赖

```bash
pip install playwright
python -m playwright install chromium
```

## 用法

### 1. 抓取

```bash
python scrape.py
# 产出 iptv_result.json / iptv_all.txt / iptv_all.m3u
```

- 用系统 Chrome（`channel="chrome"`）+ `--disable-blink-features=AutomationControlled` 绕过站点 `安全验证` JS 挑战。
- 每 IP 抽测前 5 个频道 TCP 连通，任一通即整 IP 标记「可观看」（其余频道视为可用）。
- 站点强限流（`访问过于频繁`）→ 已内置退避重试 + 断点续跑（`iptv_result.json`）。

### 2. 重分组 + 模糊合并

```bash
python group.py
# 读 C:/Users/admin/Desktop/iptv/checked.m3u8 → 写 checked_grouped.m3u8
```

分组：央视 / 卫视 / 体育 / 付费 / 少儿 / 购物 / 戏曲 / 音乐 / 纪录 / 导视 / 财经 / 法治 / 综艺 / 军事 / 影视 / 新闻 / 教育 / 时尚 / 地方·省份 / 其他。

模糊合并规则：
- `CCTV1综合 / CCTV1 / CCTV-1 / CCTV1HD / CCTV1SD / CCTV1高清` → `CCTV-1`
- `东方卫视4K / HD / SD / 高清` → `东方卫视`
- CCTV 付费频道（风云/第一剧场/世界地理/高尔夫网球…）→ 归「付费」

## 输出示例

- `output/checked_grouped.m3u8`：分组 + 合并后的 APTV 播放列表（同名频道多线路并列）。

## 说明

- 站点 IP 每分钟轮换，抓取结果是「快照」，非恒定。
- 数据来源网络公开资源，仅供学习研究。
