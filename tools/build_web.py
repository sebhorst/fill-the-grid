"""Build the standalone web version of Fill the Grid into /home/claude/web/site from the Claude artifact source."""
import os, re, shutil
SRC = '/home/claude/ftg'
OUT = '/home/claude/web/site'
DEPS = '/home/claude/webdeps/node_modules'
shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT + '/fonts')

html = open(f'{SRC}/index.html', encoding='utf-8').read()

# fonts: served from the site itself, no Google
FONTS = [('Barlow', 400, '@fontsource/barlow/files/barlow-latin-400-normal.woff2'),
         ('Barlow', 600, '@fontsource/barlow/files/barlow-latin-600-normal.woff2'),
         ('Barlow Condensed', 600, '@fontsource/barlow-condensed/files/barlow-condensed-latin-600-normal.woff2'),
         ('Barlow Condensed', 800, '@fontsource/barlow-condensed/files/barlow-condensed-latin-800-normal.woff2'),
         ('Zilla Slab', 600, '@fontsource/zilla-slab/files/zilla-slab-latin-600-normal.woff2'),
         ('Zilla Slab', 700, '@fontsource/zilla-slab/files/zilla-slab-latin-700-normal.woff2')]
faces = []
for fam, w, path in FONTS:
    fn = os.path.basename(path); shutil.copy(f'{DEPS}/{path}', f'{OUT}/fonts/{fn}')
    faces.append(f"@font-face{{font-family:'{fam}';font-weight:{w};font-style:normal;font-display:swap;src:url(fonts/{fn}) format('woff2')}}")
html, n1 = re.subn(r'<link rel="preconnect" href="https://fonts.googleapis.com">\s*', '', html)
html, n2 = re.subn(r'<link href="https://fonts.googleapis.com/css2[^"]*" rel="stylesheet">', '<style>' + ''.join(faces) + '</style>', html)
assert n1 == 1 and n2 == 1, (n1, n2)

# unlisted: ask search engines not to index; app-like on phones
html = html.replace('<meta name="viewport" content="width=device-width,initial-scale=1">',
    '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n<meta name="robots" content="noindex,nofollow">\n'
    '<link rel="manifest" href="manifest.webmanifest"><link rel="apple-touch-icon" href="icon-180.png"><meta name="apple-mobile-web-app-title" content="Fill the Grid">'
    '<style>html{padding:env(safe-area-inset-top,0) env(safe-area-inset-right,0) 0 env(safe-area-inset-left,0)}</style>'
    '<meta name="theme-color" content="#145028"><meta name="apple-mobile-web-app-capable" content="yes">'
    '<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent"><link rel="icon" href="icon.svg">', 1)
html = re.sub(r'<meta name="claude:search"[^>]*>\n?', '', html)

# phone-to-phone rooms: load PeerJS and the adapter before the game script
html = html.replace('<script>\n{', '<script src="peerjs.min.js"></script>\n<script src="peerroom.js"></script>\n<script>\n{', 1)
assert 'peerroom.js' in html
# installable app: offline cache for solo play
html = html.replace('</body>', "<script>if('serviceWorker' in navigator&&(location.protocol==='https:'||location.hostname==='localhost'))addEventListener('load',()=>navigator.serviceWorker.register('sw.js').catch(()=>{}))</script>\n</body>", 1)
assert 'sw.js' in html

open(f'{OUT}/index.html', 'w', encoding='utf-8').write(html)
for f in ('data.json', 'data_cricket.json'): shutil.copy(f'{SRC}/{f}', f'{OUT}/{f}')
shutil.copy(f'{DEPS}/peerjs/dist/peerjs.min.js', f'{OUT}/peerjs.min.js')
shutil.copy('/home/claude/web/src/peerroom.js', f'{OUT}/peerroom.js')
open(f'{OUT}/icon.svg', 'w').write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#145028"/>'
    '<g fill="#fff">' + ''.join(f'<rect x="{8+r%3*17}" y="{8+r//3*17}" width="14" height="14" rx="3"/>' for r in range(9)) + '</g>'
    '<rect x="25" y="25" width="14" height="14" rx="3" fill="#ffd400"/></svg>')
