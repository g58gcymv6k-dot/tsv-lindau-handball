import json, sys, time, urllib.request
B='https://spo.handball4all.de/service/if_g_json.php?'
def get(q):
    req=urllib.request.Request(B+q, headers={'User-Agent':'tsv-lindau-statistik (privat, einmalige Suche)'})
    with urllib.request.urlopen(req, timeout=60) as r: return json.loads(r.read().decode('utf-8'))
for q in sys.argv[1:]:
    try:
        d=get(q)
        s=json.dumps(d, ensure_ascii=False)
        print('=== ',q, len(s)); print(s[:6000])
    except Exception as e: print('=== ',q,'FEHLER',e)
    time.sleep(1)
