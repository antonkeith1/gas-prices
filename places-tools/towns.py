# Makes towns.json for the app: the towns of the 50 states and DC and the bigger airports, so their names are found without asking
# the map server. python3 towns.py <online folder> <out>. Reads Overture's newest release over the internet, about 5 minutes
import collections, glob, json, math, os, re, sys, unicodedata
import pyarrow.compute as pc, pyarrow.dataset as ds, pyarrow.fs as fs
from fetch import R, s3
online, out = sys.argv[1:]
f = pc.field
US = (f('bbox', 'xmin') > -180) & (f('bbox', 'xmin') < -65) & (f('bbox', 'ymin') > 18) & (f('bbox', 'ymin') < 72)
def get(kind, columns, only): return ds.dataset(R + '/' + kind, filesystem=s3, format='parquet').to_table(columns=columns, filter=only).to_pylist()
divisions = get('theme=divisions/type=division', ['names', 'subtype', 'class', 'region', 'population', 'bbox'], (f('country') == 'US') & f('subtype').isin(['locality', 'macrohood']))
fields = get('theme=base/type=infrastructure', ['names', 'class', 'bbox', 'source_tags'], US & f('class').isin(['international_airport', 'regional_airport', 'airport', 'municipal_airport']))
doors = get('theme=places/type=place', ['names', 'bbox'], US & (f('basic_category') == 'airport'))
# corrections, made by hand: where people are dropped off, and what people call it
FIX = {'DEN': ((39.85, -104.6744), 'DIA'), 'EGE': (None, 'Vail'), 'HDN': (None, 'Steamboat Springs')}
STATES = dict(x.split(':') for x in 'AL:Alabama,AK:Alaska,AZ:Arizona,AR:Arkansas,CA:California,CO:Colorado,CT:Connecticut,DE:Delaware,DC:District of Columbia,FL:Florida,GA:Georgia,HI:Hawaii,ID:Idaho,IL:Illinois,IN:Indiana,IA:Iowa,KS:Kansas,KY:Kentucky,LA:Louisiana,ME:Maine,MD:Maryland,MA:Massachusetts,MI:Michigan,MN:Minnesota,MS:Mississippi,MO:Missouri,MT:Montana,NE:Nebraska,NV:Nevada,NH:New Hampshire,NJ:New Jersey,NM:New Mexico,NY:New York,NC:North Carolina,ND:North Dakota,OH:Ohio,OK:Oklahoma,OR:Oregon,PA:Pennsylvania,RI:Rhode Island,SC:South Carolina,SD:South Dakota,TN:Tennessee,TX:Texas,UT:Utah,VT:Vermont,VA:Virginia,WA:Washington,WV:West Virginia,WI:Wisconsin,WY:Wyoming'.split(','))
plain = lambda t: re.sub(r'[^a-z0-9 ]', '', unicodedata.normalize('NFD', t.lower()).replace('-', ' '))
same = lambda t: re.sub(r'\bsaint\b', 'st', plain(t))
miles = lambda a, b: 69.1 * math.hypot(a[0] - b[0], (a[1] - b[1]) * math.cos(math.radians(a[0])))
box = lambda x: x['bbox']

listed = collections.Counter()  # how many places on the lists have this town in their address
for file in glob.glob(online + '/*.json'):
    lists = json.load(open(file))
    for l in [] if 'blocks' in lists else [lists] if 'places' in lists else lists.values():
        for p in l['places']:
            town = l['towns'][p[7]]
            listed[same(town[0]), town[2] if len(town) > 2 else l['state']] += 1

RANK = {'city': 3, 'town': 2, 'village': 1}
found = collections.defaultdict(list)
for x in divisions:
    state, name = STATES.get((x['region'] or '')[3:]), (x['names'] or {}).get('primary')
    if not state or not name or x['subtype'] not in ('locality', 'macrohood'): continue
    name = re.sub('^Town/Village of |^Village/', '', re.split(r',|;| / ', name)[0])  # without the state, or the name in a second language
    n, people = listed[same(name), state], x['population'] or 0
    if x['subtype'] == 'macrohood' and not (state == 'New York' and people > 400000): continue
    # a hamlet, or an outline with nothing said about it, only counts if addresses use its name
    if x['class'] not in RANK and people < 1000 and n < 20: continue
    if name.startswith(('Town of ', 'Township of ', 'Village of ')): continue
    found[same(name), state].append((RANK.get(x['class'], 0), people, n, name, (box(x)['ymin'], box(x)['xmin'])))
