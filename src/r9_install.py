"""R9 ownership-based installer. It never touches an unowned existing file.
Runtime plugin data (.data, .save.lua) are deliberately outside the install manifest.
"""
from pathlib import Path, PurePosixPath
import hashlib, json, os, re, tempfile, shutil

NAME = re.compile(r'(?:[^/\\]+_)?WCU_[0-9a-f]{10}(?:_[A-Za-z0-9_]+)?\.(?:bus|cfg|txt|osc|lua|o3d|bmp|png|dds|tga|jpg|jpeg)', re.I)

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for buf in iter(lambda:f.read(1024*1024),b''):h.update(buf)
    return h.hexdigest()

def read_json(path, default=None):
    path=Path(path)
    if not path.exists():return default
    return json.loads(path.read_text(encoding='utf-8'))

def atomic_json(path, data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.wcu-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(data,f,indent=2,ensure_ascii=False,allow_nan=False);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def safe_path(root, rel):
    root=Path(root).resolve();rel=PurePosixPath(rel)
    if rel.is_absolute() or any(x in ('..','.') or '\\' in x or ':' in x for x in rel.parts):raise ValueError('Unsafe relative path')
    candidate=root.joinpath(*rel.parts)
    candidate.resolve().relative_to(root)
    # Don't follow existing symlinks/junctions even if they remain within the root.
    for q in [candidate,*candidate.parents]:
        if q==root:break
        if q.is_symlink() or (hasattr(q,'is_junction') and q.is_junction()):raise ValueError('Refusing symlink/junction: '+str(q))
    return candidate

def describe_export(out, slug, root, bus, model):
    out=Path(out);root=Path(root)
    files={}
    for component,sub in [('vehicle','OMSI2'),('lua','OpenOMSI')]:
        files[component]={p.relative_to(out/sub).as_posix():sha(p) for p in (out/sub).rglob('*') if p.is_file()}
    original={p.relative_to(root).as_posix():sha(p) for p in (bus,model)}
    atomic_json(out/'r9_manifest.json',{'version':1,'slug':slug,'originals':original,'files':files})

class Installer:
    def __init__(self,data,game,op):
        self.data=Path(data).resolve();self.game=Path(game).resolve();self.op=Path(op).resolve()
        if not (self.game/'Vehicles').is_dir() or not (self.op/'plugins').is_dir():raise ValueError('Choose valid OMSI and OpenOMSI roots (Vehicles and plugins must exist).')
        self.ledger=self.data/'installations.json'
    def load(self):return read_json(self.ledger,{'version':1,'installations':{}})
    def identity(self,slug):return hashlib.sha256((str(self.game).casefold()+'|'+str(self.op).casefold()+'|'+slug.casefold()).encode()).hexdigest()
    def roots(self,c):return self.game if c=='vehicle' else self.op
    def status(self,slug):
        return self.load()['installations'].get(self.identity(slug),{})
    def verify_originals(self,originals):
        failures=[]
        for rel,h in originals.items():
            p=safe_path(self.game,rel)
            if not p.is_file() or sha(p)!=h:failures.append(rel)
        return failures
    def verify(self,slug):
        r=self.status(slug)
        if not r:return {'installed':False,'originals_changed':[],'generated_changed':[]}
        changed=[]
        for c,files in r['files'].items():
            for rel,h in files.items():
                p=safe_path(self.roots(c),rel)
                if not p.is_file() or sha(p)!=h:changed.append(str(p))
        return {'installed':True,'originals_changed':self.verify_originals(r['originals']),'generated_changed':changed}
    def _ownership(self,state,exclude):
        owners={}
        for k,r in state['installations'].items():
            if k==exclude:continue
            for c,files in r['files'].items():
                base=Path(r['game'] if c=='vehicle' else r['op'])
                for rel,h in files.items():
                    p=safe_path(base,rel);owners.setdefault(str(p).casefold(),set()).add(h)
        return owners
    def _apply(self,changes,newstate):
        # First stage and back up every affected file. All paths validated by caller.
        self.data.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='wcu_transaction_',dir=self.data) as tmp:
            tmp=Path(tmp);backups=[];done=[];created_dirs=[]
            for i,(dst,src,expected) in enumerate(changes):
                if dst.exists():
                    if not dst.is_file() or expected is None or sha(dst)!=expected:raise ValueError('File changed during transaction: '+str(dst))
                    b=tmp/f'backup_{i}';shutil.copy2(dst,b)
                else:
                    if expected is not None:raise ValueError('File disappeared during transaction: '+str(dst))
                    b=None
                stage=None
                if src is not None:stage=tmp/f'new_{i}';shutil.copy2(src,stage)
                backups.append((dst,b,stage,expected))
            try:
                for dst,b,stage,expected in backups:
                    if dst.exists() and (expected is None or sha(dst)!=expected):raise ValueError('File changed: '+str(dst))
                    if not dst.exists() and expected is not None:raise ValueError('Missing file: '+str(dst))
                    if stage is None:
                        if dst.exists():dst.unlink();done.append((dst,b))
                    else:
                        dirs=[];d=dst.parent
                        while not d.exists():dirs.append(d);d=d.parent
                        dst.parent.mkdir(parents=True,exist_ok=True);created_dirs.extend(dirs)
                        fd,name=tempfile.mkstemp(prefix='.wcu-',dir=dst.parent);os.close(fd)
                        try:
                            shutil.copy2(stage,name)
                            if expected is None:
                                # Exclusive creation, not replace: race cannot overwrite unowned content.
                                with dst.open('xb') as out:
                                    done.append((dst,b));out.write(Path(name).read_bytes())
                            else:os.replace(name,dst);done.append((dst,b))
                        finally:Path(name).unlink(missing_ok=True)
                atomic_json(self.ledger,newstate)
            except Exception:
                for dst,b in reversed(done):
                    if b is None:dst.unlink(missing_ok=True)
                    else:shutil.copy2(b,dst)
                for d in sorted(set(created_dirs),key=lambda p:len(p.parts),reverse=True):
                    try:d.rmdir()
                    except OSError:pass
                raise
    def install(self,bundle,components=('vehicle','lua')):
        bundle=Path(bundle).resolve();m=read_json(bundle/'r9_manifest.json')
        if not m or m.get('version')!=1 or not re.fullmatch(r'WCU_[0-9a-f]{10}',m['slug']):raise ValueError('Not an R9 local export')
        if self.verify_originals(m['originals']):raise ValueError('Original vehicle changed since export. Regenerate using current vehicle.')
        state=self.load();key=self.identity(m['slug']);old=state['installations'].get(key,{'files':{}});owners=self._ownership(state,key)
        newfiles={c:dict(v) for c,v in old['files'].items()};changes=[]
        for c in components:
            if c not in ('vehicle','lua'):raise ValueError('Unknown component')
            oldfiles=old['files'].get(c,{});desired=m['files'].get(c,{})
            source_root=bundle/('OMSI2' if c=='vehicle' else 'OpenOMSI')
            if not desired:raise ValueError('Export is missing '+c+' component')
            for rel,h in desired.items():
                dst=safe_path(self.roots(c),rel);src=safe_path(source_root,rel)
                if not NAME.fullmatch(dst.name) or not src.is_file() or sha(src)!=h:raise ValueError('Unsafe or damaged generated file: '+rel)
                if c=='lua' and (not rel.startswith('plugins/') or dst.suffix.casefold()!='.lua'):raise ValueError('Invalid plugin file')
                if c=='vehicle' and not rel.startswith(('Vehicles/','Texture/')):raise ValueError('Invalid vehicle file')
                shared=owners.get(str(dst).casefold(),set());prior=oldfiles.get(rel)
                if dst.exists():
                    if not dst.is_file():raise ValueError('Destination conflict: '+str(dst))
                    actual=sha(dst)
                    if prior is None and not (actual==h and shared=={h}):raise ValueError('Refusing to overwrite unowned file: '+str(dst))
                    if prior is not None and actual!=prior:raise ValueError('Previously installed file was modified: '+str(dst))
                    if actual!=h:
                        if shared:raise ValueError('Shared asset conflict: '+str(dst))
                        changes.append((dst,src,actual))
                else:changes.append((dst,src,None))
            for rel,h in oldfiles.items():
                if rel in desired:continue
                dst=safe_path(self.roots(c),rel)
                if str(dst).casefold() in owners:continue
                if dst.exists():
                    if not dst.is_file() or sha(dst)!=h:raise ValueError('Modified obsolete file; not deleting: '+str(dst))
                    changes.append((dst,None,h))
            newfiles[c]=dict(desired)
        state['installations'][key]={'slug':m['slug'],'game':str(self.game),'op':str(self.op),'originals':m['originals'],'files':newfiles}
        self._apply(changes,state)
        return len(changes)
    def uninstall(self,slug,components=('vehicle','lua')):
        state=self.load();key=self.identity(slug);old=state['installations'].get(key)
        if not old:return 0
        owners=self._ownership(state,key);changes=[]
        for c in components:
            if c not in ('vehicle','lua'):raise ValueError('Unknown component')
            for rel,h in old['files'].get(c,{}).items():
                dst=safe_path(self.roots(c),rel)
                if not NAME.fullmatch(dst.name):raise ValueError('Unsafe manifest entry: '+rel)
                if str(dst).casefold() in owners:continue
                if dst.exists():
                    if not dst.is_file() or sha(dst)!=h:raise ValueError('Refusing to delete a changed file: '+str(dst))
                    changes.append((dst,None,h))
            old['files'].pop(c,None)
        if not old['files']:state['installations'].pop(key)
        self._apply(changes,state)
        # Remove only empty generated asset directories, never original vehicle dirs.
        for path,_,_ in changes:
            d=path.parent
            for _ in range(2):
                if d.name=='WCU_Shared' or d.parent.name=='WCU_Shared':
                    try:d.rmdir()
                    except OSError:break
                else:break
                d=d.parent
        return len(changes)
