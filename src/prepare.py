from pathlib import Path
from beta_locale import tr
import os,re,struct,math,json,hashlib,shutil,sys
import numpy as np
from PIL import Image,ImageTk
if __name__=="__main__":sys.modules["prepare"]=sys.modules[__name__]
BASE=Path(__file__).resolve().parent
DATA=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'WheelchairStudio' if getattr(sys,"frozen",False) else BASE
if getattr(sys,"frozen",False):
 DATA.mkdir(parents=True,exist_ok=True)
 for name in ('human_alignment.json','vehicle_profiles.json'):
  old=Path(sys.executable).resolve().parent/name
  if old.is_file() and not (DATA/name).exists():shutil.copy2(old,DATA/name)

def decode_text(b):
 for enc in (['utf-16'] if b[:2] in (b'\xff\xfe',b'\xfe\xff') else ['utf-8-sig','cp1252','latin1']):
  try:return b.decode(enc),enc
  except UnicodeError:pass
 raise ValueError('text encoding')
def readtext(p):
 return decode_text(p.read_bytes())[0]
def sections(p):
 lines=readtext(p).splitlines(); out=[]
 for i,l in enumerate(lines):
  if re.fullmatch(r'\[[^\]]+\]',l.strip()) and l==l.strip():
   j=i+1; vals=[]
   while j<len(lines) and lines[j].strip() and not lines[j].strip().startswith(('[','//','---')):
    vals.append(lines[j].strip());j+=1
   out.append((l.strip().lower(),vals))
 return out

def resolve(base,relative):
 p=base
 for bit in str(relative).replace('\\','/').split('/'):
  if not bit or bit=='.':continue
  if bit=='..':p=p.parent;continue
  q=p/bit
  if not q.exists() and p.is_dir():q=next((x for x in p.iterdir() if x.name.casefold()==bit.casefold()),q)
  p=q
 return p

def first(s,k):return next(v for a,v in s if a==k and v)
def parse(p, return_pivot=False):
 b=p.read_bytes();ver=b[2];assert b[:2]==b'\x84\x19'; off=3;flag=0;key=None
 if ver>=3:flag=b[off];off+=1
 if ver>=4:key=struct.unpack_from('<I',b,off)[0];off+=4
 if ver not in (1,3,4,5,7):raise ValueError('unsupported O3D version')
 def get(fmt):
  nonlocal off
  v=struct.unpack_from('<'+fmt,b,off);off+=struct.calcsize('<'+fmt);return v[0] if len(v)==1 else v
 def string():
  nonlocal off
  n=get('B');v=b[off:off+n].decode('cp1252','replace');off+=n;return v
 v=f=None;mats=[];bones={};pivot=None; idx='I' if flag&1 else 'H'
 while off<len(b):
  tag=get('B')
  if tag==23:
   n=get('I' if ver>=3 else 'H');v=np.frombuffer(b,dtype='<f4',count=n*8,offset=off).copy().reshape(n,8);off+=n*32
   if key is not None and key!=0xffffffff:
    st=(key+ver-4+(0x17d if flag&2 else 0))%0xfde8; nn=n%0xfde8; prev=0
    for row in v:
     if key==0:st=0x130 if flag&2 else 0
     st=(st*nn+nn*prev)%8000;prev=int(abs(np.prod(np.modf(row[:3])[0]))*600)%256
     if st<1000:row[[0,1]]=row[[1,0]]
     elif st<3000:row[[0,2]]=row[[2,0]]
     elif st>7000:row[[1,2]]=row[[2,1]]
     for k,d in [(3,4),(4,6),(5,7)]:
      if st%d==0:row[k]*=-1
     if st<600:row[[4,5]]=row[[5,4]]
     elif st>4500:row[[3,4]]=row[[4,3]]
     elif st>6500:row[[3,5]]=row[[5,3]]
     if st%5==0:row[6]-=(st%100)**2/10000
     if st%3==0:row[7]-=(st%50)**2/2500
  elif tag==73:
   n=get('I' if ver>=3 else 'H');f=np.array([get(idx*3+'H') for _ in range(n)],dtype=np.int32)
  elif tag==38:
   for _ in range(get('H')):mats.append((get('11f'),string()))
  elif tag==121:
   raw=get('16f');swap=np.eye(4)[[0,2,1,3]];pivot=swap@np.array(raw,dtype=float).reshape((4,4),order='F')@swap
  elif tag==84:
   for _ in range(get('H')):
    name=string(); bones[name]=[get(idx+'f') for _ in range(get('H'))]
  else:raise ValueError(f'unknown O3D tag {tag:02x} at {off-1}')
 if v is None or f is None or not mats or not np.isfinite(v).all() or f[:,:3].max()>=len(v) or f[:,3].max()>=len(mats):raise ValueError('invalid mesh')
 return (v,f,mats,bones,pivot) if return_pivot else (v,f,mats,bones)