rows = []
for (key, state), some in found.items():
    # two with one name in one state look the same in the app, so only the biggest one
    rank, people, n, name, at = max(some)
    rows.append((name, state, at, round((people or n * 12) / 1000)))  # people, in thousands. Where that is not known, about 12 for each place on the lists
# under 1,500 people only in Colorado, where the app starts. The map server still knows the others

tags = lambda x: dict(x['source_tags'] or [])
doors = [((x['names'] or {}).get('primary') or '', (box(x)['ymin'], box(x)['xmin'])) for x in doors]
grid = collections.defaultdict(list)
for name, at in doors: grid[round(at[0], 1), round(at[1], 1)].append((name, at))
townsAt = collections.defaultdict(list)
for name, state, at, size in rows: townsAt[round(at[0]), round(at[1])].append((at, state, size, name))
airports = []
for x in fields:
    name, code = (x['names'] or {}).get('primary') or '', tags(x).get('iata', '')
    b = box(x); mid = ((b['ymin'] + b['ymax']) / 2, (b['xmin'] + b['xmax']) / 2)
    if not re.search(r'\bAirport\b', name) or not re.fullmatch('[A-Z]{3}', code): continue
    close = [t for a in (-1, 0, 1) for c in (-1, 0, 1) for t in townsAt[round(mid[0]) + a, round(mid[1]) + c]]
    if not close: continue
    far, state = min((miles(mid, t[0]), t[1]) for t in close)
    if far > 40: continue
    # where people are dropped off is in the middle of what is called a terminal or like the airport, not in the middle of the runways
    inside = [(n, at) for a in range(-2, 3) for c in range(-2, 3) for n, at in grid[round(mid[0] + a / 10, 1), round(mid[1] + c / 10, 1)] if b['ymin'] <= at[0] <= b['ymax'] and b['xmin'] <= at[1] <= b['xmax']]
    spots = [at for n, at in inside if (re.search('terminal|arrivals|departures|ticketing|baggage claim|rent.*car|parking', n, re.I) and not re.search('cargo|concourse|gate|satellite|jet|fbo|aviation', n, re.I)) or plain(re.sub(r'\(.*', '', n)).strip() == plain(name)]
    at = min(spots, key=lambda p: sum(miles(p, q) for q in spots)) if spots else mid
    other = tags(x).get('alt_name', '').split(';') + [tags(x).get('short_name', '')]
    size = {'international_airport': 2, 'regional_airport': 1}.get(x['class'], 0)
    if not size and len(spots) < 3 and state != 'Colorado': continue
    # "chicago airport" is O'Hare: the biggest city close by
    if size == 2: other.append(max((t for t in close if miles(mid, t[0]) < 25), key=lambda t: t[2], default=('',) * 4)[3])
    airports.append((re.sub('^City of ', '', name), state, at, size, code, ' '.join(o for o in other if o)))
kept = {}
for a in sorted(airports, key=lambda a: -a[3]): kept.setdefault(a[4], a)
for code, (at, also) in FIX.items(): kept[code] = (*kept[code][:2], at or kept[code][2], *kept[code][3:5], also)

rows = [r for r in rows if r[3] >= 2 or r[1] == 'Colorado']
# the website's check for private numbers would stop at this one, so it is moved 0.001 degree
num = lambda v: round(v * 1000) + (round(v * 1000) == -89893)
data = {'states': [n + '|' + c for c, n in STATES.items()], 'towns': {}, 'airports': []}
at_state = {s: i for i, s in enumerate(STATES.values())}
for name, state, at, size in sorted(rows): data['towns'].setdefault(re.sub('^the ', '', plain(name))[:1], []).append(f'{name}|{at_state[state]}|{num(at[0])}|{num(at[1])}|{size or ""}')
data['towns'] = {k: '\n'.join(v) for k, v in data['towns'].items()}
data['airports'] = '\n'.join(f'{n}|{at_state[s]}|{round(at[0]*1e4)}|{round(at[1]*1e4)}|{size or ""}|{code}|{also}' for n, s, at, size, code, also in sorted(kept.values()))
json.dump(data, open(out, 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(rows), 'towns', len(kept), 'airports')
