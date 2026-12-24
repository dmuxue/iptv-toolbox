#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
抓取 https://iptv.cqshushu.com/index.php 所有 IP 的所有频道
按 酒店/咪咕/组播/其他 分类，输出 TXT / M3U / JSON。
规则：一个 IP 里只要有一个频道可连通，该 IP 其余频道均视为可观看。
"""
import re, json, os, time, socket
from playwright.sync_api import sync_playwright

BASE = "https://iptv.cqshushu.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
TYPE_MAP = {"hotel": "酒店", "migu": "咪咕", "multicast": "组播", "other": "其他"}
TYPES = ["hotel", "multicast", "migu", "other"]
OUTDIR = os.path.dirname(os.path.abspath(__file__))
RESUME = os.path.join(OUTDIR, "iptv_result.json")


def goto(pg, url, wait=2.0):
    try:
        pg.goto(url, timeout=35000, wait_until="load")
    except Exception:
        pass
    for _ in range(8):
        time.sleep(wait)
        try:
            c = pg.content()
            return c
        except Exception:
            time.sleep(1)
    return ""


def parse_index(html):
    """从索引页解析 IP 行。"""
    out = []
    # 逐行匹配 <tr> ... </tr>
    rows = re.findall(
        r"gotoIP\('([^']+)',\s*'([a-z]+)'\)[\s\S]{0,400}?"
        r"</tr>", html)
    # 更稳的方式：按 token 定位
    for m in re.finditer(r"gotoIP\('([^']+)',\s*'([a-z]+)'\)", html):
        token, rtype = m.group(1), m.group(2)
        seg = html[m.start(): m.start() + 500]
        ipm = re.search(r"ip-link[^>]*>\s*([\d\.]+)\s*</a>", seg)
        cntm = re.search(r"<strong[^>]*>(\d+)</strong>", seg)
        labm = re.search(r"data-label=\"类型:\">\s*([^<]+?)\s*</td>", seg)
        out.append({
            "token": token, "type": rtype,
            "ip": ipm.group(1).strip() if ipm else "",
            "count": cntm.group(1) if cntm else "",
            "type_label": labm.group(1).strip() if labm else TYPE_MAP.get(rtype, rtype),
        })
    return out


def enumerate_ips(pg):
    ips, seen = [], set()
    for t in TYPES:
        pgno = 1
        while pgno <= 300:
            html = goto(pg, f"{BASE}/index.php?t={t}&province=all&limit=6&page={pgno}")
            rows = parse_index(html)
            if not rows:
                break
            for r in rows:
                if r["token"] in seen:
                    continue
                seen.add(r["token"])
                ips.append(r)
            pgno += 1
    return ips


def parse_channels(txt):
    chans = []
    for line in txt.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "," in line:
            name, u = line.split(",", 1)
            chans.append({"name": name.strip(), "url": u.strip()})
    return chans


def get_channels(pg, token, t, retries=5):
    for _ in range(retries):
        html = goto(pg, f"{BASE}/index.php?p={token}&t={t}", wait=2.0)
        m = re.search(r"\?s=([A-Za-z0-9_\-]+)", html)
        if m:
            s_token = m.group(1)
            for _ in range(3):
                txt = goto(pg, f"{BASE}/index.php?s={s_token}&t={t}&channels=1&format=txt", wait=2.0)
                chans = parse_channels(txt)
                if chans:
                    return chans
        time.sleep(1.2)
    return []


def test_reachable(urls, timeout=3, max_test=5):
    n = 0
    for u in urls:
        if n >= max_test:
            break
        n += 1
        m = re.search(r"https?://([^/:]+)(?::(\d+))?", u)
        if not m:
            continue
        host, port = m.group(1), int(m.group(2) or 80)
        try:
            s = socket.create_connection((host, port), timeout=timeout)
            s.close()
            return True
        except Exception:
            continue
    return False


def main():
    # 断点续跑
    done = {}
    if os.path.exists(RESUME):
        try:
            for r in json.load(open(RESUME, encoding="utf-8")):
                if r.get("channels"):
                    done[r["token"]] = r
        except Exception:
            done = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome", headless=True,
            args=["--disable-blink-features=AutomationControlled"])
        ctx = browser.new_context(user_agent=UA, locale="zh-CN")
        pg = ctx.new_page()

        ips = enumerate_ips(pg)
        print(f"本次枚举到 {len(ips)} 个 IP（已去重）")
        # 按类型统计
        from collections import Counter
        print("类型分布:", dict(Counter(x["type"] for x in ips)))

        result = []
        for i, ip in enumerate(ips):
            if ip["token"] in done:
                result.append(done[ip["token"]])
                continue
            t = ip["type"]
            chans = get_channels(pg, ip["token"], t)
            ip["channels"] = chans
            urls = [c["url"] for c in chans]
            ip["reachable"] = test_reachable(urls) if urls else False
            ip["channel_count_actual"] = len(chans)
            result.append(ip)
            print(f"[{i+1}/{len(ips)}] {ip['ip'] or ip['token']:16s} "
                  f"{TYPE_MAP.get(t,t)} 频道={len(chans)} 可观看={ip['reachable']}")
            # 增量保存
            json.dump(result, open(RESUME, "w", encoding="utf-8"),
                      ensure_ascii=False, indent=2)
        browser.close()

    # 最终输出
    by_type = {}
    for ip in result:
        by_type.setdefault(ip["type"], []).append(ip)

    txt_lines, m3u_lines = [], ["#EXTM3U"]
    for t, label in TYPE_MAP.items():
        ips_t = by_type.get(t, [])
        if not ips_t:
            continue
        txt_lines.append(f"# ===== {label} ({len(ips_t)} 个IP) =====")
        for ip in ips_t:
            st = "可观看" if ip["reachable"] else "不通"
            txt_lines.append(f"# IP:{ip['ip']} 频道数:{ip['channel_count_actual']} 状态:{st} 类型:{ip['type_label']}")
            for c in ip["channels"]:
                txt_lines.append(f"{c['name']},{c['url']}")
                m3u_lines.append(f'#EXTINF:-1 group-title="{label}",{c["name"]}')
                m3u_lines.append(c["url"])
            txt_lines.append("")

    with open(os.path.join(OUTDIR, "iptv_all.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(txt_lines))
    with open(os.path.join(OUTDIR, "iptv_all.m3u"), "w", encoding="utf-8") as f:
        f.write("\n".join(m3u_lines))

    print("\n===== 汇总 =====")
    for t, label in TYPE_MAP.items():
        ips_t = by_type.get(t, [])
        total = sum(x["channel_count_actual"] for x in ips_t)
        watch = sum(1 for x in ips_t if x["reachable"])
        fail = sum(1 for x in ips_t if x["channel_count_actual"] == 0)
        print(f"{label}: {len(ips_t)} 个IP / {total} 频道 / 可观看IP {watch} 个 / 未抓到 {fail} 个")


if __name__ == "__main__":
    main()
