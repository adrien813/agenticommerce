"""Build the two releases from the same verified base and the official engine."""
from pathlib import Path
import base64, hashlib, io, json, os, subprocess, tempfile, zipfile, zlib
os.chdir(Path(__file__).resolve().parent)
out=Path('dist')
out.mkdir(exist_ok=True)
release=Path('release')
config=json.loads((release/'packs.json').read_text(encoding='utf-8'))
assert config['version']==json.loads(Path('package.json').read_text())['version']
def digest(data):
    return hashlib.sha256(data).hexdigest()

def restore(base, profile):
    spec=config[profile]
    delta=b''.join((release/path).read_bytes() for path in spec['parts'])
    parts=json.loads(zlib.decompress(delta))
    data=bytearray()
    for part in parts:
        if isinstance(part,str):
            data.extend(base64.b64decode(part,validate=True))
        else:
            offset,size=part
            data.extend(base[offset:offset+size])
    if len(data)!=spec['size'] or digest(data)!=spec['sha256']:
        raise ValueError(f'Export invalide ({profile})')
    return data

base=b''.join(Path('atelier-pack',f'chunk-{n:02d}.bin').read_bytes() for n in range(17))
if digest(base)!='535095dee84ba0fa133f77c8514ff203621d891a792103810cfd019362be49fd':
    raise ValueError('Base PCK incomplète')
public=restore(base,'public')
del base
atelier=restore(public,'atelier')

name='Godot_v4.8-stable_export_templates.tpz'
urls=['https://github.com/godotengine/godot-builds/releases/download/4.8-stable/'+name,
      'https://downloads.godotengine.org/?version=4.8&flavor=stable&slug=export_templates.tpz&platform=templates']
with tempfile.TemporaryDirectory() as temp:
    archive=Path(temp)/name
    for url in urls:
        if subprocess.run(['curl','-fsSL','--retry','2','--max-time','360','-o',str(archive),url]).returncode==0 and zipfile.is_zipfile(archive):
            break
    else: raise RuntimeError('Godot 4.8 export templates unavailable')
    with zipfile.ZipFile(archive) as source:
        data=source.read('templates/web_nothreads_release.zip')
    slug='godot48-'+digest(data)[:12]
    with zipfile.ZipFile(io.BytesIO(data)) as web:
        for member in web.namelist():
            file=Path(member).name
            if file.startswith('godot.') and file.endswith(('.js','.wasm')):
                (out/file.replace('godot.',slug+'.',1)).write_bytes(web.read(member))
wasm=out/(slug+'.wasm')
assert wasm.read_bytes()[:4]==b'\x00asm'
assert (out/(slug+'.js')).stat().st_size>10000

def publish(folder, profile, template, pack):
    folder.mkdir(exist_ok=True)
    pack_file=profile+'-'+config[profile]['sha256'][:12]+'.pck'
    (folder/pack_file).write_bytes(pack)
    page=Path(template).read_text(encoding='utf-8')
    for key,value in {
        'SCREEN_WIDGET':Path('ecran.html').read_text(encoding='utf-8'),
        'ENGINE_SLUG':'/'+slug,'PACK_NAME':pack_file,'GAME_VERSION':config['version'],
        'WASM_BYTES':wasm.stat().st_size,'PACK_BYTES':len(pack)
    }.items():
        if key not in page: raise ValueError('Marqueur absent '+key)
        page=page.replace(key,str(value))
    (folder/'index.html').write_text(page,encoding='utf-8')
    print(profile,config['version'],pack_file,len(pack),digest(pack),flush=True)

publish(out,'public','player.html',public)
publish(out/'atelier','atelier','atelier.html',atelier)
print('Godot 4.8',slug,wasm.stat().st_size,'source',config['source'])

# Les données du joueur vivent dans IndexedDB, hors du cache des fichiers du jeu.
assets=['/'+path.relative_to(out).as_posix() for path in out.glob(slug+'.*')]
assets+=['/public-'+config['public']['sha256'][:12]+'.pck',
         '/atelier/atelier-'+config['atelier']['sha256'][:12]+'.pck']
worker=Path('cache-jeu.js').read_text(encoding='utf-8')
(out/'cache-jeu.js').write_text(worker.replace('ASSET_PATHS',json.dumps(sorted(assets))),encoding='utf-8')
