from beta_locale import tr
from pathlib import Path
import re, shutil, hashlib, tempfile, json, math, sys, os
from copy import deepcopy

def literal(x):
 if isinstance(x,str):return json.dumps(x,ensure_ascii=False)
 if isinstance(x,bool):return str(x).lower()
 if isinstance(x,(int,float)):return str(x)
 if isinstance(x,list):return '{'+','.join(map(literal,x))+'}'
 return '{'+','.join('['+literal(k)+']='+literal(v) for k,v in x.items())+'}'

def insert_primary_lod(original, additions):
 # OpenOMSI loads the primary (first) LOD. Keep all original sections unchanged.
 tags=list(re.finditer(r'(?im)^\s*\[LOD\][ \t]*\r?$',original))
 i=tags[1].start() if len(tags)>1 else len(original)
 return original[:i].rstrip('\r\n')+'\n\n'+additions.strip('\r\n')+'\n\n'+original[i:]

def config_dialog(parent,root):
 import tkinter as tk
 from tkinter import filedialog, simpledialog, messagebox
 bus=filedialog.askopenfilename(parent=parent,initialdir=root/'Vehicles',filetypes=[('OMSI bus','*.bus')]);
 if not bus:return None
 bus=Path(bus);bus.relative_to(root/'Vehicles')
 from vehicle_editor import edit
 return edit(parent,root,bus,r9=True)

def normalize_r9(profile):
 profile=deepcopy(profile)
 if not profile.get('r9'):return profile
 bays=profile.get('bays') or [dict(board=profile['board'],alight=profile['alight'])]
 if not bays:raise ValueError('At least one wheelchair bay is required')
 for b in bays:
  for key in ('board','alight'):
   # Restraints are mouse-selected in R9; old R8 steps are migrated, not duplicated.
   b[key]=[s for s in b[key] if s['action'] not in ('secure','unlock')]
   if not any(s['action']=='move' for s in b[key]):raise ValueError('Each bay needs boarding and alighting movement')
  for key,endframe in (('board','body'),('alight','ground')):
   moves=[s for s in b[key] if s['action']=='move']
   if moves[-1]['frame']!=endframe:raise ValueError(f'Final {key} waypoint must use {endframe} frame')
   for s in b[key]:
    if s['action'] not in ('move','wait') or s['frame'] not in ('body','lift','ground') or s['condition'] not in ('none','door','ground','floor'):raise ValueError('Invalid route action, frame or condition')
    if len(s['xyz'])!=3 or not all(math.isfinite(float(v)) for v in [*s['xyz'],s['speed'],s['yaw']]) or s['speed']<=0:raise ValueError('Invalid route coordinates/speed')
   if profile.get('mode')=='lift' and not any(s['frame']=='lift' for s in moves):raise ValueError('Each lift route requires a lift waypoint')
 profile['bays']=bays;profile['board']=bays[0]['board'];profile['alight']=bays[0]['alight']
 return profile

def with_native_paths(bus,profile):
 from cabin_floor import load_graph
 profile=normalize_r9(profile)
 if profile.get('r9'):
  import prepare as a, beta_keys
  profile['hotkeys']=beta_keys.load(a.DATA)
 try:
  graph=load_graph(bus);profile['cabinDoors']=graph['doorRefs'];profile['cabinGraph']={k:v for k,v in graph.items() if k!='doorRefs'}
  if not any(i not in graph['doors'] and j not in graph['doors'] for i,j in graph['links']):
   profile.pop('cabinGraph');profile['cabinFloorWarning']='No internal path edges; manual cabin waypoints only.'
 except (OSError,ValueError,IndexError) as e:
  profile['cabinDoors']=[];profile.pop('cabinGraph',None);profile['cabinFloorWarning']=str(e)
 return profile