ICON = lambda full: ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">' + ('<rect width="64" height="64" fill="#145028"/>' if full else '<rect width="64" height="64" rx="14" fill="#145028"/>')
    + ('<g transform="translate(32 32) scale(.78) translate(-32 -32)">' if full else '<g>') + '<g fill="#fff">' + ''.join(f'<rect x="{8+r%3*17}" y="{8+r//3*17}" width="14" height="14" rx="3"/>' for r in range(9)) + '</g>'
    '<rect x="25" y="25" width="14" height="14" rx="3" fill="#ffd400"/></g></svg>')
import cairosvg, json, hashlib
for name, size, full in (('icon-180.png', 180, True), ('icon-192.png', 192, False), ('icon-512.png', 512, False), ('icon-maskable-512.png', 512, True)):
    cairosvg.svg2png(bytestring=ICON(full).encode(), write_to=f'{OUT}/{name}', output_width=size, output_height=size)
json.dump({'name': 'Fill the Grid', 'short_name': 'Fill the Grid', 'start_url': './', 'scope': './', 'display': 'standalone', 'orientation': 'portrait',
           'background_color': '#145028', 'theme_color': '#145028', 'description': 'Football and cricket grid quiz for mates',
           'icons': [{'src': 'icon-192.png', 'sizes': '192x192', 'type': 'image/png'}, {'src': 'icon-512.png', 'sizes': '512x512', 'type': 'image/png'},
                     {'src': 'icon-maskable-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'}]},
          open(f'{OUT}/manifest.webmanifest', 'w'), indent=1)
open(f'{OUT}/robots.txt', 'w').write('User-agent: *\nDisallow: /\n')
open(f'{OUT}/.nojekyll', 'w').write('')
open(f'{OUT}/LICENSES.md', 'w').write('''# Data credits

- Cricket answer list (data_cricket.json): built from Wikipedia (CC BY-SA 4.0, https://en.wikipedia.org) and Cricsheet (ODC-BY, https://cricsheet.org). This file is shared under CC BY-SA 4.0.
- Football answer list (data.json): built from the epldata project (https://github.com/pssguy/epldata), the Fantasy-Premier-League archive (https://github.com/vaastav/Fantasy-Premier-League), the Transfermarkt datasets by dcaribou (CC0, https://github.com/dcaribou/transfermarkt-datasets) and a hand-made list.
- PeerJS (MIT). Fonts: Barlow, Barlow Condensed, Zilla Slab (SIL Open Font License), via Fontsource.

Not affiliated with any league, club or data provider. Club badges are simple kit-colour designs, not official crests.
''')
SHELL = ['./', 'index.html', 'data.json', 'data_cricket.json', 'peerjs.min.js', 'peerroom.js', 'icon.svg', 'icon-192.png', 'manifest.webmanifest'] + ['fonts/' + f for f in sorted(os.listdir(OUT + '/fonts'))]
ver = hashlib.sha1(b''.join(open(os.path.join(OUT, f), 'rb').read() for f in SHELL[1:])).hexdigest()[:10]
open(f'{OUT}/sw.js', 'w').write('''// Offline cache: always try the network first so updates arrive, fall back to the saved copy.
const C='ftg-%s',SHELL=%s;
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(C).then(c=>c.addAll(SHELL)).catch(()=>{}))});
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET'||new URL(r.url).origin!==location.origin)return;
 e.respondWith(fetch(r).then(res=>{if(res.ok){const cp=res.clone();caches.open(C).then(c=>c.put(r,cp))}return res}).catch(()=>caches.match(r,{ignoreSearch:true}).then(m=>m||caches.match('index.html'))))});
''' % (ver, json.dumps(SHELL)))
print('built', sorted(os.listdir(OUT)), sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT) if os.path.isfile(os.path.join(OUT, f))) // 1024, 'KB')
