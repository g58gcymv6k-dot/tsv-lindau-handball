# TSV Lindau Handball – Herren

Statistik-App der TSV Lindau Herren (Bezirksoberliga Oberschwaben-Ostalb):
Tabelle, Spielplan mit Hallen und Route, Ergebnisse, Links zu den Spielberichten
und Spielerstatistik.

**Als App aufs Handy:** Seite öffnen → iPhone: Teilen → „Zum Home-Bildschirm“ ·
Android: Menü ⋮ → „App installieren“ bzw. „Zum Startbildschirm hinzufügen“.

## So funktioniert es
- `site/` – die Seite (wird über GitHub Pages veröffentlicht)
- `site/data/liga.json` – Tabelle und Spiele, **automatisch jeden Samstag und Sonntag 23:00 Uhr**
  von handball4all geholt (`scripts/liga_update.py`, `.github/workflows/update.yml`).
  GitHub startet geplante Abläufe teils verspätet.
- `site/data/spieler.json` – Spielerstatistik aus den Spielberichten (PDF).
  Die PDFs werden **nicht** automatisch geladen, sondern im Claude-Chat hochgeladen
  und mit `scripts/bericht_auswerten.py` ausgewertet (Prüfung: Torsumme = Endstand,
  Spielertore = Mannschaftsliste; „N.N.“ über `site/data/trikotliste.json`).
- `berichte/` – Archiv der Spielberichte (PDF, Dateiname `JJJJ-MM-TT_Spielnummer.pdf`).
  **Neuen Bericht hinzufügen:** auf GitHub den Ordner `berichte` öffnen → „Add file“ →
  „Upload files“ → PDF wählen → „Commit changes“. Der Dateiname ist egal; die Auswertung
  läuft automatisch, benennt die Datei um und veröffentlicht. Schlägt eine Prüfung fehl,
  wird nichts veröffentlicht (fehlgeschlagener Lauf unter „Actions“).
  Gesamtprüfung: `python3 scripts/bericht_auswerten.py berichte/` wertet alle neu aus.
- `site/data/teams.json` – **weitere Mannschaften** (Damen, Jugend …) für den Reiter „Verein“:
  Tabelle, Spielplan und Link zum offiziellen Spielbericht-PDF (keine Auswertung, kein Upload).
  Gesteuert über `mannschaften.json` (Hauptordner): `verein` = Vereinsnummer (488) → alle Ligen des
  Vereins werden automatisch gefunden (Suche höchstens alle 7 Tage, sofort bei „Run workflow“);
  `ausschliessen` = Ligen, die nicht erscheinen (166226 = Herren); `namen` = eigene Anzeigenamen je
  Liga-Nummer, z. B. `{"123456": "Damen"}`; `mannschaften` = Ligen von Hand (bwhv.org-Link mit `lId=`).
  Abruf mit `scripts/teams_update.py`.
- Manuelles Update: Aktionen → „Update & Veröffentlichen“ → „Run workflow“.

Quelle der Daten: handball4all / Spielbetrieb BWHV.