def rotation(a,b):
 a=a/np.linalg.norm(a);b=b/np.linalg.norm(b);c=np.clip(a@b,-1,1);cross=np.cross(a,b);s=np.linalg.norm(cross)
 if s<1e-8:
  if c>0:return np.eye(3)
  axis=np.cross(a,[1,0,0] if abs(a[0])<.9 else [0,1,0]);axis/=np.linalg.norm(axis);return 2*np.outer(axis,axis)-np.eye(3)
 x,y,z=cross/s;K=np.array([[0,-z,y],[z,0,-x],[-y,x,0]]);return np.eye(3)+K*s+K@K*(1-c)

def pose(v,bones,bindings,j,height):
 # Source O3D X/right Y/up Z/forward -> human cfg X/right Y/forward Z/up.
 p=v[:,:3][:,[0,2,1]].astype(float); normal=v[:,3:6][:,[0,2,1]].astype(float)
 shift=np.array([0,-j[1]-.095,.60-j[2]]); result=np.zeros_like(p);nr=np.zeros_like(normal);wtotal=np.zeros(len(v));T={}
 for i in (-10,-11,-12):T[i]=(np.zeros(3),shift,np.eye(3))
 for side,ids in [(1,(-3,-5,-7,-9,-14)),(-1,(-2,-4,-6,-8,-13))]:
  hip,knee,sh,el,hand=[np.array(j[k:k+3])*[side,1,1] for k in (0,3,8,11,16)]
  # Repair extreme/outlier joints from conservative body proportions.
  if abs(hip[0])>.24 or not .36*height<hip[2]<.66*height:hip=np.array([side*.10,0,.49*height])
  if abs(knee[0])>.28 or not .16*height<knee[2]<.37*height:knee=np.array([side*.12,0,.25*height])
  h2=np.array([side*.11,-.095,.60]); k2=np.array([side*.13,.28,.57]); ankle=np.array([knee[0],knee[1],max(.06,height*.045)]); a2=np.array([side*.13,.38,.19])
  s2=sh+shift; e2=np.array([side*.22,.025,s2[2]-.24]); hand2=np.array([side*.18,.27,e2[2]-.08])
  for id,a,b,c,d in [(ids[0],hip,knee,h2,k2),(ids[1],knee,ankle,k2,a2),(ids[2],sh,el,s2,e2),(ids[3],el,hand,e2,hand2)]:
   if np.linalg.norm(b-a)<.04:raise ValueError('invalid limb joints')
   R=rotation(b-a,d-c);T[id]=(a,c,R)
  T[ids[4]]=(hand,hand2,T[ids[3]][2])
 for name,weights in bones.items():
  id=bindings.get(name.casefold()); a,c,R=T.get(id,(np.zeros(3),shift,np.eye(3)))
  if not weights:continue
  i=np.array([q[0] for q in weights]);w=np.array([q[1] for q in weights]);good=(i>=0)&(i<len(v))&np.isfinite(w)&(w>0);i=i[good];w=w[good]
  np.add.at(result,i,((p[i]-a)@R.T+c)*w[:,None]);np.add.at(nr,i,(normal[i]@R.T)*w[:,None]);np.add.at(wtotal,i,w)
 if (wtotal>0).mean()<.70:raise ValueError('insufficient skin weights')
 mask=wtotal>0;result[mask]/=wtotal[mask,None];nr[mask]/=wtotal[mask,None];result[~mask]=p[~mask]+shift;nr[~mask]=normal[~mask]
 nr/=np.maximum(np.linalg.norm(nr,axis=1)[:,None],1e-8);out=v.copy();out[:,:3]=result[:,[0,2,1]];out[:,3:6]=nr[:,[0,2,1]];return out

