# Puts the squares into the files that go online. python3 pack.py <squares folder> <online folder> <made date>
# Busy squares keep a file of their own. The rest share one file for each block of 5 by 5 squares, so the country needs few files
# and a phone there gets its whole surroundings in one download. index.json tells the app which squares have their own file.
import json, os, re, sys, glob, collections, shutil
SRC, OUT, MADE = sys.argv[1:4]
MOST_FILES = 19500  # Cloudflare's free plan takes 20,000 files
MOST_BLOCK = 900_000  # bytes in a shared file, before compression
size = {tuple(map(int, os.path.basename(f)[:-5].split('_'))): os.path.getsize(f) for f in glob.glob(SRC + '/*_*.json')}
blocks = collections.defaultdict(list)
for k in size: blocks[(k[0] // 5, k[1] // 5)].append(k)
own = set()
def take_out(limit):  # which squares get their own file, if a shared file may be `limit` bytes
    out = set()
    for ks in blocks.values():
        left = sum(size[k] for k in ks)
        for k in sorted(ks, key=lambda k: -size[k]):
            if left <= limit: break
            out.add(k); left -= size[k]
    return out
limit = MOST_BLOCK
own = take_out(limit)
while len(own) + len(blocks) > MOST_FILES: limit = int(limit * 1.1); own = take_out(limit)
shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
index = {}
for (y, x), ks in sorted(blocks.items()):
    mask = 0; shared = []
    for k in sorted(ks):
        text = open(f'{SRC}/{k[0]}_{k[1]}.json').read()
        if k in own: mask |= 1 << ((k[0] - y * 5) * 5 + k[1] - x * 5); open(f'{OUT}/{k[0]}_{k[1]}.json', 'w').write(text)
        else: shared.append(f'"{k[0]}_{k[1]}":{text}')
    if shared: open(f'{OUT}/b{y}_{x}.json', 'w').write('{' + ','.join(shared) + '}')
    index[f'{y}_{x}'] = mask
json.dump(dict(about='Place and address lists for the Gas Fund app. Sources and licenses: sources.txt', made=MADE, blocks=index), open(OUT + '/index.json', 'w'), separators=(',', ':'))
# lists may be read from the website version of the app too, and kept by phones and Cloudflare for a day
open(OUT + '/_headers', 'w').write('/*\n  Access-Control-Allow-Origin: *\n  Cache-Control: public, max-age=86400\n')
# where it all comes from, for people. The app's Credits link to it
notes = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'README.md')).read().split('## Sources\n')[1]
open(OUT + '/sources.txt', 'w').write('PLACE AND ADDRESS LISTS OF THE GAS FUND APP: SOURCES AND LICENSES\n' + re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'\1 (\2)', notes))
files = [os.path.getsize(f) for f in glob.glob(OUT + '/*.json')]
print('squares', len(size), 'own file', len(own), 'shared files', len(files) - len(own) - 1, 'shared limit', limit, 'MB', round(sum(files) / 1e6), 'biggest', max(files), 'index', os.path.getsize(OUT + '/index.json'))
