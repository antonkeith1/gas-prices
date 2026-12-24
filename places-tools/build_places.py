# Makes the app's place and address lists from Overture Maps files: one small file for every 0.1 degree square. See README.md
# python3 build_places.py <raw folder from fetch.py> extra.json <output folder> [cells to build, such as 38_-106,40_-106]
import html, json, re, sys, collections, math, unicodedata, os, glob, time, subprocess, resource
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.spatial import cKDTree
from shapely import wkb
DATA, EXTRA, OUT = sys.argv[1:4]
EXTRA_LIST = json.load(open(EXTRA))
STATES = dict(x.split(':') for x in 'AL:Alabama AK:Alaska AZ:Arizona AR:Arkansas CA:California CO:Colorado CT:Connecticut DE:Delaware DC:District_of_Columbia FL:Florida GA:Georgia HI:Hawaii ID:Idaho IL:Illinois IN:Indiana IA:Iowa KS:Kansas KY:Kentucky LA:Louisiana ME:Maine MD:Maryland MA:Massachusetts MI:Michigan MN:Minnesota MS:Mississippi MO:Missouri MT:Montana NE:Nebraska NV:Nevada NH:New_Hampshire NJ:New_Jersey NM:New_Mexico NY:New_York NC:North_Carolina ND:North_Dakota OH:Ohio OK:Oklahoma OR:Oregon PA:Pennsylvania RI:Rhode_Island SC:South_Carolina SD:South_Dakota TN:Tennessee TX:Texas UT:Utah VT:Vermont VA:Virginia WA:Washington WV:West_Virginia WI:Wisconsin WY:Wyoming'.split())
STATES = {k: v.replace('_', ' ') for k, v in STATES.items()}
MOST = 14000  # places in one square. Past that the least useful are left out
KINDS_OF_FILE = ['land_use', 'infrastructure', 'water', 'land', 'building', 'division']
square = lambda lat, lon: (math.floor(round(lat * 10, 6)), math.floor(round(lon * 10, 6)))
def meters(a, b): return math.hypot((a[0]-b[0])*111195, (a[1]-b[1])*111195*math.cos(math.radians(a[0])))

SHORT = dict(street='st', road='rd', avenue='ave', drive='dr', boulevard='blvd', court='ct', circle='cir', lane='ln', place='pl', parkway='pkwy', highway='hwy', trail='trl', terrace='ter', square='sq', south='s', north='n', east='e', west='w', northeast='ne', northwest='nw', southeast='se', southwest='sw', saint='st', mount='mt', centre='center')
def words(t):
    t = unicodedata.normalize('NFD', t.lower().replace('&', ' and '))
    t = re.sub(r"[\u0300-\u036f'’.]", '', t)
    t = re.sub(r'\bfarm[ -]to[ -]market( road| rd)?\b', 'fm', t)
    return [SHORT.get(w, w) for w in re.split(r'[^a-z0-9]+', t) if w]
COMPASS = {'n','s','e','w','ne','nw','se','sw'}
LONG = dict(st='Street', rd='Road', ave='Avenue', av='Avenue', dr='Drive', blvd='Boulevard', ct='Court', cir='Circle', ln='Lane', pl='Place', pkwy='Parkway', hwy='Highway', ter='Terrace', sq='Square', trl='Trail', n='North', s='South', e='East', w='West', ne='Northeast', nw='Northwest', se='Southeast', sw='Southwest')
TYPES = {'st','rd','ave','dr','blvd','ct','cir','ln','pl','pkwy','hwy','ter','sq','way'}

# Letters for the house numbers. No quotes or backslashes, so a list stays small as JSON
ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'
def packed(n):  # a whole number of 0 or more, 5 bits to a letter
    out = ''
    while n > 31: out += ALPHABET[32 | n & 31]; n >>= 5
    return out + ALPHABET[n]
signed = lambda n: packed(n * 2 if n >= 0 else -n * 2 - 1)

ABBREVIATED = {*STATES, *(v.upper() for v in STATES.values())}
def region(a):  # the two letters of a listing's state, or ''
    if not a or (a.get('country') or 'US') != 'US': return ''
    code = (a.get('region') or '').split('-')[-1].upper()
    return code if code in STATES else ''

def town_name(text):  # "Flushing, NY" is Flushing. '' if it isn't a town: "Suite 150", "Boulevard", "Tx"
    text = text.split(',')[0].strip().title()
    w = words(text)
    return text if re.fullmatch(r"[A-Za-zÀ-ÿ .'’()/-]{3,40}", text) and (any(x not in TYPES and x not in COMPASS and len(x) > 2 for x in w) or len(w) == 2 and set(w) <= COMPASS) else ''  # North East, MD

# The town, zip and state combinations that are believable. A business often gives its head office's town, or a wrong zip
def believable(listings):
    zips = collections.Counter(listings.zip); states = collections.Counter(listings.state)
    both = collections.Counter(zip(listings.zip, listings.state)); all_three = collections.Counter(zip(listings.city, listings.zip, listings.state))
    return {k for k, n in all_three.items() if (both[k[1:]] >= 5 or states[k[2]] >= len(listings) / 100) and (n >= zips[k[1]] / 5 or (n >= 3 and n >= zips[k[1]] / 50))}