def update_lua(root,bus,profile,old_lua,out):
 root,bus,old_lua,out=map(Path,(root,bus,old_lua,out))
 slug='WCU_'+hashlib.sha256(str(bus.relative_to(root)).encode()).hexdigest()[:10]
 newbus=bus.with_name(bus.stem+'_'+slug+'.bus')
 if not newbus.is_file():raise ValueError('Existing WCU bus not found; use full export first.')
 if old_lua.stem.casefold()!=slug.casefold():raise ValueError('Selected Lua is not for this WCU bus: '+slug)
 text=old_lua.read_text(encoding='utf-8-sig');lines=text.splitlines()
 if len(lines)<3 or not lines[0].startswith('local PROFILE=') or not re.fullmatch(r'local POOL=\{[0-9{}, ]+\}',lines[1]):raise ValueError('Unrecognized generated Lua header')
 match=re.search(r'\["bus"\]\s*=\s*("(?:\\.|[^"\\])*")',lines[0]);styles=re.search(r'\["styles"\]\s*=\s*(\d+)',lines[0])
 if not match or not styles or json.loads(match.group(1)).casefold()!=newbus.relative_to(root).as_posix().casefold():raise ValueError('Existing Lua vehicle identity/styles mismatch')
 if profile.get('r9') and ('["r9"]=true' not in lines[0] or profile.get('bays') is None):raise ValueError('R9 requires full vehicle patch installation before Lua-only updates.')
 n=int(styles.group(1));ids=[int(x) for x in re.findall(r'\d+',lines[1])]
 if not ids or sorted(ids)!=list(range(1,n+1)):raise ValueError('Existing Lua style pool inconsistent')
 profile=with_native_paths(bus,dict(profile,bus=newbus.relative_to(root).as_posix().lower(),styles=n))
 if profile.get('r9'):
  vars_path=bus.parent/(slug+'_vars.txt');expected=2*len(profile['bays']);actual=sum(1 for line in vars_path.read_text(encoding='ascii').splitlines() if line=='WCU_click' or re.fullmatch(r'WCU_b\d+_click',line));
  if actual!=expected:raise ValueError('Wheelchair bay count changed; perform full update.')
 profile['calibrationSignature']=hashlib.sha256(json.dumps(profile.get('calibrationCandidates',[]),sort_keys=True).encode()).hexdigest()[:16]
 import prepare as a
 target=out/'OpenOMSI'/'plugins'/(slug+'.lua')
 if target.resolve()==old_lua.resolve():raise ValueError('Select a separate export folder')
 target.parent.mkdir(parents=True,exist_ok=True)
 target.write_text('local PROFILE='+literal(profile)+'\n'+lines[1]+'\n'+(a.BASE/'core.lua').read_text(encoding='utf-8'),encoding='utf-8')
 (out/'profile.json').write_text(json.dumps(profile,indent=2),encoding='utf-8')
 return target

