#!/usr/bin/env python3
"""Weitere Mannschaften (Damen, Jugend …): Tabelle und Spielplan von handball4all -> site/data/teams.json.

Welche Mannschaften: Datei mannschaften.json im Hauptordner des Repositorys.
Nur Team-Daten (Tabelle, Termine, Ergebnisse, Hallen) – KEINE Spielberichte, keine Personen.
Läuft im selben Workflow wie liga_update.py. Schlägt eine Liga fehl, bleiben deren alte Daten
stehen (mit Hinweis); die anderen Mannschaften und die Herren sind davon nicht betroffen.

Aufruf: python3 scripts/teams_update.py [testordner]
        (Testordner = je Liga eine Datei <liga>.json statt Internet-Abruf)
"""
import json, re, sys, time, pathlib, datetime, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from liga_update import umwandeln, zuordnen  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / 'mannschaften.json'
OUT = ROOT / 'site/data/teams.json'
URL = 'https://spo.handball4all.de/service/if_g_json.php?ca=1&cl={cl}&cmd=ps&og={og}'
SUCH = 'Lindau'


def eintraege(cfg):
    """Je Eintrag: name (optional), link (bwhv.org-Liga-Link) oder liga (+ og), team (optional)."""
    for e in cfg.get('mannschaften') or []:
        link = str(e.get('link') or '')
        m_l, m_o = re.search(r'lId=(\d+)', link), re.search(r'ogId=(\d+)', link)
        cl = int(e['liga']) if e.get('liga') else (int(m_l.group(1)) if m_l else None)
        og = int(e['og']) if e.get('og') else (int(m_o.group(1)) if m_o else 216)
        if not cl:
            print(f"WARNUNG: Eintrag ohne Liga-Nummer übersprungen: {e}")
            continue
        yield dict(name=str(e.get('name') or '').strip(), cl=cl, og=og, team=str(e.get('team') or '').strip())


def laden(cl, og, testordner):
    if testordner:
        return json.loads((pathlib.Path(testordner) / f'{cl}.json').read_text())
    req = urllib.request.Request(URL.format(cl=cl, og=og),
                                 headers={'User-Agent': 'tsv-lindau-statistik (privat, 2x pro Woche)'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode('utf-8'))


def eigenes_team(d, wunsch):
    """Lindauer Mannschaft in der Liga finden. Gibt es mehrere (z. B. „TSV Lindau 2“), muss
    in mannschaften.json "team" stehen."""
    namen = [r['team'] for r in d['tabelle']] or sorted({n for s in d['alle'] for n in (s['heim'], s['gast'])})
    if wunsch:
        if wunsch in namen:
            return wunsch
        raise ValueError(f'Mannschaft "{wunsch}" nicht in der Liga gefunden (vorhanden: {", ".join(namen)})')
    treffer = [n for n in namen if SUCH.lower() in n.lower()]
    if len(treffer) == 1:
        return treffer[0]
    if not treffer:
        raise ValueError(f'keine Mannschaft mit "{SUCH}" in der Liga (vorhanden: {", ".join(namen)})')
    raise ValueError(f'mehrere Lindauer Mannschaften ({", ".join(treffer)}) – bitte "team" in mannschaften.json eintragen')


def auswerten(raw, e):
    d = umwandeln(raw, team='')            # erst Tabelle/Spiele, um die Lindauer Mannschaft zu finden
    team = eigenes_team(d, e['team'])
    d = umwandeln(raw, team=team)
    namen = [r['team'] for r in d['tabelle']]
    spiele = []
    for s in d['spiele']:
        s = {k: v for k, v in s.items() if k != 'bericht'}   # bewusst keine Spielberichte
        s['heim'], s['gast'] = zuordnen(s['heim'], namen), zuordnen(s['gast'], namen)
        s['home'] = s['heim'] == team
        spiele.append(s)
    if not spiele:
        raise ValueError(f'keine Spiele für "{team}" gefunden')
    return dict(id=f"l{e['cl']}", name=e['name'] or d['liga'], liga=d['liga'], staffel=d['staffel'],
                cl=e['cl'], og=e['og'], team=team, stand_quelle=d['stand_quelle'],
                tabelle=d['tabelle'], spiele=spiele)


def main():
    testordner = sys.argv[1] if len(sys.argv) > 1 else None
    cfg = json.loads(CFG.read_text()) if CFG.exists() else {}
    alt = {}
    if OUT.exists():
        alt = {t['id']: t for t in json.loads(OUT.read_text()).get('teams', [])}
    teams, fehler = [], 0
    for i, e in enumerate(eintraege(cfg)):
        if i and not testordner:
            time.sleep(2)  # schonend abfragen
        try:
            t = auswerten(laden(e['cl'], e['og'], testordner), e)
            t['fehler'] = ''
            print(f"OK: {t['name']} – {t['team']}, {len(t['tabelle'])} Mannschaften, {len(t['spiele'])} Spiele")
        except Exception as ex:  # alte Daten behalten, Hinweis setzen
            fehler += 1
            print(f"WARNUNG: Liga {e['cl']} ({e['name'] or 'ohne Namen'}): {ex}")
            t = alt.get(f"l{e['cl']}")
            if not t:
                continue
            t = dict(t, fehler='Daten konnten zuletzt nicht aktualisiert werden.')
            if e['name']:
                t['name'] = e['name']
        teams.append(t)
    neu = dict(teams=teams)
    if OUT.exists() and json.loads(OUT.read_text()).get('teams') == teams:
        print('OK: keine inhaltliche Änderung, Datei bleibt unverändert.')
    else:
        neu['abgerufen'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes')
        OUT.write_text(json.dumps(neu, ensure_ascii=False, indent=1))
        print(f'OK: {len(teams)} weitere Mannschaft(en) geschrieben.')
    if fehler:
        sys.exit(f'{fehler} Liga/Ligen mit Fehler (siehe Warnungen).')


if __name__ == '__main__':
    main()
