import os, json, time, random, statistics, requests

TOPIC = os.environ["NTFY_TOPIC"]
SOGLIA = float(os.environ.get("SOGLIA", "40")) / 100
BASE = "https://www.vinted.it"
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
      "Mobile/15E148 Safari/604.1")

def prezzo(it):
    p = it.get("price")
    if isinstance(p, dict):
        p = p.get("amount")
    return float(p)

def notify(it, pr, med, sc):
    brand = it.get("brand_title", "")
    msg = (f"{it.get('title','')}\nPrezzo: {pr:.0f} EUR | tipico: {med:.0f} EUR"
           f" | -{sc:.0f}%\nTaglia: {it.get('size_title','-')}")
    titolo = f"Affare -{sc:.0f}% {brand}".encode("latin-1", "ignore").decode()
    h = {"Title": titolo, "Click": it["url"], "Priority": "high", "Tags": "moneybag"}
    foto = (it.get("photo") or {}).get("url")
    if foto:
        h["Attach"] = foto
    requests.post(f"https://ntfy.sh/{TOPIC}", data=msg.encode("utf-8"), headers=h, timeout=15)

try:
    seen = json.load(open("seen.json"))
except Exception:
    seen = None
primo = seen is None
seen = seen or {}

s = requests.Session()
s.headers.update({"User-Agent": UA, "Accept-Language": "it-IT,it;q=0.9"})
s.get(BASE, timeout=20)

ok = 0
for riga in open("brands.txt", encoding="utf-8"):
    if ";" not in riga:
        continue
    nome, minimo = riga.strip().rsplit(";", 1)
    minimo = float(minimo)
    time.sleep(random.uniform(2, 5))
    r = s.get(f"{BASE}/api/v2/catalog/items", timeout=20, params={
        "search_text": nome, "order": "newest_first", "per_page": 96})
    if r.status_code != 200:
        print(nome, "errore", r.status_code)
        continue
    ok += 1
    key = nome.lower().replace(" ", "")
    items = [i for i in r.json().get("items", [])
             if key in (i.get("brand_title", "") + i.get("title", "")).lower().replace(" ", "")]
    prezzi = [prezzo(i) for i in items if prezzo(i) >= minimo]
    if len(prezzi) < 8:
        continue
    med = statistics.median(prezzi)
    for i in items:
        iid = str(i["id"])
        if iid in seen:
            continue
        seen[iid] = int(time.time())
        pr = prezzo(i)
        if pr >= minimo and pr <= med * (1 - SOGLIA) and not primo:
            notify(i, pr, med, (1 - pr / med) * 100)

if ok == 0:
    print("Vinted ha bloccato tutte le richieste")
if primo:
    requests.post(f"https://ntfy.sh/{TOPIC}", data="Radar attivo".encode(), timeout=15)
seen = dict(sorted(seen.items(), key=lambda x: x[1])[-5000:])
json.dump(seen, open("seen.json", "w"))