def load_human(hum,root):
 sec=sections(hum);cfg=resolve(hum.parent,first(sec,'[model]')[0]); ss=sections(cfg);j=list(map(float,first(sec,'[links]')[:22]));height=float(first(sec,'[humangeom]')[1]);
 if len(j)!=22 or not .8<height<2.3:raise ValueError('invalid human joints/height')
 # Highest LOD only; all meshes before next LOD.
 blocks=[];started=False;cur=None
 for k,vals in ss:
  if k=='[lod]' and started:break
  if k=='[mesh]' and vals:started=True;cur=[vals[0],{}];blocks.append(cur)
  if k=='[setbone]' and cur and len(vals)>=2:cur[1][vals[0].casefold()]=int(vals[1])
 if not blocks:raise ValueError('no meshes')
 replacements=[{}]; ctc=next((v for k,v in ss if k=='[ctc]' and len(v)>=2),None); slots={v[0]:v[1] for k,v in ss if k=='[ctctexture]' and len(v)>=2}
 if ctc:
  folder=resolve(hum.parent,ctc[1]); schemes={}
  if not folder.is_dir():folder=resolve(hum.parent,hum.stem+'/texture')
  if folder.is_dir():
   for cti in folder.iterdir():
    if cti.suffix.lower()=='.cti':
     for k,v in sections(cti):
      if k=='[item]' and len(v)>=3 and v[1] in slots:schemes.setdefault(v[0],{})[slots[v[1]].lower()]=resolve(folder,v[2])
  replacements+=list(schemes.values())
 meshes=[]
 for file,bind in blocks:
  v,f,m,b=parse(resolve(cfg.parent,file));v=pose(v,b,bind,j,height)
  # Drop unused materials (many stock meshes have unnamed unused slots).
  used=sorted(set(f[:,3]));remap={old:new for new,old in enumerate(used)};f=f.copy();f[:,3]=[remap[x] for x in f[:,3]];m=[m[x] for x in used]
  textures=[]
  for _,name in m:
   pp=next((x for x in (resolve(hum.parent,'texture/'+name),resolve(hum.parent,hum.stem+'/texture/'+name),resolve(hum.parent,hum.stem+'/'+name),resolve(cfg.parent,name),resolve(root,'Texture/'+name)) if x.is_file()),None)
   if not name:pp=BASE/'white.png'
   if pp is None:raise ValueError('missing texture '+name)
   textures.append(pp)
  meshes.append((v,f,m,textures))
 return meshes,replacements

def variant(meshes,rep):return [(v,f,m,[rep.get(name.lower(),p) for (_,name),p in zip(m,tex)]) for v,f,m,tex in meshes]
def chair():
 v,f,m,_=parse(BASE/'chair.o3d');return [(v,f,m,[BASE/'b65_palette_1.bmp'])]
def write_mesh(path,v,f,m,names):
 if len(v)>65535 or len(f)>65535:raise ValueError('mesh exceeds v1 size')
 b=bytearray(b'\x84\x19\x01\x17'+struct.pack('<H',len(v))+v.astype('<f4').tobytes());b+=b'\x49'+struct.pack('<H',len(f))+f.astype('<u2').tobytes();b+=b'\x26'+struct.pack('<H',len(m))
 for (values,_),name in zip(m,names):a=name.encode('ascii');b+=struct.pack('<11f',*values)+bytes([len(a)])+a
 b+=b'\x79'+np.eye(4,dtype='<f4').tobytes();path.write_bytes(b)

def key(h,root):return h.relative_to(resolve(root,'Humans')).as_posix().lower()
def adjust(meshes,values):
 # O3D order X/right Y/up Z/forward. Rotate around seated pelvis.
 x,y,z,yaw,pitch,roll=values
 a,b,c=np.radians([yaw,pitch,roll]);ca,sa=np.cos(a),np.sin(a);cb,sb=np.cos(b),np.sin(b);cc,sc=np.cos(c),np.sin(c)
 R=np.array([[ca,0,sa],[0,1,0],[-sa,0,ca]])@np.array([[1,0,0],[0,cb,-sb],[0,sb,cb]])@np.array([[cc,-sc,0],[sc,cc,0],[0,0,1]])
 pivot=np.array([0,.60,-.095]);out=[]
 for v,f,m,tx in meshes:
  q=v.copy();q[:,:3]=(q[:,:3]-pivot)@R.T+pivot+[x,z,y];q[:,3:6]=q[:,3:6]@R.T;out.append((q,f,m,tx))
 return out

