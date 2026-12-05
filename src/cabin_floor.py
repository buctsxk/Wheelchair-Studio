"""Read OMSI native path points and door indices without extra dependencies."""
from pathlib import Path
import re, math

def read(p):
    b=Path(p).read_bytes()
    for enc in (('utf-16',) if b[:2] in (b'\xff\xfe',b'\xfe\xff') else ('utf-8-sig','cp1252','latin1')):
        try: return b.decode(enc)
        except UnicodeError: pass
    raise ValueError('Unknown encoding')

def sections(s):
    # OMSI tags occupy their own line. Description headings can be indented;
    # recognize them too, so their contents cannot leak into a real block.
    parts=re.split(r'(?m)^[ \t]*\[([^\]\r\n]+)\][ \t]*(?:\r)?$',s)
    for k,v in zip(parts[1::2],parts[2::2]):
        yield k.lower().strip(),[x.strip() for x in v.splitlines() if x.strip() and not x.strip().startswith(('//',';','---','#'))]

def resolve(base,rel):
    for name in rel.replace('\\','/').split('/'):
        if name in ('','.'): continue
        if name=='..': base=base.parent;continue
        p=base/name
        if not p.exists() and base.is_dir(): p=next((x for x in base.iterdir() if x.name.casefold()==name.casefold()),p)
        base=p
    return base

def numeric_block(v, kind, count, placeholders, path, integer=False):
    if not v: raise ValueError(f'{path}: empty [{kind}]')
    # Stock CFGs contain documentation with literal num/x/y/z tokens.
    # Skip only recognized templates, never reinterpret them as index 0.
    if v[0].split()[0].casefold() in placeholders: return None
    if len(v)<count: raise ValueError(f'{path}: incomplete [{kind}] {v!r}')
    result=[]
    for line in v[:count]:
        token=line.split()[0]
        try:
            n=int(token) if integer else float(token.replace(',','.'))
            if not math.isfinite(n): raise ValueError('nonfinite')
        except ValueError as e: raise ValueError(f'{path}: invalid [{kind}] value {line!r}') from e
        result.append(n)
    return result

def load_graph(bus):
    bus=Path(bus); tags=dict(sections(read(bus)))
    if 'paths' not in tags or 'passengercabin' not in tags: raise ValueError('Missing [paths] or [passengercabin] in '+str(bus))
    paths=resolve(bus.parent,tags['paths'][0]); cabin=resolve(bus.parent,tags['passengercabin'][0]); pts=[]; links=[]
    for k,v in sections(read(paths)):
        if k=='pathpnt':
            p=numeric_block(v,k,3,{'x'},paths)
            if p is not None: pts.append(p)
        elif k in ('pathlink','pathlink_oneway'):
            link=numeric_block(v,k,2,{'a','num','num1','nr1','pnt1','pathpoint1'},paths,True)
            if link is not None: links.append(link)
    doors=[]
    for k,v in sections(read(cabin)):
        if k in ('entry','exit'):
            d=numeric_block(v,k,1,{'num'},cabin,True)
            if d is not None: doors.append(d[0])
    doors=sorted(set(doors))
    if not pts or not doors or any(not 0<=i<len(pts) for i in doors): raise ValueError('Invalid or missing cabin door path indices')
    adj=[set() for _ in pts]
    for link in links:
        if len(link)!=2 or any(not 0<=i<len(pts) for i in link): raise ValueError('Invalid path link')
        i,j=link;adj[i].add(j);adj[j].add(i)
    refs=[dict(door=pts[i],index=i,neighbors=[pts[j] for j in sorted(adj[i]) if j not in doors]) for i in doors]
    # Walking direction restrictions need not apply to a wheelchair on a physical aisle.
    # Keep the original topology, including door links, but never invent graph edges.
    return dict(points=pts,links=[[i+1,j+1] for i,j in links],doors=[i+1 for i in doors],doorRefs=refs)

def load(bus):
    return load_graph(bus)['doorRefs']