def build(args):
    (LATI, LONI), data_of, CITY, GOOD = args
    # the state most listings and addresses here are in. A town in another state carries its own
    votes = collections.Counter()
    for ad in data_of.get('place', EMPTY['place']).addresses:
        if ad is not None and len(ad): votes[region(ad[0]) if (ad[0].get('country') or 'US') == 'US' else 'abroad'] += 1
    houses_in = data_of.get('address', EMPTY['address'])
    if len(houses_in): votes.update(houses_in.state.tolist())
    votes.pop('', None)
    if not votes or votes.most_common(1)[0][0] == 'abroad' and len(votes) == 1: return None
    votes.pop('abroad', None)
    CODE = votes.most_common(1)[0][0]; STATE = STATES[CODE]
    CITY = {c: at for (c, s), at in CITY.items() if s in votes}
    LAT0, LON0 = LATI / 10, LONI / 10
    inside = lambda lat, lon: square(lat, lon) == (LATI, LONI)
    home = 398 <= LATI <= 400 and -1054 <= LONI <= -1052  # the corrections and nicknames written by hand are for Boulder
    extra = {k: [x for x in v if home or (isinstance(x, dict) and x.get('anywhere'))] for k, v in EXTRA_LIST.items()}
    load = lambda t: data_of.get(t, EMPTY[t])

    # ---------- streets and corners ----------
    ROADS = {'motorway','trunk','primary','secondary','tertiary','residential','unclassified','living_street','service'}
    seg = load('segment')
    lines, trails = collections.defaultdict(list), collections.defaultdict(list)
    for g, n, c in zip(seg.geometry, seg.names, seg['class']):
        pts = [(round(y, 5), round(x, 5)) for x, y in wkb.loads(g).coords]
        pts = [p for p in pts if inside(*p)]
        if not pts: continue
        name = n['primary'].strip()
        if c in ROADS: lines[name].append((c, pts))
        elif re.search(r'\b(Trail|Path|Greenway|Bikeway)\b', name): trails[name].append(pts)
    lines = {k: v for k, v in lines.items() if not (all(c == 'service' for c, _ in v) and not (set(words(k)) & TYPES)) and re.search('[A-Za-z]', k)}
    def middle(all_pts):
        lat = sorted(p[0] for p in all_pts)[len(all_pts)//2]; lon = sorted(p[1] for p in all_pts)[len(all_pts)//2]
        return min(all_pts, key=lambda p: meters(p, (lat, lon)))
    streets = sorted(lines)
    street_at = [middle([p for _, pts in lines[s] for p in pts]) for s in streets]
    by_words = {}
    for i, s in enumerate(streets):
        w = words(s); by_words.setdefault(tuple(w), i)
    for i, s in enumerate(streets):   # without its type, and without its compass letter, when that is clear enough
        w = [x for x in words(s) if x not in TYPES]; by_words.setdefault(tuple(w), i)
    exactly = {}
    for i, s in enumerate(streets): exactly.setdefault(tuple(words(s)), i)
    def street_of(text):
        w = words(text)
        for drop in range(0, 3):
            t = tuple(w[:len(w)-drop] if drop else w)
            if t in by_words: return by_words[t]
        t = tuple(x for x in w if x not in TYPES)
        if t in by_words: return by_words[t]
        return by_words.get(tuple(x for x in t if x not in COMPASS))
    corner = collections.defaultdict(set)
    for i, s in enumerate(streets):
        for _, pts in lines[s]:
            for p in pts: corner[p].add(i)
    corners = {}
    for p, ids in corner.items():
        ids = sorted(ids)
        for a in range(len(ids)):
            for b in range(a+1, len(ids)): corners.setdefault((ids[a], ids[b]), p)

    # ---------- places ----------
    rows = []  # dict(name, lat, lon, kind, sure, main, num, street, alt)
    def add(name, lat, lon, kind, sure=True, main=True, num='', street=None, zip_='', src='o', conf=.9, brand=None, city='', state=''):
        rows.append(dict(name=re.sub(r'\s+', ' ', name).strip(' ,|'), lat=lat, lon=lon, kind=kind, sure=sure, main=main, num=num, street=street, zip=zip_, src=src, conf=conf, alt=set(), brand=brand, city=city, state=state or CODE))

    MAIN = {'food_and_drink','shopping','education','sports_and_recreation','community_and_government','cultural_and_historic','lodging','arts_and_entertainment','travel_and_transportation','geographic_entities'}
    MAIN_KINDS = re.compile(r'bank|credit_union|gas_station|hospital|urgent|emergency|post_office|pharmacy|veterin|animal|car_wash|auto_repair|laundr|dry_clean|storage|shipping|child_care|clinic|barber|salon|spa')
    NOT_MAIN = re.compile(r'social_or_community_service|charity|civic_organization|religious_organization|tutoring|social_club|band_orchestra|choir|educational_service|food_truck_stand|travel_agent|tour')
    JUNK = re.compile(r"\batms?\b|\bkiosk\b|bitcoin|amazon locker|coinstar|ecoatm|redbox|libertyx|western union|moneygram|parcel shop|for rehoming|^boulder,? ?(co|colorado)?$|^colorado$|^test\b|propane exchange|\bnotary\b", re.I)
    OUTDOOR = re.compile(r'trail|park|mountain|lake|climbing|cave|geographic|canyon|forest|nature|dog_park|playground')
    LEGAL = re.compile(r",? \(?(llc|l\.l\.c\.|inc|p\.?c|pllc|corp|ltd|llp|incorporated)\.?\)?$", re.I)
    SMALL = {'Of','And','The','At','In','On','For'}
    def tidy(n):
        n = re.sub(r'\s*#\s?\d+$', '', n); n = LEGAL.sub('', LEGAL.sub('', n.strip()))
        n = re.sub(r'\s*[|•–-]\s*(boulder|superior|louisville)(,? (co|colorado))?$', '', n, flags=re.I)
        if n.isupper() and len(n) > 5: n = ' '.join(w if len(w) < 3 or re.search(r'\d', w) else w.capitalize() for w in n.split())
        return re.sub(r"(?<=\w)(?<!^)\b (Of|And|The|At|In|On|For)\b", lambda m: m.group(0).lower(), n)
    pl = load('place')
    zip_ok = lambda a: (town_name(a.get('locality') or ''), (a.get('postcode') or '')[:5], region(a) or CODE) in GOOD
    # A street the map drawing has under another name, or not at all, is listed the way the address says it
    PLAIN = re.compile(r"[A-Za-z0-9 .'/-]*\b(st|street|ave?|avenue|rd|road|dr|drive|blvd|boulevard|ct|court|cir|circle|ln|lane|pl|place|pkwy|parkway|hwy|highway|way|ter|terrace|sq|square|loop|trl|trail|fm|business|route|us|cr|broadway|expressway|expy)\b[A-Za-z0-9 .]{0,12}", re.I)
    def new_street(text, spot):
        text = ' '.join(LONG.get(w.lower().strip('.'), w) if i or w.lower().strip('.') in COMPASS else w for i, w in enumerate(text.split())).strip(' .')
        if not PLAIN.fullmatch(text) or len(text) > 40: return None
        streets.append(text); street_at.append(spot); by_words.setdefault(tuple(words(text)), len(streets) - 1)
        return len(streets) - 1
    drops = [(re.compile(d['name'], re.I), re.compile(d.get('at', ''), re.I)) for d in extra['drop']]
    count = collections.Counter()
    for g, n, ad, tx, conf, st, src, br in zip(pl.geometry, pl.names, pl.addresses, pl.taxonomy, pl.confidence, pl.operating_status, pl.sources, pl.brand):
        q = wkb.loads(g); lat, lon = q.y, q.x
        if not inside(lat, lon): continue
        name = tidy(html.unescape(n['primary'])); a = ad[0] if ad is not None and len(ad) else {}
        if (a.get('country') or 'US') != 'US': continue
        if a.get('locality'): name = re.sub(r'\s*[|•–-]\s*' + re.escape(a['locality']) + r'(,? (' + STATE + '|' + CODE + r'))?$', '', name, flags=re.I) or name  # "Berliner Pub - Renton"
        # "Starbucks Coffee Company" is listed as Starbucks, so all of a chain's locations sort as one
        chain = ((br or {}).get('names') or {}).get('primary') if br is not None else None
        if chain and words(name)[:len(words(chain))] == words(chain) and re.fullmatch(r"\W*((coffee|company|co|store|restaurants?|grocery|supermarket|mexican grill|market|gas station|convenience|#?\d+|boulder|-|,|\|)\W*)*", name[len(chain):], re.I): name = chain
        name = re.sub(r'^Starbucks Coffee( Company)?$', 'Starbucks', name)
        free = a.get('freeform') or ''; city = a.get('locality') or ''
        kind = (tx or {}).get('primary') or ''; top = (tx or {}).get('hierarchy')[0] if tx is not None and (tx or {}).get('hierarchy') is not None else ''
        outdoor = bool(OUTDOOR.search(kind))
        if st == 'permanently_closed': count['closed'] += 1; continue
        if conf < (.5 if not outdoor else .6): count['doubtful'] += 1; continue
        if JUNK.search(name) or not re.search('[A-Za-z0-9]', unicodedata.normalize('NFD', name)) or len(name) < 2 or kind in ('atms',): count['junk'] += 1; continue
        if any(a_.search(name) and b_.search(free) for a_, b_ in drops): count['listed as wrong'] += 1; continue
        m = re.match(r'\s*(\d+[A-Za-z]?)\b[\s-]+(.*)', free)
        num, street = '', None
        if m:
            road = re.split(r',|\b(?:ste|suite|unit|apt|bldg|building|fl|floor|rm)\b\.?|#', m[2], flags=re.I)[0]
            house = m[1].upper()
            road = re.sub(r'^[A-DF-MO-RT-VX-Z]\.? (?=\w)', '', road)  # "637 B S Broadway": the letter is a door
            street = street_of(road)
            # "40-18 Junction Blvd" in Queens, "1200-1210 Main St" and "12 1/2 Main St": the second number isn't the street's
            two = re.match(r'(\d+)(?:/\d+|[A-Za-z])?[\s-]+(.*)', road)
            if street is None and two and set(words(two[2])) - TYPES:
                road = two[2]; street = street_of(road)
                if CODE == 'NY' and re.fullmatch(r'\d{1,3}', m[1]) and re.fullmatch(r'\d\d', two[1]): house = m[1] + '-' + two[1]
            if street is None and conf >= .75: street = new_street(road, (round(lat, 5), round(lon, 5)))
            if street is not None: num = house
        if not num and not outdoor and top not in ('education','cultural_and_historic','geographic_entities','sports_and_recreation','arts_and_entertainment') and kind != 'shopping_mall': count['no address'] += 1; continue
        if city and not outdoor and city.title() in CITY and meters(CITY[city.title()], (lat, lon)) > 25000: count['other city'] += 1; continue
        datasets = {s['dataset'] for s in src} - {'Overture','Overture-signals'}
        sure = st == 'open' or conf >= .9 or len(datasets) > 1
        if re.search(r'\b(m\.?d|d\.?o|d\.?d\.?s|d\.?m\.?d|ph\.?d|psy\.?d|l\.?p\.?c|lcsw|lmt|d\.?c|dvm|cpa|esq|r\.?n)\b\.?|^dr\.? ', name, re.I): top = 'person'; kind_main = False
        else: kind_main = True
        main = kind_main and bool((top in MAIN or top == 'health_care' or MAIN_KINDS.search(kind)) and not NOT_MAIN.search(kind))
        add(name, lat, lon, kind, sure, main, num, street, (a.get('postcode') or '')[:5], 'p', conf, ((br or {}).get('names') or {}).get('primary') if br is not None else None, town_name(city) if zip_ok(a) else '', region(a))

    def named(t, keep):
        d = load(t)
        for g, n, c, sub in zip(d.geometry, d.names, d['class'], d.subtype):
            q = wkb.loads(g).representative_point(); name = n['primary'].strip()
            if not inside(q.y, q.x) or any(a_.search(name) and not b_.pattern for a_, b_ in drops): continue
            k = keep(c if isinstance(c, str) else sub if isinstance(sub, str) else '', name)
            if k: add(name, q.y, q.x, k[0], True, k[1])
    def land_use(c, n):
        if c in ('park','recreation_ground','green'): return 'park', True
        if c in ('school','university','college','cemetery','golf_course','dog_park','playground','stadium','marina'): return c, True
        if c == 'retail': return 'shopping_mall', True
        if c in ('garden','nature_reserve','industrial','commercial','residential','farmland','farmyard','protected_landscape_seascape'): return c, c in ('garden','nature_reserve')
        if c in ('pitch','track') and re.search(r'field|court|stadium|track|diamond', n, re.I): return 'sports_field', False
    def infra(c, n):
        trailhead = re.search(r'trailhead|\bTH\b', n, re.I)
        if c == 'parking': return ('trailhead', True) if trailhead else ('park_and_ride', True) if re.search('park-n-ride', n, re.I) else ('parking', False) if len(n) > 3 else None
        if c == 'information' and trailhead: return 'trailhead', True
        if c == 'viewpoint' and not n.startswith('Tour Stop'): return 'viewpoint', True
        if c in ('airport','bus_station','camp_site','picnic_site','amphitheatre'): return c, True
        if c == 'charging_station' and 'Tesla' in n: return 'charging_station', True
    def water(c, n):
        if c in ('lake','reservoir','pond','water'): return 'lake', True
        if c == 'swimming_pool': return c, True
    def land(c, n):
        if c in ('peak','cave_entrance'): return 'mountain' if c == 'peak' else 'cave', True
        if c in ('bare_rock','rock','cliff','ridge'): return 'rock_climbing_spot', bool(re.search('Flatiron$|Royal Arch|Dinosaur Rock', n))
    def building(c, n):
        if not re.search('[A-Za-z]{3}', n) or re.fullmatch(r'(TB|Annex|Building|Bldg|Garage|Storage|Unit)\b.{0,4}', n) or re.match(r'\d+ [A-D]$', n): return None
        if re.fullmatch('storage|restrooms?|general store|box office|office|garage|clubhouse|barn|pool|shed|main office', n, re.I): return None
        return ({'apartments':'apartment_building','residential':'apartment_building','dormitory':'dormitory','church':'place_of_worship','religious':'place_of_worship','university':'campus_building','hotel':'hotel','library':'library','school':'school','post_office':'post_office','fire_station':'fire_station','hospital':'hospital'}.get(c, 'building'), True)
    for t, k in dict(land_use=land_use, infrastructure=infra, water=water, land=land, building=building).items(): named(t, k)
    d = load('division')
    for g, n, sub in zip(d.geometry, d.names, d.subtype):
        q = wkb.loads(g).representative_point()
        if inside(q.y, q.x): add(n['primary'], q.y, q.x, 'neighborhood')
    areas = [a for a in extra['areas'] if a[1] < LAT0 + .1 and a[2] > LAT0 and a[3] < LON0 + .1 and a[4] > LON0]
    if not home: areas += [[r['name'], round(r['lat'] - .007, 4), round(r['lat'] + .007, 4), round(r['lon'] - .009, 4), round(r['lon'] + .009, 4)] for r in rows if r['kind'] == 'neighborhood']
    for name, parts in trails.items(): add(name, *middle([p for x in parts for p in x]), 'trail', True, bool(re.search(r'Trail|Path|Greenway', name)))
    for x in extra['add']:
        if inside(x['lat'], x['lon']): add(x['name'], x['lat'], x['lon'], x['kind'], num=x.get('num', ''), street=street_of(x['street']) if x.get('street') else None, src='c', conf=2)

    # ---------- fold repeats ----------
    FILL = {'the','of','and','at','in',*(['boulder'] if home else []),CODE.lower(),*STATE.lower().split(),'company','store','market','restaurant','branch','location'}
    core = lambda n: [w for w in words(n) if w not in FILL] or words(n)
    cells = {}  # about 500 meters: word to the places with it, as numbers in `kept`
    def note(r):
        cell = cells.setdefault(r['key'], {})
        for w in {*r['core'], ' ' + r['joined']}: cell.setdefault(w, []).append(r['n'])
    rows.sort(key=lambda r: (r['src'] != 'c', not r['sure'], r['src'] != 'p' or not r['num'], len(r['name']) > 45, -r['conf'], len(r['name'])))
    kept = []
    OUT_KINDS = re.compile('trail|park|lake|mountain|campus|school|university|dormitory|apartment|cemetery|golf|nature|neighborhood')
    for r in rows:
        c = core(r['name']); cs = set(c); key = (round(r['lat']*200), round(r['lon']*150)); twin = None
        joined = r['joined_'] = ''.join(c)
        for da in (-1,0,1):
            for db in (-1,0,1):
                cell = cells.get((key[0]+da, key[1]+db))
                if twin or not cell: continue
                # only the ones that share a word or are spelled the same can be the same place
                for n in sorted({n for w in {*cs, ' ' + joined} for n in cell.get(w, ())}):
                    k = kept[n]
                    far = meters((r['lat'], r['lon']), (k['lat'], k['lon']))
                    same = joined == k['joined']
                    near = 900 if same and r['src'] == k['src'] == 'o' and r['kind'] == k['kind'] == 'building' else 400 if r['src'] != k['src'] or OUT_KINDS.search(r['kind']) and OUT_KINDS.search(k['kind']) else 150
                    spot = r['num'] and r['num'] == k['num'] and r['street'] == k['street']
                    sub = (k['core'] <= cs and (words(r['name'])[:1] == words(k['name'])[:1])) or (cs <= k['core'] and len(cs) > 1)
                    if (same and (far < near or spot)) or (sub and (spot or far < 40) and r['main'] == k['main']): twin = k; break
        if twin:
            # the map drawing knows a building's spot better than a business listing does
            if r['src'] == 'o' and twin['src'] == 'p' and r['joined_'] == twin['joined'] and not twin.get('drawn'): twin.update(lat=r['lat'], lon=r['lon'], drawn=True)
            # keep the store's own name, not the name of its pharmacy or money desk
            if cs < twin['core'] and r['src'] == twin['src']:
                r['name'], twin['name'] = twin['name'], r['name']; twin['kind'] = r['kind']; twin['core'] = cs; twin['joined'] = joined; note(twin)
            if words(r['name']) != words(twin['name']): twin['alt'].add(r['name'])
            if not twin['num'] and r['num']: twin.update(num=r['num'], street=r['street'], zip=r['zip'])
            twin['main'] |= r['main']; continue
        r['core'] = cs; r['joined'] = joined; r['n'] = len(kept); r['key'] = key; kept.append(r); note(r)
    # the same trail or lake drawn in several pieces
    seen = {}; out = []
    for r in kept:
        k = (r['joined'], re.sub('hiking_|recreational_', '', r['kind']).split('_')[0])
        if k in seen and r['kind'] in ('trail','lake','hiking_trail','rock_climbing_spot','park','nature_reserve') and meters((r['lat'], r['lon']), seen[k]) < 6000 and not r['num']: continue
        seen.setdefault(k, (r['lat'], r['lon'])); out.append(r)
    kept = out

    # ---------- wrong spots: an address far from everything else at the same address or block ----------
    block = collections.defaultdict(list)
    for r in kept:
        if r['num'] and r['src'] == 'p': block[(r['street'], int(re.match(r'\d+', r['num'])[0]) // 100)].append(r)
    moved = []
    for k, rs in block.items():
        if len(rs) < 4: continue
        med = tuple(sorted(r[x] for r in rs)[len(rs)//2] for x in ('lat','lon'))
        for r in rs:
            if meters((r['lat'], r['lon']), med) > 500:
                same = [x for x in rs if x['num'] == r['num'] and x is not r and meters((x['lat'], x['lon']), med) < 500]
                moved.append((r['name'], r['num'], streets[k[0]], round(meters((r['lat'], r['lon']), med)), bool(same)))
                if same: r['lat'], r['lon'] = same[0]['lat'], same[0]['lon']
                else: r['sure'] = False

    # ---------- nicknames ----------
    missed = []
    for x in extra['nicknames']:
        rx = re.compile(x['name'], re.I); hits = [r for r in kept if rx.search(r['name']) and ('kind' not in x or re.search(x['kind'], r['kind'])) and ('num' not in x or x['num'] == r['num'])]
        if x.get('one') and hits: hits = hits[:1]
        if not hits: missed.append(x['name'])
        for r in hits: r['alt'] |= set(x['also']); r['main'] = True; r['sure'] = True; r['kind'] = x.get('kind_is', r['kind'])

    # ---------- wrong copies of a landmark, named with the part of town they are really in ----------
    for x in extra['only']:
        rx = re.compile(x['name'], re.I)
        kept = [r for r in kept if not rx.search(r['name']) or meters((r['lat'], r['lon']), (x['lat'], x['lon'])) < x['within']]

    # ---------- write ----------
    if not kept and not len(houses_in): return None
    kept.sort(key=lambda r: (not (r['main'] and r['sure']), not r['main'], not r['sure'], -r['conf']))
    kept = kept[:MOST]
    known = [r for r in kept if r['city'] and r['zip'] and r['num']]
    city = CITY and min(CITY, key=lambda c: meters(CITY[c], (LAT0 + .05, LON0 + .05)))
    grid = collections.defaultdict(list)
    for r in known: grid[(round(r['lat']*100), round(r['lon']*100))].append(r)
    def town(r):
        if r['city'] and r['zip'] and r['num']: return r['city'].replace('Boulder County', 'Boulder') + '|' + r['zip'] + ('' if r['state'] == CODE else '|' + STATES[r['state']])
        c = [k for a in range(-2, 3) for b in range(-2, 3) for k in grid[(round(r['lat']*100)+a, round(r['lon']*100)+b)]] or known
        if not c: return (city or '') + '|'
        k = min(c, key=lambda k: meters((k['lat'], k['lon']), (r['lat'], r['lon'])))
        return k['city'].replace('Boulder County', 'Boulder') + '|' + k['zip'] + ('' if k['state'] == CODE else '|' + STATES[k['state']])
    towns = []; kinds = []
    def idx(l, v):
        if v not in l: l.append(v)
        return l.index(v)
    data = []
    kept.sort(key=lambda r: (r['name'].lower(), r['lat']))
    for r in kept:
        alt = [a for a in sorted(r['alt']) if a.lower() != r['name'].lower()][:14]
        row = [r['name'], round((r['lat']-LAT0)*1e5), round((r['lon']-LON0)*1e5), idx(kinds, r['kind']), (1 if r['main'] and r['sure'] else 0), r['num'], -1 if r['street'] is None or not r['num'] else r['street'], idx(towns, town(r))]
        if alt: row.append(alt)
        data.append(row)
    # ---------- street addresses: for each street and town, its house numbers and where they are, packed as steps from one to the next ----------
    houses = []; count_houses = 0
    if len(houses_in):
        by_road = {}
        for text in houses_in.street.unique():
            w = words(text)
            if not w or len(text) > 60: continue
            i = exactly.get(tuple(w))
            if i is None:
                name = ' '.join(LONG.get(x.lower().strip('.'), x.capitalize() if x.isupper() or x.islower() else x) if n or x.lower().strip('.') in COMPASS else x.capitalize() if x.isupper() or x.islower() else x for n, x in enumerate(text.split()))
                name = re.sub(r'\b(\d+)(St|Nd|Rd|Th)\b', lambda m: m[1] + m[2].lower(), re.sub(r'\b\d+(ST|ND|RD|TH)\b', lambda m: m[0].lower(), name))
                i = exactly[tuple(w)] = len(streets); streets.append(name); street_at.append(None)
            by_road[text] = i
        h = houses_in.assign(road=houses_in.street.map(by_road)).dropna(subset=['road'])
        # OpenStreetMap only fills in what the official lists don't have
        official = set(zip(h.road[~h.osm], h.number[~h.osm]))
        h = h[[not o or (a, b) not in official for o, a, b in zip(h.osm, h.road, h.number)]]
        h = h.assign(road=h.road.astype(int), y=np.rint((h.lat - LAT0) * 1e4).astype(int), x=np.rint((h.lon - LON0) * 1e4).astype(int)).drop_duplicates(['road', 'town', 'number']).sort_values(['road', 'town', 'number'])
        for (road, town_), g in h.groupby(['road', 'town'], sort=False):
            if street_at[road] is None: street_at[road] = (LAT0 + g.y.iloc[len(g) // 2] / 1e4, LON0 + g.x.iloc[len(g) // 2] / 1e4)
            city_, zip_, st_ = town_.split('|')
            text = ''; n0 = y0 = x0 = 0
            for n, y, x in zip(g.number.tolist(), g.y.tolist(), g.x.tolist()):
                text += packed(n - n0) + signed(y - y0) + signed(x - x0); n0, y0, x0 = n, y, x
            houses.append([road, idx(towns, city_ + '|' + zip_ + ('' if st_ == CODE else '|' + STATES[st_])), text]); count_houses += len(g)
    enc = lambda p: [round((p[0]-LAT0)*1e5), round((p[1]-LON0)*1e5)]
    text = json.dumps(dict(at=[LATI, LONI], state=STATE, code=CODE, kinds=kinds, towns=[t.split('|') for t in towns], areas=areas, streets=[[s, *enc(p)] for s, p in zip(streets, street_at)], corners=[[a, b, *enc(p)] for (a, b), p in sorted(corners.items())], houses=houses, places=data), separators=(',', ':'), ensure_ascii=False)
    open(f'{OUT}/{LATI}_{LONI}.json', 'w').write(text)
    return f'{LATI}_{LONI}', len(data), count_houses, len(text.encode()), CODE, dict(count), missed if home else None

NEEDS = dict(place=['geometry','names','addresses','taxonomy','confidence','operating_status','sources','brand'], segment=['geometry','names','class'], address=['number','street','lat','lon','town','state','osm'], **{t: ['geometry','names','class','subtype'] for t in KINDS_OF_FILE})
EMPTY = {t: pd.DataFrame(columns=c) for t, c in NEEDS.items()}

def read(kind, cell, tidy):
    files = sorted(glob.glob(f'{DATA}/{kind}/{cell}/*.parquet'))
    if not files: return None
    return pd.concat([tidy(pq.read_table(f).to_pandas().assign(**({'osm': 'osm' in os.path.basename(f)} if kind == 'address' else {}))) for f in files], ignore_index=True)

# Street addresses with a plain house number. "43-12" in Queens is kept as 4312, and "12 1/2" and "12 B" as 12
def tidy_addresses(d, listings):
    d = d[d.street.notna() & d.number.notna()]
    part = d.number.str.strip().str.extract(r'^(\d{1,6})(?:-(\d{1,4}))?(?:\s*[A-Za-z]|\s+\d/\d)?$')
    abroad = d.osm & (d.postcode.fillna('').str.contains('[A-Za-z]') | d.address_levels.map(lambda l: bool(l is not None and len(l) and (l[0].get('value') or '').strip()) and (l[0]['value'].strip().upper() not in ABBREVIATED))) if d.osm.any() else d.osm
    ok = part[0].notna() & ~abroad; d, part = d[ok], part[ok]
    number = (part[0] + part[1].fillna('')).str.slice(0, 9).astype('int64')
    level = lambda i: d.address_levels.map(lambda l: (l[i].get('value') or '') if l is not None and len(l) > i else '')
    state = level(0).str.upper().str.strip()
    state = state.map({v.upper(): k for k, v in STATES.items()}).fillna(state)
    city = d.postal_city.fillna('').where(d.postal_city.fillna('') != '', level(1).str.split(', ').str[-1])
    seen = {}; towns = set(listings.city)
    def nice(c):
        if c not in seen:
            name = re.sub(r'^(City|Town|Village) Of ', '', town_name(c)); short = re.sub(r' (Township|Borough|Village|Town|City Of)$', '', name)
            seen[c] = name if name in towns or (short not in towns and re.search(' (Village|Town)$', name)) else short
        return seen[c]
    out = pd.DataFrame(dict(number=number, street=d.street.str.strip(), lat=d.lat.astype(float), lon=d.lon.astype(float), state=state, city=city.map(nice), zip=d.postcode.fillna('').astype(str).str.extract(r'^(\d{5})')[0].fillna(''), osm=d.osm))
    # OpenStreetMap often leaves out the town, zip or state: take them from the closest listing or address that has all three
    whole = (out.city != '') & (out.zip != '') & out.state.isin(STATES)
    known = pd.concat([out[whole].iloc[::5], listings])
    if len(known) and not whole.all():
        lack = ~whole; k = math.cos(math.radians(out.lat.iloc[0]))
        far, at = cKDTree(np.c_[known.lat, known.lon * k]).query(np.c_[out.lat[lack], out.lon[lack] * k])
        near = known.iloc[at]
        for c in ('city', 'zip', 'state'):
            mine = out.loc[lack, c]; bad = (mine == '') if c != 'state' else ~mine.isin(STATES)
            out.loc[lack, c] = np.where(bad & (far < .3), near[c].values, mine)
    # a town OpenStreetMap has for a zip where hardly any business gives it is most likely a mistake
    if len(listings) and out.osm.any():
        n = listings.groupby(['zip', 'city', 'state']).size(); top = n[n.groupby('zip').idxmax().values].reset_index().set_index('zip')
        odd = out.osm & out.zip.isin(top.index) & ~pd.Series(list(zip(out.zip, out.city, out.state)), index=out.index).isin(set(n.index))
        for c in ('city', 'state'): out.loc[odd, c] = out.zip[odd].map(top[c])
    out['town'] = out.city + '|' + out.zip + '|' + out.state
    return out[(out.number > 0) & (out.street != '') & out.state.isin(STATES)]

def cell_of(cell):
    done = f'{OUT}/log/{cell}.json'
    if os.path.exists(done): return
    south, west = (int(x) for x in cell.split('_')); started = time.time()
    ours = lambda k: south * 10 <= k[0] < south * 10 + 20 and west * 10 <= k[1] < west * 10 + 20
    squares = collections.defaultdict(dict); CITY = {}; GOOD = set(); listings = pd.DataFrame(columns=['lat', 'lon', 'city', 'zip', 'state'])
    for t in ['place', 'segment', 'address', *KINDS_OF_FILE]:
        # addresses are tidied one file at a time, because the raw ones take a lot of memory
        d = read(t, cell, (lambda x: tidy_addresses(x, listings)) if t == 'address' else lambda x: x)
        if d is None: continue
        rowsof = collections.defaultdict(list)
        if t == 'address':
            for k, ix in d.groupby([np.floor(np.round(d.lat * 10, 5)).astype(int), np.floor(np.round(d.lon * 10, 5)).astype(int)]).indices.items():
                if ours(k): squares[tuple(map(int, k))][t] = d.iloc[ix]
            continue
        spots = collections.defaultdict(list); found = []
        for i, g in enumerate(d.geometry):
            shape = wkb.loads(g)
            if t == 'segment': keys = {square(y, x) for x, y in shape.coords}
            else: q = shape.representative_point(); keys = {square(q.y, q.x)}
            for k in keys:
                if ours(k): rowsof[k].append(i)
            if t == 'place':
                a = d.addresses.iat[i]
                if a is not None and len(a) and (a[0].get('country') or 'US') != 'US': found.append((shape.y, shape.x, '-', '-', 'abroad'))
                if a is not None and len(a) and a[0].get('locality') and region(a[0]):
                    spots[(a[0]['locality'].title(), region(a[0]))].append((shape.y, shape.x))
                    if re.match(r'\d{5}', a[0].get('postcode') or ''): found.append((shape.y, shape.x, town_name(a[0]['locality']), a[0]['postcode'][:5], region(a[0])))
        if found:
            listings = pd.DataFrame(found, columns=listings.columns)
            GOOD = believable(listings[(listings.state != 'abroad') & (listings.city != '')])
            listings = listings[[s == 'abroad' or (c, z, s) in GOOD for c, z, s in zip(listings.city, listings.zip, listings.state)]]
        for c, ps in spots.items():
            if len(ps) >= 8: CITY[c] = tuple(sorted(p[n] for p in ps)[len(ps) // 2] for n in (0, 1))
        for k, ix in rowsof.items(): squares[k][t] = d.iloc[ix]
    made = [r for k, v in sorted(squares.items()) if any(x in v for x in ('place', 'segment', 'address')) for r in [build((k, v, CITY, GOOD))] if r]
    json.dump(made, open(done, 'w'))
    return cell, len(made), sum(r[1] for r in made), sum(r[2] for r in made), round(time.time() - started)

def main():
    os.makedirs(OUT + '/log', exist_ok=True)
    cells = sys.argv[4].split(',') if len(sys.argv) > 4 else sorted({c for t in ('place', 'address', 'segment') for c in os.listdir(f'{DATA}/{t}')})
    if len(cells) > 1:  # each in a program of its own, as many at once as fit in the memory
        weight = {c: sum(os.path.getsize(f) for t in ('place', 'address', 'segment', 'building') for f in glob.glob(f'{DATA}/{t}/{c}/*')) for c in cells}
        need = lambda c: .5 + weight[c] / 1e9 * float(os.environ.get('GB_EACH', 30))
        left = sorted((c for c in cells if not os.path.exists(f'{OUT}/log/{c}.json')), key=lambda c: -weight[c]); going = {}
        while left or going:
            for c in [c for c, p in going.items() if p.poll() is not None]:
                if going.pop(c).returncode: print('FAILED', c, flush=True)
            room = float(os.environ.get('GB', 12)) - sum(need(c) for c in going)
            c = next((c for c in left if need(c) <= room or not going), None) if len(going) < 4 else None
            if c: left.remove(c); going[c] = subprocess.Popen([sys.executable, *sys.argv[:4], c])
            else: time.sleep(.2)
    else:
        r = cell_of(cells[0])
        if r: print(*r, round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 1), 'GB', flush=True)
        return
    all_ = [r for f in glob.glob(OUT + '/log/*.json') for r in json.load(open(f))]
    print('squares', len(all_), 'places', sum(r[1] for r in all_), 'addresses', sum(r[2] for r in all_), 'MB', sum(r[3] for r in all_) // 1e6)

if __name__ == '__main__': main()