def render(meshes,angle=35,size=420,zoom=1.0):
 # Textured software rasterizer: perspective-free orbit, true triangle depth and original UV.
 a=math.radians(angle);e=math.radians(14);right=np.array([math.cos(a),0,-math.sin(a)]);toward=np.array([math.sin(a)*math.cos(e),math.sin(e),math.cos(a)*math.cos(e)]);up=np.cross(toward,right);center=np.array([0,.83,.02]);scale=size*.52*zoom;buf=np.full((size,size,3),238,np.uint8);depth=np.full((size,size),-np.inf)
 for v,f,m,tex in meshes:
  p=v[:,:3]-center;q=np.column_stack((p@right*scale+size/2,-p@up*scale+size/2,p@toward));imgs=[np.asarray(Image.open(t).convert('RGBA')) for t in tex]
  for i,j,k,mi in f:
   t=q[[i,j,k]];lo=np.maximum(np.floor(t[:,:2].min(0)).astype(int),0);hi=np.minimum(np.ceil(t[:,:2].max(0)).astype(int),size-1)
   if np.any(lo>hi):continue
   x,y=np.meshgrid(np.arange(lo[0],hi[0]+1)+.5,np.arange(lo[1],hi[1]+1)+.5);a1=t[1,:2]-t[0,:2];a2=t[2,:2]-t[0,:2];det=a1[0]*a2[1]-a1[1]*a2[0]
   if abs(det)<1e-9:continue
   X=x-t[0,0];Y=y-t[0,1];b=(X*a2[1]-Y*a2[0])/det;c=(a1[0]*Y-a1[1]*X)/det;aa=1-b-c;zz=aa*t[0,2]+b*t[1,2]+c*t[2,2]; sl=np.s_[lo[1]:hi[1]+1,lo[0]:hi[0]+1];mask=(aa>=0)&(b>=0)&(c>=0)&(zz>depth[sl]);
   if not mask.any():continue
   uv=v[[i,j,k],6:8];u=(aa[mask]*uv[0,0]+b[mask]*uv[1,0]+c[mask]*uv[2,0])%1;vv=(aa[mask]*uv[0,1]+b[mask]*uv[1,1]+c[mask]*uv[2,1])%1;im=imgs[mi];col=im[(vv*im.shape[0]).astype(int),(u*im.shape[1]).astype(int)];nn=np.mean(v[[i,j,k],3:6],0);light=.65+.35*abs(nn@np.array([.3,.8,.52]));valid=col[:,3]>96; mask[mask]=valid;buf[sl][mask]=(col[valid,:3]*light*np.array(m[mi][0][:3])).clip(0,255).astype('uint8');depth[sl][mask]=zz[mask]
 return Image.fromarray(buf)

def discover():
 home=Path.home();docs=home/'Documents'; roots=[docs/'OMSI 2',home/'OneDrive/Documents/OMSI 2'];steam=[]
 for env in ('PROGRAMFILES(X86)','PROGRAMFILES'):
  if os.environ.get(env):steam.append(Path(os.environ[env])/'Steam')
 if sys.platform=='win32':
  try:
   import winreg
   with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as k:steam.append(Path(winreg.QueryValueEx(k,'SteamPath')[0]))
  except OSError:pass
 for st in steam:
  roots.append(st/'steamapps/common/OMSI 2');vdf=st/'steamapps/libraryfolders.vdf'
  if vdf.is_file():
   for x in re.findall(r'"path"\s*"([^"\n]+)"',vdf.read_text(encoding='utf-8',errors='replace')):roots.append(Path(x.replace('\\\\','\\'))/'steamapps/common/OMSI 2')
 root=next((x for x in roots if (x/'Humans').is_dir() and (x/'Vehicles').is_dir()),None)
 candidates=[home/'.openomsi',docs/'openOMSI',DATA,DATA.parent]
 for parent in (docs,home/'Downloads',home/'Desktop',Path(os.environ.get('LOCALAPPDATA',str(home)))):
  if parent.is_dir():candidates.extend(x for x in parent.iterdir() if 'openomsi' in x.name.casefold() and x.is_dir())
 op=next((x for x in candidates if (x/'plugins').is_dir()),None)
 return str(root or ''),str(op or '')


