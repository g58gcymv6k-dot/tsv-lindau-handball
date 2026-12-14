#!/usr/bin/env python3
"""Weitere Mannschaften (Damen, Jugend …): Tabelle, Spielplan und Links zu den Spielberichten
von handball4all -> site/data/teams.json.

Welche Mannschaften: mannschaften.json im Hauptordner.
- "verein": Vereinsnummer (aus dem bwhv.org-Link …#/club?ogId=216&cId=488). Das Skript sucht dann
  alle Ligen des Vereins selbst (Vereinsspielplan, alle Wochen der Saison). Die Suche wird
  zwischengespeichert und höchstens alle 7 Tage oder beim manuellen Start wiederholt.
- "ausschliessen": Liga-Nummern, die nicht im Reiter erscheinen (z. B. die Herren, die eigene Reiter haben).
- "namen": Anzeigenamen je Liga-Nummer, z. B. {"123456": "Damen"}.
- "mannschaften": zusätzlich von Hand eingetragene Ligen (link/liga, name, team).
Spielberichte werden NICHT ausgewertet, nur der öffentliche Link zum PDF bei handball4all gezeigt.

Aufruf: python3 scripts/teams_update.py [testordner]
        (Testordner: <liga>.json je Liga, pcu.json und pcu_<JJJJ-MM-TT>.json statt Internet)
Umgebung: TEAMS_NEU_SUCHEN=1 erzwingt eine neue Vereinssuche.
"""
import json, os, re, sys, time, pathlib, datetime, urllib.request
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from liga_update import umwandeln, zuordnen  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / 'mannschaften.json'
OUT = ROOT / 'site/data/teams.json'
BASIS = 'https://spo.handball4all.de/service/if_g_json.php?'
SUCH = 'Lindau'
SUCHE_TAGE = 7
_TEST = None