def export(root,bus,profile,selected,adjustments,out):
 import prepare as a
 root=Path(root).resolve();bus=Path(bus).resolve();out=Path(out).resolve();vehicle=bus.parent;rel=vehicle.relative_to(root);text=a.readtext(bus); lines=text.splitlines()
 if profile.get('r9') and (out==root or root in out.parents):raise ValueError('Export must be outside the original game directory')
 def indices(tag):return [i for i,s in enumerate(lines) if s.strip().lower()==tag]
 mi=indices('[model]');vi=indices('[varnamelist]');
 if len(mi)!=1 or len(vi)!=1:raise ValueError('Expected one model and varnamelist section')
 model=a.resolve(vehicle,lines[mi[0]+1].strip());model.relative_to(vehicle);cfg=a.readtext(model)
 slug='WCU_'+hashlib.sha256(str(bus.relative_to(root)).encode()).hexdigest()[:10];newbus=bus.with_name(bus.stem+'_'+slug+'.bus');newmodel=model.with_name(model.stem+'_'+slug+'.cfg');var=vehicle/(slug+'_vars.txt');
 if re.search(r'_WCU_[0-9a-f]{10}$',bus.stem,re.I):raise ValueError('Select the original .bus, not an existing WCU clone')
 # Export to a separate folder; installed WCU files do not prevent regeneration.
 profile=dict(profile,bus=newbus.relative_to(root).as_posix().lower());
 profile=with_native_paths(bus,profile)
 r9=profile.get('r9',False);slots=2*len(profile['bays']) if r9 else 1
 from r9_mesh import split_wheels,prefix,model_block
 block=a.readtext(a.BASE/'mesh_template.cfg').replace('\r\n','\n')
 def meshblock(name,vis,slot=1,click=False,wheel=None):return model_block(block,name,vis,slot,click,wheel)
 folder=out/'OMSI2'/rel;md=out/'OMSI2'/model.parent.relative_to(root);tx=folder/'texture';md.mkdir(parents=True);tx.mkdir(parents=True,exist_ok=True)
 original_cfg=cfg;cfg=''
 if r9:
  shared=out/'OMSI2'/'Vehicles'/'WCU_Shared'/'model';shared.mkdir(parents=True,exist_ok=True)
  sharedtex=out/'OMSI2'/'Texture';sharedtex.mkdir(parents=True,exist_ok=True)
 def mesh_reference(path):return os.path.relpath(path,md).replace('/','\\') if r9 else path.name
 def shared_texture(src):
  data=src.read_bytes();name='WCU_'+hashlib.sha256(data).hexdigest()[:10]+'_texture'+src.suffix.lower();target=sharedtex/name
  if target.exists() and target.read_bytes()!=data:raise ValueError('Texture hash collision')
  if not target.exists():target.write_bytes(data)
  return name
 def shared_mesh(v,f,m,names):
  # Write once to compute a content identity, then reuse the local installed shared asset.
  provisional=shared/'_building.o3d';a.write_mesh(provisional,v,f,m,names);data=provisional.read_bytes();name='WCU_'+hashlib.sha256(data).hexdigest()[:10]+'_human.o3d';target=shared/name
  if target.exists() and target.read_bytes()!=data:raise ValueError('Model hash collision')
  if target.exists():provisional.unlink()
  else:provisional.rename(target)
  return mesh_reference(target)

 cv,cf,cm,_=a.parse(a.BASE/'chair.o3d');palette=slug+'_palette.bmp';shutil.copy2(a.BASE/'b65_palette_1.bmp',tx/palette)
 if r9:
  for part,(verts,faces) in zip(('frame','L','R'),split_wheels(cv,cf)):
   name=slug+'_chair_'+part+'.o3d';a.write_mesh(md/name,verts,faces,cm,[palette])
   for slot in range(1,slots+1):cfg+='\n'+meshblock(name,prefix(slot)+'visible',slot,True,part if part!='frame' else None)
 else:
  chairname=slug+'_chair.o3d';a.write_mesh(md/chairname,cv,cf,cm,[palette]);cfg+='\n'+meshblock(chairname,'WCU_visible')
 pool=[];skips=[];n=0
 for h in selected:
  if r9:
   h=Path(h).resolve();h.relative_to(a.resolve(root,'Humans/aXYZ').resolve())
   if h.suffix.casefold()!='.hum':raise ValueError('Only original local aXYZ HUM resources are accepted')
  hk=a.key(h,root);group=[]
  try:meshes,reps=a.load_human(h,root);meshes=a.adjust(meshes,adjustments.get(hk,[0]*6))
  except Exception as e:skips.append(hk+': '+str(e));continue
  for rep in reps:
   ms=a.variant(meshes,rep)
   if any(not t.is_file() for _,_,_,tt in ms for t in tt):skips.append(hk+': missing texture');continue
   n+=1;group.append(n)
   for i,(v,f,m,tt) in enumerate(ms):
    names=[]
    for t in tt:
     if r9:name=shared_texture(t)
     else:name=slug+'_'+hashlib.sha256(str(t).encode()).hexdigest()[:16]+t.suffix.lower();shutil.copy2(t,tx/name)
     names.append(name)
    if r9:name=shared_mesh(v,f,m,names)
    else:name=f'{slug}_{n}_{i}.o3d';a.write_mesh(md/name,v,f,m,names)
    for slot in range(1,slots+1):
     cfg+=meshblock(name,prefix(slot)+'style'+str(n),slot,r9)
     for t,texture in zip(tt,names):
      with a.Image.open(t) as im:
       if im.convert('RGBA').getchannel('A').getextrema()[0]<255:cfg+='\n[matl]\n'+texture+'\n0\n\n[matl_alpha]\n1\n\n'
  if group:pool.append(group)
 if not pool:raise ValueError('No convertible humans: '+str(skips))
 cfg=insert_primary_lod(original_cfg,cfg)
 profile['styles']=n;profile['calibrationSignature']=hashlib.sha256(json.dumps(profile.get('calibrationCandidates',[]),sort_keys=True).encode()).hexdigest()[:16];lines[mi[0]+1]=str(newmodel.relative_to(vehicle)).replace('/','\\');idx=vi[0];num=int(lines[idx+1].strip());lines[idx+1]=str(num+1);lines.insert(idx+2+num,var.name)
 if r9:
  script=slug+'_select.osc';si=indices('[script]')
  if len(si)>1:raise ValueError('Expected one script section')
  if si:
   idx=si[0];num=int(lines[idx+1].strip());lines[idx+1]=str(num+1);lines.insert(idx+2+num,script)
  else:lines.extend(['','[script]','1',script])
  (folder/script).write_text(''.join('{trigger:'+prefix(i)+'select}\n1 (S.L.'+prefix(i)+'click)\n{end}\n\n' for i in range(1,slots+1)),encoding='ascii')
 # Preserve original encoding where possible.
 def write_like(original,target,s):
  _,enc=a.decode_text(original.read_bytes())
  if enc=='utf-16' and original.read_bytes().startswith(b'\xfe\xff'):
   target.write_bytes(b'\xfe\xff'+s.replace('\r\n','\n').replace('\n','\r\n').encode('utf-16-be'));return
  target.write_bytes(s.replace('\r\n','\n').replace('\n','\r\n').encode(enc))
 # Mark the cloned model in the vehicle selection menu when friendlyname is present.
 for i in indices('[friendlyname]'):
  if i+2<len(lines):lines[i+2]+=' WCU'
 write_like(bus,folder/newbus.name,'\n'.join(lines)+'\n');write_like(model,md/newmodel.name,cfg);(folder/var.name).write_text('\n'.join(['WCU_probe']+[prefix(slot)+k for slot in range(1,slots+1) for k in (['visible','x','y','z','yaw','pitch','roll']+(['click','wheelL','wheelR'] if r9 else [])+['style'+str(i) for i in range(1,n+1)])])+'\n',encoding='ascii')
 plugin=out/'OpenOMSI/plugins';plugin.mkdir(parents=True);(plugin/(slug+'.lua')).write_text('local PROFILE='+literal(profile)+'\nlocal POOL='+literal(pool)+'\n'+(a.BASE/'core.lua').read_text(encoding='utf-8'),encoding='utf-8');(out/'profile.json').write_text(json.dumps(profile,indent=2),encoding='utf-8');(out/'conversion_report.txt').write_text(f'Variants: {n}\nCabin floor: {len(profile["cabinDoors"])} door references; {profile.get("cabinFloorWarning","native data loaded")}\nSkipped: '+ '\n'.join(skips),encoding='utf-8')
 if r9:
  import r9_install
  r9_install.describe_export(out,slug,root,bus,model)
  shutil.copy2(a.BASE/'NOTICE.txt',out/'NOTICE.txt')
 # No overwrite installer. Existing identical shared palette is allowed.
 if not r9:shutil.copy2(a.BASE/'Uninstall.py',out/'Uninstall.py');(out/'Uninstall.bat').write_text('@echo off\ncd /d "%~dp0"\npy -3 Uninstall.py\npause\n',encoding='ascii');(out/'Install.py').write_text((a.BASE/'Install.py').read_text(encoding='utf-8'),encoding='utf-8');(out/'Install.bat').write_text('@echo off\ncd /d "%~dp0"\npy -3 Install.py\npause\n',encoding='ascii')
 if r9:
  (out/'Install.py').unlink(missing_ok=True);(out/'Uninstall.py').unlink(missing_ok=True)
 if r9 and not getattr(sys,'frozen',False):
  # Build-time development exports can call the source entrypoint; end-user frozen builds never need Python.
  for name,flag in [('Install','--install'),('Uninstall','--uninstall')]:
   (out/(name+'.bat')).write_text('@echo off\ncd /d "%~dp0"\npy -3 "'+str(a.BASE/'prepare.py')+'" '+flag+' .\npause\n',encoding='utf-8')
 if getattr(sys,'frozen',False):
  shutil.copy2(sys.executable,out/'WheelchairStudio.exe')
  for name,flag in [('Install','--install'),('Uninstall','--uninstall')]:
   (out/(name+'.bat')).write_text('@echo off\ncd /d "%~dp0"\nWheelchairStudio.exe '+flag+' .\n',encoding='ascii')
 return n,skips