def main():
 import tkinter as tk
 from tkinter import filedialog,messagebox,ttk
 w=tk.Tk();w.title(tr('Wheelchair Studio Beta 1.0 | aXYZ'));w.geometry('1060x780')
 gr,_=discover();root=tk.StringVar(value=gr);people=[];cache={};offsets={};enabled={};current=[None];pending=[None];image_ref=[None]
 config=DATA/'human_alignment.json'
 from r9_install import atomic_json,read_json
 import r9_studio, beta_keys
 DATA.mkdir(parents=True,exist_ok=True)
 if config.exists():
  try:
   data=json.loads(config.read_text(encoding='utf-8'));offsets.update(data.get('offsets',{}));enabled.update(data.get('enabled',{}))
  except Exception:pass
 active_profile=tk.StringVar(value=read_json(DATA/'active_passenger_profile.json',{}).get('name','Default'))
 if active_profile.get() not in r9_studio.list_presets(DATA):active_profile.set('Default')
 top=ttk.Frame(w);top.pack(fill='x',padx=8,pady=8);ttk.Entry(top,textvariable=root).pack(side='left',fill='x',expand=True)
 def browse():
  v=filedialog.askdirectory(title=tr('Select OMSI 2 root'));
  if v:root.set(v);scan()
 ttk.Button(top,text=tr('Browse OMSI 2'),command=browse).pack(side='left')
 body=ttk.Frame(w);body.pack(fill='both',expand=True,padx=8);left=ttk.Frame(body);left.pack(side='left',fill='y');ls=tk.Listbox(left,width=34,exportselection=False);ls.pack(fill='both',expand=True);right=ttk.Frame(body);right.pack(side='left',fill='both',expand=True,padx=8)
 picture=ttk.Label(right);picture.pack();status=tk.StringVar(value='Select a local human');ttk.Label(right,textvariable=status,wraplength=600).pack();controls=ttk.Frame(right);controls.pack(fill='x');values=[tk.DoubleVar(value=0) for _ in range(6)];angle=tk.DoubleVar(value=35);outfit=tk.IntVar(value=0);include=tk.BooleanVar(value=True);loading=[False]
 def labels():
  for i,(k,p) in enumerate(people):
   ls.delete(i);ls.insert(i,('[x] ' if enabled.get(k,True) else '[ ] ')+k)
  if current[0] in dict(people):ls.selection_set(next(i for i,(k,p) in enumerate(people) if k==current[0]))
 def bulk(flag):
  for k,p in people:enabled[k]=flag
  include.set(flag);labels();save()
 def save():
  atomic_json(config,{'offsets':offsets,'enabled':enabled})
 def changed(*_):
  if loading[0] or current[0] is None:return
  offsets[current[0]]=[float(v.get()) for v in values];enabled[current[0]]=include.get();labels();save();queue()
 def queue(*_):
  if pending[0] is not None:w.after_cancel(pending[0])
  pending[0]=w.after(180,preview)
 def preview():
  pending[0]=None;k=current[0]
  if not k:return
  try:
   if k not in cache:cache[k]=load_human(dict(people)[k],Path(root.get()))
   meshes,reps=cache[k];i=max(0,min(len(reps)-1,outfit.get()));models=adjust(variant(meshes,reps[i]),offsets.get(k,[0]*6));im=render(chair()+models,angle.get(),size=340);image_ref[0]=ImageTk.PhotoImage(im);picture.configure(image=image_ref[0]);status.set(tr(f'{k} | outfit {i+1}/{len(reps)} | preview uses converted mesh'));outspin.configure(to=len(reps)-1)
  except Exception as e:picture.configure(image='');status.set(tr(str(e)))
 def select(_=None):
  if not ls.curselection():return
  k=people[ls.curselection()[0]][0];current[0]=k;loading[0]=True
  for v,x in zip(values,offsets.get(k,[0]*6)):v.set(x)
  include.set(enabled.get(k,True));outfit.set(0);loading[0]=False;queue()
 def scan():
  people.clear();cache.clear();ls.delete(0,'end');current[0]=None;picture.configure(image='');r=Path(root.get());h=resolve(r,'Humans/aXYZ')
  if not h.is_dir():status.set(tr('Humans/aXYZ not found'));return
  people.extend(sorted((key(p,r),p) for p in h.rglob('*') if p.is_file() and p.suffix.lower()=='.hum'))
  for k,p in people:ls.insert('end',('[x] ' if enabled.get(k,True) else '[ ] ')+k)
  if people:ls.selection_set(0);select()
  else:status.set(tr('No .hum files found'))
 ls.bind('<<ListboxSelect>>',select);ttk.Button(top,text=tr('Scan aXYZ'),command=scan).pack(side='left');ttk.Checkbutton(left,text=tr('Include selected human'),variable=include,command=changed).pack()
 ttk.Button(left,text=tr('Select all'),command=lambda:bulk(True)).pack(fill='x');ttk.Button(left,text=tr('Deselect all'),command=lambda:bulk(False)).pack(fill='x')
 def toggle_person(e):
  i=ls.nearest(e.y)
  if 0<=i<len(people):
   k=people[i][0];enabled[k]=not enabled.get(k,True);current[0]=k;labels();select();save()
 ls.bind('<Double-Button-1>',toggle_person)
 for i,(label,v) in enumerate(zip(['Right + (m)','Forward + (m)','Up + (m)','Yaw (deg)','Pitch (deg)','Roll (deg)'],values)):
  ttk.Label(controls,text=tr(label)).grid(row=i,column=0,sticky='w');ttk.Scale(controls,from_=-.5 if i<3 else -45,to=.5 if i<3 else 45,variable=v,command=changed).grid(row=i,column=1,sticky='ew');sp=ttk.Spinbox(controls,from_=-2 if i<3 else -180,to=2 if i<3 else 180,increment=.005 if i<3 else 1,textvariable=v,width=12,command=changed);sp.grid(row=i,column=2);sp.bind('<Return>',changed);sp.bind('<FocusOut>',changed)
 controls.columnconfigure(1,weight=1);ttk.Label(controls,text=tr('Orbit')).grid(row=6,column=0);ttk.Scale(controls,from_=0,to=360,variable=angle,command=queue).grid(row=6,column=1,sticky='ew');ttk.Label(controls,text=tr('Outfit index')).grid(row=7,column=0);outspin=ttk.Spinbox(controls,from_=0,to=0,textvariable=outfit,command=queue,width=8);outspin.grid(row=7,column=2);outspin.bind('<Return>',queue)
 def reset():
  for v in values:v.set(0)
  changed()
 ttk.Button(controls,text=tr('Reset alignment'),command=reset).grid(row=8,column=0)
 def export():
  import universal
  changed()
  selected=[p for k,p in people if enabled.get(k,True)]
  if not selected:return messagebox.showerror(tr('Export'),tr('Select at least one human'))
  try:
   setup=universal.config_dialog(w,Path(root.get()))
   if not setup:return
   folder=filedialog.askdirectory(title=tr('Choose empty export folder (not game folder)'))
   if not folder:return
   out=Path(folder)
   if any(out.iterdir()):raise ValueError('Choose an empty folder')
   save();status.set(tr('Converting selected humans...'));w.update_idletasks();n,skip=universal.export(Path(root.get()),*setup,selected,offsets,out);shutil.copy2(config,out/'human_alignment.json');messagebox.showinfo(tr('Export'),tr(f'{n} variants exported; {len(skip)} skipped. Run Install.bat in export folder.' + ('\nWARNING: native cabin graph unavailable; manual cabin waypoints only.' if (out/'profile.json').is_file() and 'cabinGraph' not in json.loads((out/'profile.json').read_text(encoding='utf-8')) else '')))
  except Exception as e:messagebox.showerror(tr('Export failed'),tr(str(e)))
 def update_lua():
  import universal
  try:
   setup=universal.config_dialog(w,Path(root.get()))
   if not setup:return
   old=filedialog.askopenfilename(title=tr('Select existing WCU Lua'),filetypes=[('Lua','*.lua')]);
   if not old:return
   folder=filedialog.askdirectory(title=tr('Choose separate empty export folder'));
   if not folder:return
   out=Path(folder)
   if any(out.iterdir()):raise ValueError('Choose an empty folder')
   dest=universal.update_lua(Path(root.get()),*setup,old,out);messagebox.showinfo(tr('Lua-only update'),tr('Existing human assets preserved. Close game and copy this file over the installed Lua:\n'+str(dest)+('\nWARNING: native cabin graph unavailable; manual cabin waypoints only.' if (out/'profile.json').is_file() and 'cabinGraph' not in json.loads((out/'profile.json').read_text(encoding='utf-8')) else '')))
  except Exception as e:messagebox.showerror(tr('Update failed'),tr(str(e)))
 def profile_manager():
  from tkinter import simpledialog
  from copy import deepcopy
  w2=tk.Toplevel(w);w2.title(tr('Passenger Profile Manager'));w2.transient(w);w2.geometry('420x390');w2.grab_set()
  lb=tk.Listbox(w2,exportselection=False);lb.pack(fill='both',expand=True,padx=10,pady=8)
  def snapshot():return {'offsets':deepcopy(offsets),'enabled':deepcopy(enabled)}
  def mark(name):active_profile.set(name);atomic_json(DATA/'active_passenger_profile.json',{'name':name})
  def refresh(name=None):
   names=r9_studio.list_presets(DATA);lb.delete(0,'end')
   for n in names:lb.insert('end',n)
   name=name or active_profile.get();lb.selection_set(names.index(name) if name in names else 0)
  def selected():
   if not lb.curselection():raise ValueError(tr('Select a passenger profile'))
   return lb.get(lb.curselection()[0])
  def guard(fn):
   def f(*_):
    try:fn()
    except Exception as e:messagebox.showerror(tr('Passenger profile'),tr(str(e)),parent=w2)
   return f
  def ensure_default():
   if not (DATA/'human_presets'/'Default.json').is_file():r9_studio.save_preset(DATA,'Default',r9_studio.load_preset(DATA,'Default'))
  def load():
   name=selected();ensure_default();d=r9_studio.load_preset(DATA,name)
   if snapshot()!=r9_studio.load_preset(DATA,active_profile.get()) and not messagebox.askyesno(tr('Load selected'),tr('Replace current working edits with the saved profile?'),parent=w2):return
   offsets.clear();offsets.update(d.get('offsets',{}));enabled.clear();enabled.update(d.get('enabled',{}));save();mark(name);scan()
   if not resolve(Path(root.get()),'Humans/aXYZ').is_dir():messagebox.showwarning(tr('Passenger profile'),tr('Profile loaded. Select a valid OMSI root to preview humans.'),parent=w2)
   else:
    missing=(set(offsets)|set(enabled))-set(k for k,p in people)
    if missing:messagebox.showwarning(tr('Passenger profile'),tr(tr('Missing human files (settings retained):')+'\n'+'\n'.join(sorted(missing))),parent=w2)
   w2.destroy()
  def new_name(title,initial=''):
   name=simpledialog.askstring(tr(title),tr('Profile name:'),initialvalue=initial,parent=w2)
   if not name:return None
   name=name.strip()
   if any(n.casefold()==name.casefold() for n in r9_studio.list_presets(DATA)):raise ValueError(tr('Profile name already exists'))
   return name
  def save_as():
   name=new_name('Save as new')
   if name:ensure_default();r9_studio.save_preset(DATA,name,snapshot());mark(name);refresh(name)
  def update():
   name=selected()
   if messagebox.askyesno(tr('Update selected'),tr('Overwrite this saved profile with current working edits?'),parent=w2):r9_studio.save_preset(DATA,name,snapshot());mark(name);refresh(name)
  def duplicate():
   source=selected();name=new_name('Duplicate',source+' copy')
   if name:r9_studio.save_preset(DATA,name,r9_studio.load_preset(DATA,source));refresh(name)
  def rename():
   source=selected()
   if source=='Default':raise ValueError(tr('Default cannot be renamed or deleted'))
   name=new_name('Rename',source)
   if not name:return
   path=DATA/'vehicle_profiles.json';profiles=read_json(path,{})
   r9_studio.save_preset(DATA,name,r9_studio.load_preset(DATA,source))
   try:
    for v in profiles.values():
     if v.get('humanPreset')==source:v['humanPreset']=name
    atomic_json(path,profiles)
   except Exception:(DATA/'human_presets'/(name+'.json')).unlink();raise
   if active_profile.get()==source:mark(name)
   (DATA/'human_presets'/(source+'.json')).unlink();refresh(name)
  def delete():
   source=selected()
   if source=='Default':raise ValueError(tr('Default cannot be renamed or deleted'))
   if any(v.get('humanPreset')==source for v in read_json(DATA/'vehicle_profiles.json',{}).values()):raise ValueError(tr('Profile is assigned to a vehicle. Change that assignment first.'))
   if messagebox.askyesno(tr('Delete'),tr('Delete selected saved passenger profile?'),parent=w2):
    (DATA/'human_presets'/(source+'.json')).unlink()
    if active_profile.get()==source:
     d=r9_studio.load_preset(DATA,'Default');offsets.clear();offsets.update(d.get('offsets',{}));enabled.clear();enabled.update(d.get('enabled',{}));save();mark('Default');scan()
    refresh()
  actions=[('Load selected',load),('Save as new',save_as),('Update selected',update),('Rename',rename),('Duplicate',duplicate),('Delete',delete)]
  bar=ttk.Frame(w2);bar.pack(fill='x',padx=10,pady=6)
  for i,(label,fn) in enumerate(actions):ttk.Button(bar,text=tr(label),command=guard(fn)).grid(row=i//2,column=i%2,sticky='ew',padx=3,pady=3)
  for i in range(2):bar.columnconfigure(i,weight=1)
  lb.bind('<Double-Button-1>',guard(load));refresh();w.wait_window(w2)
 def import_humans():
  f=filedialog.askopenfilename(parent=w,title=tr('Import prior human_alignment.json'),filetypes=[('JSON','*.json')])
  if not f:return
  try:
   d=read_json(f);offsets.clear();offsets.update(d.get('offsets',{}));enabled.clear();enabled.update(d.get('enabled',{}));save();scan()
  except Exception as e:messagebox.showerror(tr('Import'),tr(str(e)),parent=w)
 def manage():
  try:r9_studio.open_manager(w,Path(root.get()),save)
  except Exception as e:messagebox.showerror(tr('Vehicle manager'),tr(str(e)),parent=w)
 ttk.Button(left,text=tr('Vehicle library / Install manager'),command=manage).pack(fill='x',pady=4)
 ttk.Label(left,text=tr('Current working profile:')).pack(anchor='w')
 ttk.Label(left,textvariable=active_profile).pack(anchor='w')
 ttk.Button(left,text=tr('Passenger Profile Manager'),command=profile_manager).pack(fill='x')
 ttk.Button(left,text=tr('Custom keyboard shortcuts'),command=lambda:beta_keys.configure(w,DATA)).pack(fill='x')
 ttk.Button(left,text=tr('Import old human settings'),command=import_humans).pack(fill='x')
 ttk.Button(left,text=tr('Export universal test package'),command=export).pack(fill='x',pady=8)
 ttk.Button(left,text=tr('Update existing Lua only'),command=update_lua).pack(fill='x',pady=4)
 ttk.Label(left,text=tr('Ramp / Lift • original bus untouched'),wraplength=240).pack()
 if gr:scan()
 w.mainloop()
def entrypoint():
 if len(sys.argv)>1 and sys.argv[1] in ('--install','--uninstall'):
  bundle=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else Path(sys.executable).resolve().parent if getattr(sys,"frozen",False) else DATA
  if (bundle/'r9_manifest.json').is_file():
   import r9_studio
   r9_studio.install_dialog(bundle,sys.argv[1]=='--uninstall')
  else:
   import tkinter as tk
   from tkinter import messagebox
   w=tk.Tk();w.withdraw();messagebox.showerror(tr('R9 installer'),tr('Missing R9 manifest. Re-export this vehicle; legacy files are not owned by the R9 installer.'));w.destroy()
 else:main()

if __name__=='__main__':entrypoint()
