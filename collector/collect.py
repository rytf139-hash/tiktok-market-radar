#!/usr/bin/env python3
"""TikTok Shop Market Radar - collector
รันด้วย: python3 collector/collect.py
ใช้แค่ standard library ไม่ต้องติดตั้งอะไร
"""
import json, os, re, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
SITE = os.path.join(ROOT, "site")
BKK = timezone(timedelta(hours=7))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"


def get(url, timeout=20, headers=None):
    h = {"User-Agent": UA, "Accept": "*/*"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


# ---------- adapter: Google Trends TH (ข้อมูลจริง, สาธารณะ, ไม่ต้อง login) ----------
def adapter_google_trends_th():
    url = "https://trends.google.com/trending/rss?geo=TH"
    root = ET.fromstring(get(url))
    ns = {"ht": "https://trends.google.com/trending/rss"}
    out = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        if not title:
            continue
        traffic = (item.findtext("ht:approx_traffic", namespaces=ns) or "").strip()
        num = int(re.sub(r"[^0-9]", "", traffic) or 0)
        out.append({"keyword": title, "approx_traffic": num,
                    "traffic_label": traffic or None, "source": "Google Trends TH"})
    return out


# ---------- adapter: TikTok Creative Center (best effort, ต้องมีสิทธิ์) ----------
def adapter_tiktok_creative_center(period=7, limit=30):
    url = ("https://ads.tiktok.com/creative_radar_api/v1/popular_trend/list"
           f"?period={period}&page=1&limit={limit}&order_by=vv&country_code=TH&material_type=video")
    raw = get(url, headers={"Referer": "https://ads.tiktok.com/business/creativecenter/",
                            "Accept": "application/json"})
    js = json.loads(raw)
    if js.get("code") != 0 or not js.get("data"):
        raise RuntimeError(f"creative center: {js.get('msg') or 'no data'}")
    items = []
    for it in js["data"].get("list") or []:
        items.append({"keyword": it.get("item_name") or it.get("hashtag_name") or "?",
                      "approx_traffic": int(it.get("vv") or 0), "traffic_label": None,
                      "source": "TikTok Creative Center"})
    return items


# ---------- adapter: CSV ของคุณเอง (ข้อมูลจริงที่คุณส่งออกมา) ----------
def adapter_csv(path):
    import csv
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            rows.append({
                "id": r.get("id") or f"csv{len(rows)+1}",
                "name": r["name"], "category": r.get("category") or "อื่นๆ",
                "price_thb": float(r.get("price_thb") or 0),
                "units_sold_30d": int(float(r.get("units_sold_30d") or 0)),
                "growth_30d": float(r.get("growth_30d") or 0),
                "sellers_count": int(float(r.get("sellers_count") or 1)),
                "clips_count": int(float(r.get("clips_count") or 0)),
                "is_sample": False, "source": "CSV",
            })
    return rows


# ---------- scoring ----------
def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def score_products(products):
    if not products:
        return products
    max_units = max(p["units_sold_30d"] for p in products) or 1
    max_sellers = max(p["sellers_count"] for p in products) or 1
    max_growth = max(p["growth_30d"] for p in products) or 1
    for p in products:
        demand = (p["units_sold_30d"] / max_units) ** 0.6
        growth = clamp(p["growth_30d"] / max_growth)
        comp = 1 - (p["sellers_count"] / (max_sellers + 1))
        price = 1.0 if 150 <= p["price_thb"] <= 700 else 0.6
        social = clamp(p["clips_count"] / 6)
        s = 100 * (0.35 * demand + 0.25 * growth + 0.15 * comp + 0.15 * price + 0.10 * social)
        p["score"] = round(s, 1)
        p["prob_growth_30d"] = round(
            clamp(0.25 + 0.55 * growth + 0.20 * clamp(p["growth_30d"] * 2)) * 100, 1)
        p["revenue_30d_thb"] = int(p["units_sold_30d"] * p["price_thb"])
        p["competition"] = ("ต่ำ" if p["sellers_count"] <= 4
                            else ("กลาง" if p["sellers_count"] <= 10 else "สูง"))
    return sorted(products, key=lambda x: -x["score"])


def main():
    os.makedirs(DATA, exist_ok=True)
    sources, warnings = [], []

    with open(os.path.join(HERE, "seed_products.json"), encoding="utf-8") as f:
        seed = json.load(f)["products"]
    for p in seed:
        p["is_sample"] = True
        p["source"] = "seed (ตัวอย่าง)"
    products = list(seed)
    sources.append({"name": "Seed data (ตัวอย่าง)", "ok": True, "count": len(seed)})

    csv_path = os.path.join(HERE, "input.csv")
    if os.path.exists(csv_path):
        try:
            rows = adapter_csv(csv_path)
            products += rows
            sources.append({"name": "CSV ของคุณ (input.csv)", "ok": True, "count": len(rows)})
        except Exception as e:
            sources.append({"name": "CSV ของคุณ (input.csv)", "ok": False, "error": str(e)})

    trends = []
    for name, fn in (("Google Trends TH", adapter_google_trends_th),
                     ("TikTok Creative Center", adapter_tiktok_creative_center)):
        try:
            got = fn()
            trends += got
            sources.append({"name": name, "ok": True, "count": len(got)})
        except Exception as e:
            sources.append({"name": name, "ok": False, "error": str(e)[:200]})
            warnings.append(f"{name}: {str(e)[:160]}")

    products = score_products(products)
    cats = {}
    for p in products:
        c = cats.setdefault(p["category"], {"category": p["category"], "count": 0,
                                            "units": 0, "revenue": 0, "score_sum": 0.0})
        c["count"] += 1
        c["units"] += p["units_sold_30d"]
        c["revenue"] += p["revenue_30d_thb"]
        c["score_sum"] += p["score"]
    for c in cats.values():
        c["avg_score"] = round(c["score_sum"] / c["count"], 1)
        c.pop("score_sum")
    categories = sorted(cats.values(), key=lambda c: -c["revenue"])

    now = datetime.now(BKK)
    payload = {
        "updated_at": now.strftime("%Y-%m-%d %H:%M น."),
        "updated_iso": now.isoformat(),
        "market": "TikTok Shop ประเทศไทย",
        "products": products,
        "categories": categories,
        "trends": trends[:30],
        "sources": sources,
        "warnings": warnings,
        "disclaimer": ("ยอดขาย จำนวนร้าน และคลิปในรายการที่ติดป้าย 'ตัวอย่าง' เป็นข้อมูลจำลอง "
                       "ส่วน Google Trends เป็นข้อมูลสาธารณะจริง TikTok ไม่มี API เปิดให้ดึงยอดขายตรง"),
    }
    with open(os.path.join(DATA, "radar.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.makedirs(os.path.join(SITE, "data"), exist_ok=True)
    with open(os.path.join(SITE, "data", "radar.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    with open(os.path.join(SITE, "data.js"), "w", encoding="utf-8") as f:
        f.write("window.RADAR_DATA = " + json.dumps(payload, ensure_ascii=False) + ";\n")
    with open(os.path.join(DATA, "history.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": payload["updated_iso"],
                            "top": [{"id": p["id"], "score": p["score"]} for p in products[:10]]},
                           ensure_ascii=False) + "\n")

    print(f"อัปเดตแล้ว: {payload['updated_at']} | สินค้า {len(products)} | เทรนด์ {len(trends)}")
    for s in sources:
        print(("  ok  " if s["ok"] else "  ERR ") + s["name"])
    print("ท็อป 5 คะแนนโอกาส:")
    for p in products[:5]:
        print(f"  {p['score']:5.1f}  {p['name']}  ({p['category']})  {p['price_thb']}")
    for w in warnings:
        print("  เตือน:", w)


if __name__ == "__main__":
    main()
