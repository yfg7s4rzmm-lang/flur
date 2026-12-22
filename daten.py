"""Holt Wetter und Radarbilder und legt sie in den Ordner _site."""
import datetime as dt, json, os, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

def hole(url):
    for versuch in range(3):
        try:
            anfrage = urllib.request.Request(url, headers={'User-Agent': 'flur-deck'})
            with urllib.request.urlopen(anfrage, timeout=30) as r:
                return r.read(), r.headers.get('Content-Type', '')
        except Exception:
            if versuch == 2:
                raise
            time.sleep(5)

ORTE = {'aachen': (50.776, 6.084), 'berlin': (52.520, 13.405), 'dortmund': (51.514, 7.465), 'dueren': (50.800, 6.480),
        'duesseldorf': (51.228, 6.774), 'frankfurt': (50.111, 8.682), 'hamburg': (53.551, 9.994), 'hannover': (52.376, 9.732),
        'koeln': (50.938, 6.960), 'leipzig': (51.340, 12.375), 'muenchen': (48.137, 11.575), 'stuttgart': (48.776, 9.183)}

os.makedirs('_site/wetter', exist_ok=True)
heute = dt.datetime.now(ZoneInfo('Europe/Berlin')).date()
start = (int(time.time()) - 300) // 300 * 300
zeiten = [start + i * 900 for i in range(9)]
felder = ('timestamp', 'temperature', 'precipitation', 'precipitation_probability', 'icon')

def ort(name):
    lat, lon = ORTE[name]
    url = 'https://api.brightsky.dev/weather?' + urllib.parse.urlencode({
        'lat': lat, 'lon': lon, 'tz': 'Europe/Berlin',
        'date': heute.isoformat(), 'last_date': (heute + dt.timedelta(days=5)).isoformat()})
    wetter = [{f: w.get(f) for f in felder} for w in json.loads(hole(url)[0])['weather']]
    json.dump({'weather': wetter}, open('_site/wetter/%s.json' % name, 'w'))
    os.makedirs('_site/radar/' + name, exist_ok=True)
    rahmen = '%.3f,%.3f,%.3f,%.3f' % (lon - 0.75, lat - 0.25, lon + 0.75, lat + 0.25)
    for i, t in enumerate(zeiten):
        iso = dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')
        url = ('https://maps.dwd.de/geoserver/dwd/wms?service=WMS&version=1.1.1&request=GetMap'
               '&layers=dwd:bluemarble,dwd:Niederschlagsradar&styles=&srs=EPSG:4326'
               '&bbox=' + rahmen + '&width=492&height=260&format=image/jpeg&time=' + iso)
        bild, typ = hole(url)
        if not typ.startswith('image/'):
            raise SystemExit('Kein Bild vom DWD: ' + bild[:300].decode('utf-8', 'replace'))
        open('_site/radar/%s/%d.jpg' % (name, i), 'wb').write(bild)
with ThreadPoolExecutor(8) as pool:
    list(pool.map(ort, ORTE))
json.dump({'zeiten': [t * 1000 for t in zeiten]}, open('_site/radar.json', 'w'))
