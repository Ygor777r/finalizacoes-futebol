"""Baixa os jogos de cada liga e calcula médias de finalizações, chutes a gol e escanteios
(feitos e sofridos, em casa e fora) por time. Gera data.json."""
import csv, io, json, urllib.request, datetime
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 stats-script"}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()

EURO = {
    "premier": ("Premier League", "E0"),
    "championship": ("Championship (Inglaterra 2ª divisão)", "E1"),
    "laliga": ("La Liga", "SP1"),
    "seriea": ("Serie A (Itália)", "I1"),
    "bundesliga": ("Bundesliga", "D1"),
    "ligue1": ("Ligue 1", "F1"),
    "portugal": ("Liga Portugal", "P1"),
    "holanda": ("Eredivisie (Holanda)", "N1"),
    "belgica": ("Pro League (Bélgica)", "B1"),
    "turquia": ("Süper Lig (Turquia)", "T1"),
}

def empty():
    return {"j": 0, "fin": 0, "chg": 0, "gols": 0, "esc": 0, "fin_s": 0, "chg_s": 0, "gols_s": 0, "esc_s": 0}

def add(team_stats, team, venue, fin, chg, g, esc, fin_s, chg_s, g_s, esc_s):
    t = team_stats.setdefault(team, {"casa": empty(), "fora": empty()})[venue]
    t["j"] += 1; t["fin"] += fin; t["chg"] += chg; t["gols"] += g; t["esc"] += esc
    t["fin_s"] += fin_s; t["chg_s"] += chg_s; t["gols_s"] += g_s; t["esc_s"] += esc_s

def temporada(hoje=None):
    """Temporada europeia em curso (vira em julho): ("2627", "2026/27")."""
    hoje = hoje or datetime.date.today()
    a = hoje.year if hoje.month >= 7 else hoje.year - 1
    return f"{a % 100:02d}{(a + 1) % 100:02d}", f"{a}/{(a + 1) % 100:02d}"

def completa(times):
    """Só vale trocar de temporada quando todo time já jogou em casa e fora."""
    return len(times) >= 16 and all(t["casa"]["j"] and t["fora"]["j"] for t in times.values())

def euro(code):
    txt = get(f"https://www.football-data.co.uk/mmz4281/{temporada()[0]}/{code}.csv").decode("utf-8-sig", "replace")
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
    liga = json.loads(get(f"{ESPN}/scoreboard"))["leagues"][0]
    cal, ano = liga["calendar"], liga["season"]["year"]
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
    return stats, last, ano

def main():
    try:
        with open("data.json", encoding="utf-8") as f:
            antigas = json.load(f)["ligas"]
    except (OSError, ValueError, KeyError):
        antigas = {}
    leagues, falhas = {}, 0

    def liga(key, baixar):
        """Usa os dados novos; se falhar ou a temporada mal começou, mantém os anteriores."""
        nonlocal falhas
        try:
            nova = baixar()
            if completa(nova["times"]):
                leagues[key] = nova
                print(key, nova["nome"], len(nova["times"]), nova["ate"])
                return
            motivo = "temporada ainda sem jogos suficientes"
        except Exception as e:
            falhas += 1
            motivo = f"erro: {e}"
        print(f"::warning::{key}: {motivo}; mantendo dados anteriores")
        if key in antigas:
            leagues[key] = antigas[key]

    def br():
        s, last, ano = brasil()
        return {"nome": f"Brasileirão Série A {ano}", "fonte": "ESPN", "ate": last, "times": s}

    def eu(nome, code):
        s, last = euro(code)
        return {"nome": f"{nome} {temporada()[1]}", "fonte": "football-data.co.uk", "ate": last, "times": s}

    liga("brasileirao", br)
    for key, (nome, code) in EURO.items():
        liga(key, lambda: eu(nome, code))
    if falhas == len(EURO) + 1:
        raise SystemExit("Nenhuma liga pôde ser baixada.")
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
