"""Compile model.cfg animation chains into model-space axis/point operations.

Coordinates and signs follow the uploaded OpenOMSI src/anim.rs implementation:
origin commands multiply in file order, with negative rotation angles; each
anim rotates about or translates along origin-local +X. Mesh operations are
applied in file order, then animparent ancestors. Unsupported commands fail
closed instead of inferring semantic variable names.
"""
import math, re
import numpy as np


def _headers(text):
    pat=re.compile(r'(?m)^\s*\[([^\]\r\n]+)\][ \t]*\r?$')
    matches=list(pat.finditer(text))
    for i,m in enumerate(matches):
        lines=text[m.end():matches[i+1].start() if i+1<len(matches) else len(text)].splitlines()
        yield m.group(1).strip().casefold(), [x.strip() for x in lines if x.strip() and not x.lstrip().startswith(('//','#',';','---'))]


def _rotation(axis, degrees):
    a=math.radians(-degrees); c,s=math.cos(a),math.sin(a); R=np.eye(4)
    i,j=(axis+1)%3,(axis+2)%3
    R[i,i]=R[j,j]=c; R[i,j]=-s;R[j,i]=s
    return R


def _parse_anim(lines,pivot):
    origin=np.eye(4); cmd={}; i=0
    while i<len(lines):
        key=lines[i].casefold();i+=1
        if key=='origin_trans':
            t=np.eye(4);t[:3,3]=[float(x) for x in lines[i:i+3]];i+=3;origin=origin@t
        elif key in ('origin_rot_x','origin_rot_y','origin_rot_z'):
            origin=origin@_rotation('xyz'.index(key[-1]),float(lines[i]));i+=1
        elif key=='origin_from_mesh':
            if pivot is None:raise ValueError('Mesh pivot unavailable for origin_from_mesh')
            origin=origin@pivot
        elif key in ('anim_rot','anim_trans'):
            if 'kind' in cmd:raise ValueError('More than one animation in a [newanim] block')
            cmd.update(kind='rot' if key=='anim_rot' else 'trans',name=lines[i],scale=float(lines[i+1]));i+=2
        elif key in ('anim_offset','anim_delay','anim_maxspeed','anim_max_speed','maxspeed'):
            cmd[{'anim_offset':'offset','anim_delay':'delay','anim_maxspeed':'maxSpeed','anim_max_speed':'maxSpeed','maxspeed':'maxSpeed'}[key]]=float(lines[i]);i+=1
        elif key.startswith(('origin_','anim_')):
            raise ValueError('Unsupported animation command: '+key)
        elif 'kind' not in cmd:
            raise ValueError('Unrecognised animation command: '+key)
        # Plain trailing descriptive comments after a complete block are ignored.
    if not cmd or 'kind' not in cmd:raise ValueError('Animation block has no motion command')
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',cmd['name']):raise ValueError('Unsupported variable name '+cmd['name'])
    if not np.isfinite(origin).all() or not np.allclose(origin[:3,:3].T@origin[:3,:3],np.eye(3),atol=1e-4) or not np.allclose(origin[3],[0,0,0,1],atol=1e-4) or np.linalg.det(origin[:3,:3])<0:raise ValueError('Non-rigid mesh pivot')
    cmd.setdefault('offset',0.);cmd.setdefault('delay',0.);cmd.setdefault('maxSpeed',0.)
    if not all(math.isfinite(cmd[k]) for k in ('scale','offset','delay','maxSpeed')) or cmd['delay']<0 or cmd['maxSpeed']<0:raise ValueError('Invalid animation coefficient')
    cmd['axis']=origin[:3,0].tolist();cmd['origin']=origin[:3,3].tolist()
    return cmd


def model_animation(text,mesh,pivots=None):
    """Return a rigid model-space chain for a uniquely identified mesh filename."""
    norm=lambda s:s.replace('\\','/').casefold()
    defs=[]
    for tag,vals in _headers(text):
        if tag=='mesh' and vals:defs.append({'file':vals[0],'anim':[],'ident':None,'parent':None})
        elif defs and tag=='newanim':defs[-1]['anim'].append(vals)
        elif defs and tag=='mesh_ident' and vals:defs[-1]['ident']=vals[0].strip()
        elif defs and tag=='animparent' and vals:defs[-1]['parent']=vals[0].strip()
    selected=[i for i,d in enumerate(defs) if norm(d['file'])==norm(mesh)]
    if len(selected)!=1:raise ValueError('Select a unique moving mesh (duplicate mesh names are ambiguous).')
    def chain(i,visited):
        if i in visited:raise ValueError('Animation-parent cycle')
        d=defs[i]; pivot=None if pivots is None else pivots.get(norm(d['file']))
        out=[_parse_anim(block,pivot) for block in d['anim']]
        if d['parent']:
            matches=[j for j,x in enumerate(defs) if x['ident']==d['parent']]
            previous=[j for j in matches if j<i]
            if not matches:raise ValueError('Missing animation parent '+d['parent'])
            out+=chain(previous[-1] if previous else matches[-1],visited|{i})
        return out
    result=chain(selected[0],set())
    if not result:raise ValueError('This mesh has no movement animation. Select the moving ramp/deck, not the fixed frame.')
    return result


