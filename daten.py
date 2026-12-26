"""Holt Wetter und Radarbilder und legt sie in den Ordner _site."""
import datetime as dt, json, os, shutil, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

ENDE = time.time() + 420  # nach 7 Minuten wird veroeffentlicht, was da ist

def hole(url):
    """Liefert (Inhalt, Typ) oder None, wenn die Quelle nicht antwortet."""
    fehler = 'Zeit abgelaufen'
    for versuch in range(2):
        if time.time() > ENDE:
            break
        try:
            anfrage = urllib.request.Request(url, headers={'User-Agent': 'flur-deck'})
            with urllib.request.urlopen(anfrage, timeout=20) as r:
                return r.read(), r.headers.get('Content-Type', '')
        except Exception as e:
            fehler = repr(e)
            time.sleep(2)
    print('::warning::%s: %s' % (urllib.parse.urlparse(url).netloc, fehler), flush=True)
    return None

ORTE = {'aachen': (50.776, 6.084), 'berlin': (52.520, 13.405), 'dortmund': (51.514, 7.465), 'dueren': (50.800, 6.480),
        'duesseldorf': (51.228, 6.774), 'frankfurt': (50.111, 8.682), 'hamburg': (53.551, 9.994), 'hannover': (52.376, 9.732),
        'koeln': (50.938, 6.960), 'leipzig': (51.340, 12.375), 'muenchen': (48.137, 11.575), 'stuttgart': (48.776, 9.183)}

os.makedirs('_site/wetter', exist_ok=True)
heute = dt.datetime.now(ZoneInfo('Europe/Berlin')).date()
start = (int(time.time()) - 300) // 300 * 300
zeiten = [start + i * 900 for i in range(9)]
felder = ('timestamp', 'temperature', 'precipitation', 'precipitation_probability', 'icon',
          'wind_speed', 'wind_direction', 'wind_gust_speed')

def ort(name):
    lat, lon = ORTE[name]
    url = 'https://api.brightsky.dev/weather?' + urllib.parse.urlencode({
        'lat': lat, 'lon': lon, 'tz': 'Europe/Berlin',
        'date': heute.isoformat(), 'last_date': (heute + dt.timedelta(days=5)).isoformat()})
    antwort = hole(url)
    if antwort:
        wetter = [{f: w.get(f) for f in felder} for w in json.loads(antwort[0])['weather']]
        json.dump({'weather': wetter}, open('_site/wetter/%s.json' % name, 'w'))
    radar(name, lat, lon)

SEITE = 'https://yfg7s4rzmm-lang.github.io/flur/radar/'

def vorher(name):
    """Zuletzt veroeffentlichte Bilder dieses Orts: Liste aus (Zeit, Bild)."""
    antwort = hole(SEITE + name + '/liste.json?%d' % time.time())
    bilder = []
    if antwort:
        for i, t in enumerate(json.loads(antwort[0])['zeiten']):
            if t / 1000 < time.time() - 3 * 3600:
                continue
            bild = hole(SEITE + '%s/%d.png?%d' % (name, i, t))
            if bild and bild[1].startswith('image/'):
                bilder.append((t, bild[0]))
    return bilder

def radar(name, lat, lon):
    rahmen = '%.3f,%.3f,%.3f,%.3f' % (lon - 0.75, lat - 0.25, lon + 0.75, lat + 0.25)
    neu = []
    for t in zeiten:
        iso = dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')
        url = ('https://maps.dwd.de/geoserver/dwd/wms?service=WMS&version=1.1.1&request=GetMap'
               '&layers=dwd:Niederschlagsradar&styles=&srs=EPSG:4326'
               '&bbox=' + rahmen + '&width=984&height=520&format=image/png&transparent=true&time=' + iso)
        antwort = hole(url)
        if not antwort or not antwort[1].startswith('image/'):
            print('::warning::Radar %s unvollstaendig' % name, flush=True)
            break
        neu.append((t * 1000, antwort[0]))
    if len(neu) < len(zeiten):
        # Stoerung beim DWD: die letzten Bilder behalten, wenn sie weiter reichen
        alt = vorher(name)
        if alt and (not neu or alt[-1][0] > neu[-1][0]):
            neu = alt
    if not neu:
        return
    os.makedirs('_site/radar/' + name, exist_ok=True)
    for i, (t, bild) in enumerate(neu):
        open('_site/radar/%s/%d.png' % (name, i), 'wb').write(bild)
    json.dump({'zeiten': [t for t, _ in neu]}, open('_site/radar/%s/liste.json' % name, 'w'))

with ThreadPoolExecutor(8) as pool:
    list(pool.map(ort, ORTE))
shutil.copytree('karte', '_site/karte', dirs_exist_ok=True)
shutil.copytree('welpen', '_site/welpen', dirs_exist_ok=True)
