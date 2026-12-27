from pathlib import Path
import os, io, zipfile, shutil, tempfile, hashlib, subprocess
os.chdir(Path(__file__).resolve().parent)
out=Path('dist')
out.mkdir(exist_ok=True)
slug='neolias-0d6a21a6'
pack=out/(slug+'.pck')
digest=hashlib.sha256()
with pack.open('wb') as stream:
    for n in range(28):
        piece=Path('web-pack', f'chunk-{n:02d}.bin').read_bytes()
        digest.update(piece)
        stream.write(piece)
if digest.hexdigest()!='0d6a21a667c9b086c4fd00f532a0aa6ef3f101a5f1341c5f1a28d2afd383b64e':
    raise ValueError('Incomplete PCK')
print('Game pack verified',pack.stat().st_size,flush=True)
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
    with zipfile.ZipFile(io.BytesIO(data)) as web:
        for member in web.namelist():
            file=Path(member).name
            if file.startswith('godot.') and file.endswith(('.js','.wasm')):
                (out/file.replace('godot.',slug+'.',1)).write_bytes(web.read(member))
wasm=out/(slug+'.wasm')
assert wasm.read_bytes()[:4]==b'\x00asm'
assert (out/(slug+'.js')).stat().st_size>10000
html=Path('player.html').read_text().replace('PACK_BYTES',str(pack.stat().st_size)).replace('WASM_BYTES',str(wasm.stat().st_size)).replace('GAME_SLUG',slug)
(out/'index.html').write_text(html)
print('Godot 4.8 web ready',[(p.name,p.stat().st_size) for p in out.iterdir()])

# Independent test pack. Keep the published player and its saved games unchanged.
lab=out/'atelier'
lab.mkdir(exist_ok=True)
lab_slug='atelier-d855b172'
check=hashlib.sha256()
base=bytearray()
for n in range(17):
    segment=Path('atelier-pack',f'chunk-{n:02d}.bin').read_bytes()
    base.extend(segment)
    check.update(segment)
if check.hexdigest()!='535095dee84ba0fa133f77c8514ff203621d891a792103810cfd019362be49fd':
    raise ValueError('Atelier PCK mismatch')
import json, base64, zlib
recipe=json.loads(zlib.decompress(base64.b64decode(Path('atelier-pack/revision.delta').read_bytes())))
check=hashlib.sha256()
with (lab/(lab_slug+'.pck')).open('wb') as target:
    for entry in recipe:
        if isinstance(entry,str):
            segment=base64.b64decode(entry)
        else:
            offset,length=entry
            segment=base[offset:offset+length]
        target.write(segment)
        check.update(segment)
if check.hexdigest()!='d855b172d76fa679c7bed6311a786db92fd0fd013fcc7edda551a6b64676bf1a':
    raise ValueError('Atelier revision mismatch')
for file in list(out.glob(slug+'.*')):
    if file.name.endswith(('.js','.wasm')):
        shutil.copyfile(file,lab/file.name.replace(slug,lab_slug,1))
lab_html=Path('atelier.html').read_text().replace('PACK_BYTES','48836124').replace('WASM_BYTES',str(wasm.stat().st_size)).replace('GAME_SLUG',lab_slug)
(lab/'index.html').write_text(lab_html)
print('Atelier verified',check.hexdigest())