def transform(point,chain,values):
    """Reference implementation for tests and preview helpers (settled values)."""
    q=np.array(point,dtype=float)
    for a in chain:
        axis=np.array(a['axis']);v=values[a['name']]*a['scale']+a['offset'];o=np.array(a['origin'])
        if a['kind']=='trans':q=q+axis*v
        else:
            t=math.radians(-v);d=q-o;q=o+d*math.cos(t)+np.cross(axis,d)*math.sin(t)+axis*(axis@d)*(1-math.cos(t))
    return q


def suggested_edges(vertices,chain):
    """Suggest static hinge/tip centers from the first rotational joint and mesh extents.
    They are explicitly editable; a mesh's decorative thickness is not a floor detector.
    """
    a=next((x for x in chain if x['kind']=='rot'),None)
    if a is None:raise ValueError('Ramp has no hinge rotation; mark its two edges manually.')
    q=np.asarray(vertices,dtype=float);axis=np.array(a['axis']);o=np.array(a['origin']);d=q-o;t=d@axis
    radial=d-t[:,None]*axis;distance=np.linalg.norm(radial,axis=1);far=radial[distance>=np.quantile(distance,.90)]
    tip=np.mean(far,axis=0);c=o+axis*(float(t.min())+float(t.max()))/2
    if np.linalg.norm(tip)<.15:raise ValueError('Cannot infer a ramp tip; select a different ramp mesh or mark both points.')
    return c.tolist(),(c+tip).tolist(),max(.15,float(t.max()-t.min()))

def calibration_candidates(text, meshes, pivots, mode, doors=(), destination=None):
    """CFG-first discovery, then optional geometry. Approximate only simple hinged ramps."""
    norm=lambda s:s.replace(chr(92),'/').casefold()
    vertices={norm(m):v for m,v in meshes}
    defs={}; current=None
    for tag, vals in _headers(text):
        if tag=='mesh' and vals:
            current=vals[0];defs.setdefault(current,[])
        elif tag=='newanim' and current:defs[current].append(vals)
    out=[]
    for mesh, blocks in defs.items():
        chain=None; v=vertices.get(norm(mesh)); d=None
        try:
            chain=model_animation(text,mesh,pivots)
            v=np.asarray(v,dtype=float)
            if v.ndim!=2 or v.shape[0]<3 or not np.isfinite(v).all():raise ValueError('No usable vertices')
            center=(v.min(0)+v.max(0))/2
            _,_,basis=np.linalg.svd(v-center,full_matrices=False)
            d={'mesh':mesh,'chain':chain,'center':center.tolist(),'plane':[(center+basis[i]*.3).tolist() for i in (0,1)]}
            if mode=='ramp':
                inner,outer,width=suggested_edges(v,chain)
                d.update(inner=inner,outer=outer,width=width)
            out.append(d)
            if mode!='ramp' or (.25<=width<=3 and .25<=math.dist(inner,outer)<=4):continue
            # Unusual dimensions retain the exact candidate, plus a fallback.
        except (ValueError,IndexError,TypeError,np.linalg.LinAlgError):pass
        if mode!='ramp' or not doors or len(blocks)!=1:continue
        # A missing mesh pivot is deliberately not treated as an exact transform.
        # For each native door build a provisional single-hinge surface. Runtime
        # compares variable changes, then validates direction and deployment.
        try:
            raw=_parse_anim(blocks[0],np.eye(4))
            if raw['kind']!='rot' or abs(raw['scale'])<1e-6:continue
        except (ValueError,IndexError,TypeError):continue
        for door in doors:
            h=list(door['door']);side=1 if h[0]>=0 else -1
            if abs(h[0])<.3:continue
            tip=[h[0]-side*1.2,h[1],h[2]]
            a=dict(raw,axis=[0,-side,0],origin=h[:],maxSpeed=0.)
            rank=math.dist(h[:2],destination[:2]) if destination else 0.
            out.append(dict(mesh=mesh,chain=[a],estimated=True,center=[(h[0]+tip[0])/2,h[1],h[2]],inner=h,outer=tip,width=.82,doorRank=rank))
    return out
