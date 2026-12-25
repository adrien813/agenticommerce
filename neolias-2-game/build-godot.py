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

# Atelier reuses the player's assets, with its own compiled menu and profile.
import json, base64, zlib
lab=out/'atelier'
lab.mkdir(exist_ok=True)
lab_slug='atelier-ceaeb5fa'
recipe=json.loads(zlib.decompress(base64.b64decode(Path('atelier.delta').read_bytes())))
with pack.open('rb') as base, (lab/(lab_slug+'.pck')).open('wb') as target:
    check=hashlib.sha256()
    for entry in recipe:
        if isinstance(entry,str):
            segment=base64.b64decode(entry)
        else:
            offset,length=entry
            base.seek(offset)
            segment=base.read(length)
        target.write(segment)
        check.update(segment)
    if check.hexdigest()!='ceaeb5facc929cdb4793cd4763bb3d7b4977aff6a9f88f33b58fd7cf7cbf5809':
        raise ValueError('Atelier PCK mismatch')
for file in list(out.glob(slug+'.*')):
    if file.name.endswith(('.js','.wasm')):
        shutil.copyfile(file,lab/file.name.replace(slug,lab_slug,1))
lab_html=Path('atelier.html').read_text().replace('PACK_BYTES','82215316').replace('WASM_BYTES',str(wasm.stat().st_size)).replace('GAME_SLUG',lab_slug)
(lab/'index.html').write_text(lab_html)
print('Atelier verified',check.hexdigest())