def holen(query, testdatei):
    if _TEST:
        return json.loads((pathlib.Path(_TEST) / testdatei).read_text())
    req = urllib.request.Request(BASIS + query, headers={'User-Agent': 'tsv-lindau-statistik (privat, 2x pro Woche)'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode('utf-8'))


def erstes(d):
    return d[0] if isinstance(d, list) else d


def pause():
    if not _TEST:
        time.sleep(1.5)  # schonend abfragen


# ---------- Vereinssuche ----------
def verein_suchen(og, c):
    """Alle Ligen aus dem Vereinsspielplan (cmd=pcu, Woche für Woche)."""
    q = f'cmd=pcu&og={og}&c={c}'
    d = erstes(holen(q, 'pcu.json'))
    wochen = [w for w in ((d.get('menu') or {}).get('dt') or {}).get('list', {}) if not w.startswith('2999')]
    gesehen = {}

    def sammeln(d):
        for k in (d.get('content') or {}).get('classes') or []:
            cl = str(k.get('gClassID', '')).strip()
            if not cl:
                continue
            e = gesehen.setdefault(cl, dict(cl=int(cl), og=og, liga=str(k.get('gClassLname') or k.get('gClassSname') or cl).strip(),
                                            jugend=str(k.get('gClassAG', '')).strip(), spiele=[]))
            for g in k.get('games') or []:
                e['spiele'].append((str(g.get('gHomeTeam', '')).strip(), str(g.get('gGuestTeam', '')).strip()))

    sammeln(d)
    for w in wochen:
        if w == (d.get('menu') or {}).get('dt', {}).get('selected'):
            continue
        pause()
        sammeln(erstes(holen(q + f'&do={w}', f'pcu_{w}.json')))
    ligen = []
    for e in gesehen.values():
        # Vereinsmannschaft je Spiel: Name mit "Lindau", sonst die in dieser Liga häufigste
        zahl = Counter(n for s in e['spiele'] for n in s if n)
        teams = set()
        for h, g in e['spiele']:
            lin = [n for n in (h, g) if SUCH.lower() in n.lower()]
            teams.update(lin or [max((h, g), key=lambda n: zahl[n])])
        ligen.append(dict(cl=e['cl'], og=e['og'], liga=e['liga'], teams=sorted(t for t in teams if t)))
    print(f'Vereinssuche: {len(wochen)} Wochen, {len(ligen)} Ligen gefunden: ' +
          '; '.join(f"{x['cl']} {x['liga']} ({', '.join(x['teams'])})" for x in ligen))
    return ligen


# ---------- Einträge ----------
def manuelle(cfg):
    for e in cfg.get('mannschaften') or []:
        link = str(e.get('link') or '')
        m_l, m_o = re.search(r'lId=(\d+)', link), re.search(r'ogId=(\d+)', link)
        cl = int(e['liga']) if e.get('liga') else (int(m_l.group(1)) if m_l else None)
        og = int(e['og']) if e.get('og') else (int(m_o.group(1)) if m_o else 216)
        if not cl:
            print(f"WARNUNG: Eintrag ohne Liga-Nummer übersprungen: {e}")
            continue
        yield dict(name=str(e.get('name') or '').strip(), cl=cl, og=og, team=str(e.get('team') or '').strip())


def eintraege(cfg, suche):
    namen = {str(k): v for k, v in (cfg.get('namen') or {}).items()}
    aus = {int(x) for x in cfg.get('ausschliessen') or []}
    liste = [e for e in manuelle(cfg) if e['cl'] not in aus]
    hand = {e['cl'] for e in liste}
    for x in (suche or {}).get('ligen', []):
        if x['cl'] in aus or x['cl'] in hand:
            continue
        for t in x['teams'] or ['']:
            name = namen.get(str(x['cl'])) or x['liga']
            if len(x['teams']) > 1:
                name += f' ({t})'
            liste.append(dict(name=name, cl=x['cl'], og=x['og'], team=t, auto=True))
    return liste


# ---------- Liga auswerten ----------
def eigenes_team(d, wunsch):
    namen = [r['team'] for r in d['tabelle']] or sorted({n for s in d['alle'] for n in (s['heim'], s['gast'])})
    if wunsch:
        w = zuordnen(wunsch, namen)
        if w in namen:
            return w
        raise ValueError(f'Mannschaft "{wunsch}" nicht in der Liga gefunden (vorhanden: {", ".join(namen)})')
    treffer = [n for n in namen if SUCH.lower() in n.lower()]
    if len(treffer) == 1:
        return treffer[0]
    if not treffer:
        raise ValueError(f'keine Mannschaft mit "{SUCH}" in der Liga (vorhanden: {", ".join(namen)})')
    raise ValueError(f'mehrere Lindauer Mannschaften ({", ".join(treffer)}) – bitte "team" in mannschaften.json eintragen')


def auswerten(raw, e):
    d = umwandeln(raw, team='')            # erst Tabelle/Spiele, um die eigene Mannschaft zu finden
    team = eigenes_team(d, e['team'])
    d = umwandeln(raw, team=team)
    namen = [r['team'] for r in d['tabelle']]
    spiele = []
    for s in d['spiele']:
        s = dict(s, heim=zuordnen(s['heim'], namen), gast=zuordnen(s['gast'], namen))
        s['home'] = s['heim'] == team
        spiele.append(s)
    if not spiele:
        raise ValueError(f'keine Spiele für "{team}" gefunden')
    tid = f"l{e['cl']}" + (f"-{re.sub(r'[^a-z0-9]+', '', team.lower())}" if e.get('auto') and e['team'] and '(' in e['name'] else '')
    return dict(id=tid, name=e['name'] or d['liga'], liga=d['liga'], staffel=d['staffel'],
                cl=e['cl'], og=e['og'], team=team, stand_quelle=d['stand_quelle'],
                tabelle=d['tabelle'], spiele=spiele)


def sortier(t):
    """Erwachsene zuerst, dann Jugend nach Altersklasse (A … F, Minis), je Klasse männlich, weiblich, gemischt."""
    n = t['liga'].lower()
    m = re.search(r'\b([a-f])-jugend', n)
    stufe = m.group(1) if m else ('g' if 'mini' in n else '')
    geschl = next((i for i, w in enumerate(('männl', 'weibl', 'gemischt')) if w in n), 3)
    return (bool(stufe), stufe, geschl, n, len(t['team']), t['name'].lower())


def main():
    global _TEST
    _TEST = sys.argv[1] if len(sys.argv) > 1 else None
    cfg = json.loads(CFG.read_text()) if CFG.exists() else {}
    alt_datei = json.loads(OUT.read_text()) if OUT.exists() else {}
    alt = {t['id']: t for t in alt_datei.get('teams', [])}
    fehler = 0
    # Vereinssuche (zwischengespeichert)
    suche = alt_datei.get('suche')
    v = cfg.get('verein')
    if v:
        c, og = (int(v), 216) if not isinstance(v, dict) else (int(v['c']), int(v.get('og', 216)))
        alt_ok = suche and suche.get('verein') == c and suche.get('datum', '') >= \
            (datetime.date.today() - datetime.timedelta(days=SUCHE_TAGE)).isoformat()
        if os.environ.get('TEAMS_NEU_SUCHEN') or not alt_ok:
            try:
                suche = dict(verein=c, datum=datetime.date.today().isoformat(), ligen=verein_suchen(og, c))
            except Exception as ex:
                fehler += 1
                print(f'WARNUNG: Vereinssuche fehlgeschlagen ({ex}) – bisherige Liste bleibt.')
        else:
            print(f"Vereinssuche vom {suche['datum']} wird weiter genutzt ({len(suche['ligen'])} Ligen).")
    else:
        suche = None
    teams = []
    for i, e in enumerate(eintraege(cfg, suche)):
        if i:
            pause()
        try:
            t = auswerten(holen(f"ca=1&cl={e['cl']}&cmd=ps&og={e['og']}", f"{e['cl']}.json"), e)
            t['fehler'] = ''
            print(f"OK: {t['name']} – {t['team']}, {len(t['tabelle'])} Mannschaften, {len(t['spiele'])} Spiele")
        except Exception as ex:  # alte Daten behalten, Hinweis setzen
            fehler += 1
            print(f"WARNUNG: Liga {e['cl']} ({e['name'] or 'ohne Namen'}): {ex}")
            t = next((x for x in alt.values() if x['cl'] == e['cl'] and (not e['team'] or x['team'] == e['team'] or zuordnen(e['team'], [x['team']]) == x['team'])), None)
            if not t:
                continue
            t = dict(t, name=e['name'] or t['name'], fehler='Daten konnten zuletzt nicht aktualisiert werden.')
        teams.append(t)
    teams.sort(key=sortier)
    neu = dict(teams=teams)
    if suche:
        neu['suche'] = suche
    if {k: v for k, v in alt_datei.items() if k != 'abgerufen'} == neu:
        print('OK: keine inhaltliche Änderung, Datei bleibt unverändert.')
    else:
        neu['abgerufen'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes')
        OUT.write_text(json.dumps(neu, ensure_ascii=False, indent=1))
        print(f'OK: {len(teams)} weitere Mannschaft(en) geschrieben.')
    if fehler:
        sys.exit(f'{fehler} Fehler (siehe Warnungen).')


if __name__ == '__main__':
    main()
