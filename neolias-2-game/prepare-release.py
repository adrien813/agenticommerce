from pathlib import Path
import base64,zlib,hashlib,json,argparse,re
def make(a, target, key, folder):
    # Align on exported Godot files. Consecutive assets and alignment padding collapse to one range.
    b=Path(target).read_bytes()
    idx={a[n:n+48]:n for n in range(0,len(a)-48,512)}
    ops=[]
    i=last=0
    while i<len(b)-48:
        hit=idx.get(b[i:i+48])
        if hit is None:
            i+=16
            continue
        j=hit
        while j>=16 and i-last>=16 and a[j-16:j]==b[i-16:i]:
            j-=16
            i-=16
        if i>last:ops.append(base64.b64encode(b[last:i]).decode())
        length=48
        for size in (65536,4096,128,16):
            while i+length+size<=len(b) and a[j+length:j+length+size]==b[i+length:i+length+size]:
                length+=size
        ops.append([j,length])
        last=i=i+length
    if last<len(b):ops.append(base64.b64encode(b[last:]).decode())
    assert b==b''.join(base64.b64decode(v) if type(v)==str else a[v[0]:sum(v)] for v in ops)
    out=zlib.compress(json.dumps(ops,separators=(',',':')).encode(),9)
    print(key,len(ops),len(out),hashlib.sha256(b).hexdigest())
    parts=[]
    size=2_700_000
    for i in range(0,len(out),size):
        path=key+'-'+str(i//size)+'.bin'
        (folder/path).write_bytes(out[i:i+size])
        parts.append(path)
    return dict(parts=parts,size=len(b),sha256=hashlib.sha256(b).hexdigest())

if __name__=='__main__':
    cli=argparse.ArgumentParser(description="Crée les paquets différentiels de Néolias 2 dans un dossier de préparation.")
    cli.add_argument('public',type=Path)
    cli.add_argument('atelier',type=Path)
    cli.add_argument('--base',type=Path,help="Copie locale de la base Atelier, par défaut les 17 segments du dépôt")
    cli.add_argument('--version',required=True)
    cli.add_argument('--source',required=True,help="Commit du projet Godot")
    cli.add_argument('--output',type=Path,required=True)
    args=cli.parse_args()
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',args.version) or not re.fullmatch('[a-f0-9]{40}',args.source):
        cli.error('Version ou commit invalide')
    root=Path(__file__).resolve().parent
    original=args.base.read_bytes() if args.base else b''.join(
        (root/'atelier-pack'/f'chunk-{n:02d}.bin').read_bytes() for n in range(17))
    if hashlib.sha256(original).hexdigest()!='535095dee84ba0fa133f77c8514ff203621d891a792103810cfd019362be49fd':
        cli.error('Base Atelier invalide')
    if args.public.read_bytes()==args.atelier.read_bytes():
        cli.error('Les deux profils doivent être distincts')
    args.output.mkdir(parents=True,exist_ok=False)
    label=args.version.replace('.','')
    public=make(original,args.public,'public'+label,args.output)
    atelier=make(args.public.read_bytes(),args.atelier,'atelier'+label,args.output)
    info=dict(version=args.version,public=public,atelier=atelier,source=args.source)
    (args.output/'packs.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf-8')
