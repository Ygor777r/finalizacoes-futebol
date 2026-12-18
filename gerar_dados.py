"""Baixa os jogos de cada liga e calcula médias de finalizações, chutes a gol e escanteios
(feitos e sofridos, em casa e fora) por time. Gera data.json."""
import csv, io, json, urllib.request, datetime
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 stats-script"}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()

EURO = {
    "premier": ("Premier League 2026/27", "E0"),
    "championship": ("Championship (Inglaterra 2ª divisão) 2026/27", "E1"),
    "laliga": ("La Liga 2026/27", "SP1"),
    "seriea": ("Serie A (Itália) 2026/27", "I1"),
    "bundesliga": ("Bundesliga 2026/27", "D1"),
    "ligue1": ("Ligue 1 2026/27", "F1"),
    "portugal": ("Liga Portugal 2026/27", "P1"),
    "holanda": ("Eredivisie (Holanda) 2026/27", "N1"),
    "belgica": ("Pro League (Bélgica) 2026/27", "B1"),
    "turquia": ("Süper Lig (Turquia) 2026/27", "T1"),
}

def empty():
    return {"j": 0, "fin": 0, "chg": 0, "gols": 0, "esc": 0, "fin_s": 0, "chg_s": 0, "gols_s": 0, "esc_s": 0}

def add(team_stats, team, venue, fin, chg, g, esc, fin_s, chg_s, g_s, esc_s):
    t = team_stats.setdefault(team, {"casa": empty(), "fora": empty()})[venue]
    t["j"] += 1; t["fin"] += fin; t["chg"] += chg; t["gols"] += g; t["esc"] += esc
    t["fin_s"] += fin_s; t["chg_s"] += chg_s; t["gols_s"] += g_s; t["esc_s"] += esc_s

def euro(code):
    txt = get(f"https://www.football-data.co.uk/mmz4281/2627/{code}.csv").decode("utf-8-sig", "replace")
    stats, last = {}, ""
    for r in csv.DictReader(io.StringIO(txt)):
        try:
            hs, as_, hst, ast = int(r["HS"]), int(r["AS"]), int(r["HST"]), int(r["AST"])
            hg, ag = int(r["FTHG"]), int(r["FTAG"])
            hc, ac = int(r["HC"]), int(r["AC"])
        except (ValueError, KeyError, TypeError):
            continue
        add(stats, r["HomeTeam"], "casa", hs, hst, hg, hc, as_, ast, ag, ac)
        add(stats, r["AwayTeam"], "fora", as_, ast, ag, ac, hs, hst, hg, hc)
        d = datetime.datetime.strptime(r["Date"], "%d/%m/%Y").date().isoformat()
        last = max(last, d)
    return stats, last

ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer/bra.1"

def brasil():
    cal = json.loads(get(f"{ESPN}/scoreboard"))["leagues"][0]["calendar"]
    days = sorted({c[:10].replace("-", "") for c in cal})
    def day_events(d):
        js = json.loads(get(f"{ESPN}/scoreboard?dates={d}"))
        return [e["id"] for e in js.get("events", []) if e["status"]["type"]["completed"]]
    with ThreadPoolExecutor(8) as ex:
        ids = sorted({i for lst in ex.map(day_events, days) for i in lst})
    def match(eid):
        js = json.loads(get(f"{ESPN}/summary?event={eid}"))
        teams = js["boxscore"]["teams"]
        comp = js["header"]["competitions"][0]
        score = {c["team"]["id"]: int(c.get("score") or 0) for c in comp["competitors"]}
        out = {}
        for t in teams:
            s = {x["name"]: x["displayValue"] for x in t["statistics"]}
            out[t["homeAway"]] = (t["team"]["displayName"], int(float(s.get("totalShots") or 0)),
                                  int(float(s.get("shotsOnTarget") or 0)), score.get(t["team"]["id"], 0),
                                  s.get("totalShots") not in (None, ""),
                                  int(float(s.get("wonCorners") or 0)))
        return out, comp["date"][:10]
    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(match, ids))
    stats, last = {}, ""
    for m, d in results:
        if "home" not in m or "away" not in m or not (m["home"][4] and m["away"][4]):
            continue
        h, a = m["home"], m["away"]
        if h[1] == 0 and a[1] == 0:
            continue  # jogo sem estatísticas
        add(stats, h[0], "casa", h[1], h[2], h[3], h[5], a[1], a[2], a[3], a[5])
        add(stats, a[0], "fora", a[1], a[2], a[3], a[5], h[1], h[2], h[3], h[5])
        last = max(last, d)
    return stats, last

def main():
    leagues = {}
    s, last = brasil()
    leagues["brasileirao"] = {"nome": "Brasileirão Série A 2026", "fonte": "ESPN", "ate": last, "times": s}
    print("brasileirao", len(s), last)
    for key, (nome, code) in EURO.items():
        s, last = euro(code)
        leagues[key] = {"nome": nome, "fonte": "football-data.co.uk", "ate": last, "times": s}
        print(key, len(s), last)
    out = {"gerado": datetime.date.today().isoformat(), "ligas": leagues}
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    build()

def build():
    """Insere data.json no template e gera index.html."""
    data = open("data.json", encoding="utf-8").read().replace("</", "<\\/")
    html = open("template.html", encoding="utf-8").read().replace("__DATA__", data)
    open("index.html", "w", encoding="utf-8").write(html)

if __name__ == "__main__":
    import sys
    build() if "--build" in sys.argv else main()
