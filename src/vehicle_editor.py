"""Local vehicle setup. Variable names are suggestions, not verified semantics."""
from beta_locale import tr
from pathlib import Path
import json, math, re
from copy import deepcopy

def candidates(bus):
 import prepare as a
 names=set()
 for tag,vals in a.sections(bus):
  if tag!='[varnamelist]' or not vals:continue
  try:n=int(vals[0])
  except ValueError:continue
  for name in vals[1:n+1]:
   p=a.resolve(bus.parent,name)
   if p.is_file():
    for line in a.readtext(p).splitlines():
     if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',line.strip()):names.add(line.strip())
 return sorted(names)

def edit(parent,root,bus,r9=False,initial=None):
 import tkinter as tk
 from tkinter import ttk,messagebox
 import prepare as a
 path=a.DATA/'vehicle_profiles.json';key=bus.relative_to(root).as_posix();stored={}
 try:stored=json.loads(path.read_text(encoding='utf-8'))
 except (OSError,ValueError):pass
 old=deepcopy(initial) if initial is not None else stored.get(key,{});names=candidates(bus);w=tk.Toplevel(parent);w.title(tr('Vehicle profile — '+bus.name));w.geometry('1200x850');result=[]
 left=ttk.Frame(w,padding=10);left.pack(side='left',fill='y');right=ttk.Frame(w,padding=10);right.pack(side='left',fill='both',expand=True)
 mode=tk.StringVar(value=old.get('mode','ramp'));ttk.Label(left,text=tr('Device type')).pack(anchor='w');ttk.Combobox(left,textvariable=mode,values=['ramp','lift'],state='readonly').pack(fill='x')
 auto_cal=tk.BooleanVar(value=old.get('calibrationRequired',True) if r9 else True); ttk.Checkbutton(left,text=tr('Calibrate device in game (recommended)'),variable=auto_cal,command=lambda:visibility()).pack(anchor='w'); geometry_widgets=[];advanced=tk.BooleanVar(value=any(old.get(k,{}).get("name") for k in ("door","ground","floor")));condition_widgets=[]; ttk.Checkbutton(left,text=tr("Optional safety interlocks"),variable=advanced,command=lambda:visibility()).pack(anchor="w")
 controls={}; groups={}
 for k,title,pattern in [('door','Door open','door|tuer'),('ground','Ramp deployed / lift at ground','ramp|rampe|lift|ada'),('floor','Lift at floor','lift|ada|floor'),('liftZ','Lift deck height (lift only)','lift|ada|height')]:
  group=ttk.Frame(left);groups[k]=group
  ttk.Label(group,text=tr(title)).pack(anchor='w',pady=(8,0));prior=old.get(k,{}) if k!='liftZ' else {'name':old.get(k,'')};v=tk.StringVar(value=prior.get('name',''));choices=sorted(names,key=lambda n:(not bool(re.search(pattern,n,re.I)),n.lower()));ttk.Combobox(group,textvariable=v,values=choices,width=36).pack(fill='x');row=ttk.Frame(group);row.pack(fill='x');val=tk.StringVar(value=str(prior.get('value',1)));tol=tk.StringVar(value=str(prior.get('tol',.01)));ttk.Label(row,text=tr('Ready')).pack(side='left');ttk.Entry(row,textvariable=val,width=8).pack(side='left');ttk.Label(row,text=tr('Tol.')).pack(side='left');ttk.Entry(row,textvariable=tol,width=8).pack(side='left');controls[k]=(v,val,tol)
 extra={}; extra_rows={}; lift_axes=dict(old.get('liftAxes',{})); lift_device=dict(old.get('liftDevice',{})); ramp_device=dict(old.get('rampGeometry',{}).get('device',{}))
 for k,label,default in [('yaw','Waiting heading',-90),('liftScale','Lift height scale',1),('liftOffset','Lift height offset',0)]:
  row=ttk.Frame(left);extra_rows[k]=row;ttk.Label(row,text=tr(label)).pack(side='left');v=tk.StringVar(value=str(old.get(k,default)));ttk.Entry(row,textvariable=v,width=10).pack(side='right');extra[k]=v
 def visibility(*_):
  for k,g in groups.items():
   g.pack_forget()
   if (k=='liftZ' and mode.get()=='lift' and advanced.get()) or (advanced.get() and k!='liftZ' and (k!='floor' or mode.get()=='lift')):g.pack(fill='x')
  for k,g in extra_rows.items():
   g.pack_forget()
   if k=='yaw' or (mode.get()=='lift' and advanced.get()):g.pack(fill='x',pady=3)
  for g in geometry_widgets:
   if mode.get()=='ramp' and not auto_cal.get():g.grid()
   else:g.grid_remove()
  for g in condition_widgets:
   if advanced.get():g.grid()
   else:g.grid_remove()
 mode.trace_add('write',visibility);visibility()
 auto_floor=tk.BooleanVar(value=old.get('autoFloor',True));ttk.Checkbutton(left,text=tr('Auto cabin floor Z (ignore body Z)'),variable=auto_floor).pack(anchor='w')
 ttk.Label(left,text=tr('Calibrate in game using your configured shortcuts:')+'\n'+', '.join(__import__('beta_keys').load(a.DATA)[k].replace('Digit','') for k in ('calibration_start','calibration_scan','calibration_cycle','calibration_confirm'))+'\n'+tr('Stowed → deploy → scan → cycle → confirm. Lift steps use the detected deck centre.'),wraplength=260).pack(pady=8)
 ttk.Label(right,text=tr('Independent boarding / alighting actions. X right, Y forward, Z up. Auto floor ignores body Z; Yaw is final heading.')).pack(anchor='w')
 import numpy as np
 ramp_inner=tk.StringVar(value=', '.join(map(str,old.get('rampGeometry',{}).get('inner',[1.2,0,.35]))));ramp_outer=tk.StringVar(value=', '.join(map(str,old.get('rampGeometry',{}).get('outer',[2.2,0,0]))));ramp_width=tk.StringVar(value=str(old.get('rampGeometry',{}).get('width',.85)));ramp_on=tk.BooleanVar(value=bool(old.get('rampGeometry')));pick=tk.StringVar(value='step')
 start=tk.StringVar(value=', '.join(map(str,old.get('start',[3,0,0]))));r=ttk.Frame(right);r.pack(fill='x');ttk.Label(r,text=tr('Waiting XYZ')).pack(side='left');ttk.Entry(r,textvariable=start).pack(side='left',fill='x',expand=True)
 geo=ttk.LabelFrame(left,text=tr('Preview placement / device geometry'));geo.pack(fill='x',pady=5)
 g=ttk.Checkbutton(geo,text=tr('Ramp surface tracking'),variable=ramp_on,command=lambda:draw());g.grid(row=0,column=0,columnspan=2,sticky='w');geometry_widgets.append(g)
 for i,(label,var) in enumerate([('Inner edge (static XYZ)',ramp_inner),('Outer edge (static XYZ)',ramp_outer),('Width (m)',ramp_width)]):
  g=ttk.Label(geo,text=tr(label));g.grid(row=i+1,column=0,sticky='w');geometry_widgets.append(g);g=ttk.Entry(geo,textvariable=var,width=22);g.grid(row=i+1,column=1,sticky='ew');geometry_widgets.append(g)
 for i,(label,value) in enumerate([('Edit step','step'),('Pick waiting','start'),('Pick inner edge','inner'),('Pick outer edge','outer')]):
  g=ttk.Radiobutton(geo,text=tr(label),variable=pick,value=value);g.grid(row=4+i//2,column=i%2,sticky='w');
  if i>=2:geometry_widgets.append(g)
 device_status=tk.StringVar(value='Ramp: '+ramp_device.get('mesh','not bound')+'\nLift: '+lift_device.get('mesh','not bound'));ttk.Label(left,textvariable=device_status,wraplength=260).pack(anchor='w',pady=4)
 def newstep():return dict(name='New waypoint',action='move',xyz=[0,0,0],yaw=0,speed=.4,frame='body',condition='none')
 board=deepcopy(old.get('board',[]));alight=deepcopy(old.get('alight',[]));
 if not board and old.get('points'):
  start.set(', '.join(map(str,old['points'][0])));board.extend(dict(newstep(),name=f'Imported point {i+1}',xyz=q) for i,q in enumerate(old['points'][1:]));
 routes={'board':board,'alight':alight,'autoFloor':auto_floor.get()};which=tk.StringVar(value='board');sel=[None];loading=[False]
 bay_list=deepcopy(old.get('bays') or [{'board':board,'alight':alight}]);bay_idx=[0]
 if r9:
  board=bay_list[0]['board'];alight=bay_list[0]['alight'];routes['board']=board;routes['alight']=alight
  bar=ttk.Frame(right);bar.pack(fill='x');ttk.Label(bar,text=tr('Wheelchair bay')).pack(side='left');bay_select=ttk.Combobox(bar,state='readonly',width=12,values=[f'Bay {i+1}' for i in range(len(bay_list))]);bay_select.current(0);bay_select.pack(side='left',padx=4)
  def show_bay(i):
   nonlocal board,alight
   bay_idx[0]=i;board=bay_list[i]['board'];alight=bay_list[i]['alight'];routes['board']=board;routes['alight']=alight
   bay_select.configure(values=[f'Bay {j+1}' for j in range(len(bay_list))]);bay_select.current(i);refresh()
  def choose_bay(_=None):
   i=bay_select.current()
   if not apply():bay_select.current(bay_idx[0]);return
   show_bay(i)
  bay_select.bind('<<ComboboxSelected>>',choose_bay)
  def add_bay(copy):
   if not apply():return
   bay_list.append(deepcopy(bay_list[bay_idx[0]]) if copy else {'board':[],'alight':[]});show_bay(len(bay_list)-1)
  def remove_bay():
   if len(bay_list)<=1:return messagebox.showerror(tr('Bay'),tr('At least one bay is required'),parent=w)
   if messagebox.askyesno(tr('Delete bay'),tr('Delete this bay and its two routes?'),parent=w):
    i=bay_idx[0];bay_list.pop(i);show_bay(min(i,len(bay_list)-1))
  ttk.Button(bar,text=tr('New bay'),command=lambda:add_bay(False)).pack(side='left');ttk.Button(bar,text=tr('Copy bay'),command=lambda:add_bay(True)).pack(side='left');ttk.Button(bar,text=tr('Delete bay'),command=remove_bay).pack(side='left')
  request_var=tk.StringVar(value=old.get('stopRequestVar',''));request_trigger=tk.StringVar(value=old.get('stopRequestTrigger',''))
  # Read known declarations, suggest conventional stop-request variable names but leave user in control.
  request_choices=sorted([n for n in names if re.search(r'haltewunsch|stop.?request|bell.?request|stop.?req',n,re.I)])
  req=ttk.Frame(left);req.pack(fill='x',pady=3);ttk.Label(req,text=tr('Optional native stop request variable')).pack(anchor='w');ttk.Combobox(req,textvariable=request_var,values=['']+request_choices,width=29).pack(fill='x');ttk.Label(req,text=tr('Or native request trigger')).pack(anchor='w');ttk.Entry(req,textvariable=request_trigger,width=29).pack(fill='x')
  ttk.Label(req,text=tr('Text reminders always work. Choose a verified vehicle binding for its bell/light.'),wraplength=250).pack(anchor='w')
 r=ttk.Frame(right);r.pack(fill='x');ttk.Radiobutton(r,text=tr('Boarding'),variable=which,value='board',command=lambda:refresh()).pack(side='left');ttk.Radiobutton(r,text=tr('Alighting'),variable=which,value='alight',command=lambda:refresh()).pack(side='left');ttk.Button(r,text=tr('Reverse copy boarding to alighting'),command=lambda:reverse()).pack(side='right')
 ls=tk.Listbox(right,height=5,exportselection=False);ls.pack(fill='x');r=ttk.Frame(right);r.pack(fill='x')
 for label,fn in [('Add',lambda:add()),('Duplicate',lambda:duplicate()),('Delete',lambda:delete()),('Up',lambda:shift(-1)),('Down',lambda:shift(1))]:ttk.Button(r,text=tr(label),command=fn).pack(side='left')
 fields={};r=ttk.Frame(right);r.pack(fill='x')
 for i,(k,label,choices) in enumerate([('name','Name',None),('action','Action',['move','wait'] if r9 else ['move','secure','unlock','wait']),('xyz','XYZ',None),('yaw','Yaw',None),('speed','m/s',None),('frame','Frame',['body','ground','lift']),('condition','Required',['none','door','ground','floor'])]):
  c=i%4*2;rr=i//4;lab=ttk.Label(r,text=tr(label));lab.grid(row=rr,column=c,sticky='w');v=tk.StringVar();fields[k]=v;widget=ttk.Combobox(r,textvariable=v,values=choices,state='readonly',width=10) if choices else ttk.Entry(r,textvariable=v,width=15);widget.grid(row=rr,column=c+1,sticky='ew');widget.bind('<Return>',lambda e:apply());widget.bind('<<ComboboxSelected>>',lambda e:apply())
  if k=='condition':condition_widgets.extend([lab,widget])
 visibility()
 ttk.Button(right,text=tr('Apply step values'),command=lambda:apply()).pack(anchor='e')
 view=tk.StringVar(value='top');r=ttk.Frame(right);r.pack(fill='x');ttk.Combobox(r,textvariable=view,values=['top','side','end','orbit'],state='readonly',width=8).pack(side='left');angle=tk.DoubleVar(value=30);ttk.Scale(r,from_=0,to=360,variable=angle,command=lambda _:draw()).pack(side='left',fill='x',expand=True);zoom=tk.DoubleVar(value=1);ttk.Scale(r,from_=.5,to=4,variable=zoom,command=lambda _:draw()).pack(side='left',fill='x',expand=True)
 meshlist=[];failed=[];pivots={};texture_cache={};render_mode=tk.StringVar(value='wireframe');image_ref=[None];raster_key=[None]
 ttk.Combobox(r,textvariable=render_mode,values=['textured','wireframe'],state='readonly',width=10).pack(side='left')
 try:
  cfg=a.resolve(bus.parent,a.first(a.sections(bus),'[model]')[0]);model_cfg=cfg;
  for tag,vals in a.sections(cfg):
   if tag!='[mesh]' or not vals:continue
   try:
    pathm=a.resolve(cfg.parent,vals[0]);v,f,m,_,pivot=a.parse(pathm,return_pivot=True);pivots[vals[0].replace('\\','/').casefold()]=pivot;xyz=v[:,[0,2,1]].copy();tex=[]
    for _,name in m:
     found=next((q for q in (a.resolve(pathm.parent,name),a.resolve(bus.parent,'Texture/'+name),a.resolve(root,'Texture/'+name)) if name and q.is_file()),None)
     if found not in texture_cache:
      try:texture_cache[found]=np.asarray(a.Image.open(found).convert('RGBA')) if found else np.full((1,1,4),255,np.uint8)
      except Exception:texture_cache[found]=np.full((1,1,4),255,np.uint8)
     tex.append(texture_cache[found])
    meshlist.append((vals[0],xyz,f[:,:3],v,f,m,tex))
   except Exception as e:failed.append(vals[0]+': '+str(e))
 except Exception as e:failed.append(str(e))
 chairv,chairf,_,_=a.parse(a.BASE/'chair.o3d');chairv=chairv[:,[0,2,1]];hidden=set();parts=tk.Listbox(right,height=4,selectmode='extended',exportselection=False);parts.pack(fill='x');part_ids=[]
 def show_parts(pattern=None):
  parts.delete(0,'end');part_ids[:]=[i for i,m in enumerate(meshlist) if not pattern or re.search(pattern,m[0],re.I)]
  for i in part_ids:
   parts.insert('end',meshlist[i][0]);parts.itemconfig('end',foreground='#aaaaaa' if i in hidden else '#222222')
 show_parts()
 def selected_parts():return [part_ids[i] for i in parts.curselection()]
 def toggle():
  selected=selected_parts()
  for i in selected:
   if i in hidden:hidden.remove(i)
   else:hidden.add(i)
  for row,i in enumerate(part_ids):parts.itemconfig(row,foreground='#aaaaaa' if i in hidden else '#222222')
  draw()
 def isolate():
  ids=selected_parts()
  if not ids:return
  hidden.clear();hidden.update(set(range(len(meshlist)))-set(ids));draw()
 def show_all():
  hidden.clear();show_parts();draw()
 def status():device_status.set(tr('Ramp: '+ramp_device.get('mesh','not bound')+'\nLift: '+lift_device.get('mesh','not bound')))
 def bind_device():
  try:
   from device_geometry import model_animation,suggested_edges
   ids=selected_parts()
   if len(ids)!=1:raise ValueError('Select exactly one moving ramp or platform mesh in the parts list.')
   mesh=meshlist[ids[0]];chain=model_animation(a.readtext(cfg),mesh[0],pivots)
   missing=[x['name'] for x in chain if x['name'] not in names]
   if missing and not messagebox.askyesno(tr('Verify binding'),tr('Variables not found in declaration scan: '+', '.join(sorted(set(missing)))+'\nThey must be readable in game. Continue?'),parent=w):return
   dev={'mesh':mesh[0],'chain':chain}
   if mode.get()=='lift':
    lift_device.clear();lift_device.update(dev);lift_axes.clear();controls['liftZ'][0].set('');extra['liftScale'].set('1');extra['liftOffset'].set('0')
    center=(mesh[1].min(0)+mesh[1].max(0))/2;lift_device['center']=center.tolist()
    messagebox.showinfo(tr('Lift bound'),tr('Animation variables, scale, axes and pivots read automatically. Set a move step to lift frame; use Place step at deck centre, or click the static deck surface to refine its location. No manual height number is needed.'),parent=w)
   else:
    ramp_device.clear();ramp_device.update(dev);ramp_on.set(True)
    try:
     inner,outer,width=suggested_edges(mesh[1],chain);ramp_inner.set(', '.join(f'{x:.4f}' for x in inner));ramp_outer.set(', '.join(f'{x:.4f}' for x in outer));ramp_width.set(f'{width:.4f}')
    except ValueError:pass
    messagebox.showinfo(tr('Ramp bound'),tr('Animation variables and pivots read automatically. Check the two purple edge points against the static ramp in top / side / end view. Adjust them if needed. The plugin transforms these edges using the live animation variables, not fixed step heights.'),parent=w)
   auto_cal.set(False);visibility();status();draw()
  except Exception as e:messagebox.showerror(tr('Device binding'),tr(str(e)),parent=w)
 def clear_binding():
  (lift_device if mode.get()=='lift' else ramp_device).clear();status();draw()
 def deck_center():
  if sel[0] is None or mode.get()!='lift' or not lift_device.get('center'):return
  if not apply():return
  pick.set('step');s=current()[sel[0]];s['frame']='lift';s['xyz']=list(lift_device['center']);s['action']='move';refresh(sel[0])
 row=ttk.Frame(right);row.pack(fill='x')
 for text,fn in [('Find likely device parts',lambda:show_parts(r'ramp|rampe|lift|ada|klapp|hub|rollstuhl|rolli|boarding|platform|deck')),('Show all parts',show_all),('Isolate selection',isolate),('Toggle selected vehicle parts',toggle)]:ttk.Button(row,text=tr(text),command=fn).pack(side='left')
 row=ttk.Frame(right);row.pack(fill='x')
 for text,fn in [('Bind selected device mesh',bind_device),('Clear device binding',clear_binding),('Place step at deck centre',deck_center)]:ttk.Button(row,text=tr(text),command=fn).pack(side='left')
 ttk.Label(right,text=tr(f'Static O3D preview: {len(meshlist)} loaded, {len(failed)} skipped. Missing textures use material color; animations are not evaluated. Click a view to place selected move step.'),wraplength=650).pack(anchor='w')
 cv=tk.Canvas(right,bg='#f5f5f5',height=210);cv.pack(fill='both',expand=True);projection=[None]
 def xyz(text):
  p=[float(x.strip()) for x in text.split(',')];assert len(p)==3 and all(map(math.isfinite,p)), 'XYZ needs three finite values';return p
 def current():return routes[which.get()]
 def refresh(index=0):
  ls.delete(0,'end');[ls.insert('end',f'{i+1}. {s["name"]} [{s["action"]}]') for i,s in enumerate(current())];sel[0]=None
  if current():index=min(max(index,0),len(current())-1);ls.selection_set(index);load(index)
  draw()
 def load(i):
  sel[0]=i;s=current()[i];loading[0]=True
  for k,v in fields.items():v.set(', '.join(map(str,s[k])) if k=='xyz' else str(s[k]))
  loading[0]=False
 def apply():
  if loading[0] or sel[0] is None:return True
  try:
   s={k:v.get() for k,v in fields.items()};s['xyz']=xyz(s['xyz']);s['yaw']=float(s['yaw']);s['speed']=float(s['speed']);assert math.isfinite(s['yaw']) and math.isfinite(s['speed']) and s['speed']>0 and s['name'].strip(),'Invalid heading, speed or name';assert s['frame']!='lift' or mode.get()=='lift','Lift frame requires lift mode';current()[sel[0]]=s;refresh(sel[0]);return True
  except Exception as e:messagebox.showerror(tr('Step'),tr(str(e)),parent=w);return False
 def add():
  if not apply():return
  i=len(current()) if sel[0] is None else sel[0]+1;current().insert(i,newstep());refresh(i)
 def duplicate():
  if sel[0] is not None and apply():i=sel[0]+1;current().insert(i,deepcopy(current()[i-1]));refresh(i)
 def delete():
  if sel[0] is not None:i=sel[0];current().pop(i);refresh(i)
 def shift(d):
  if sel[0] is None or not apply():return
  i=sel[0];j=i+d
  if 0<=j<len(current()):current()[i],current()[j]=current()[j],current()[i];refresh(j)
 def reverse():
  if not apply():return
  if alight and not messagebox.askyesno(tr('Replace'),tr('Replace current alighting steps?'),parent=w):return
  moves=[s for s in board if s['action']=='move'];new=[]
  if not r9 and any(s['action']=='secure' for s in board):new.append(dict(newstep(),name='Unlock',action='unlock',condition='none'))
  for s in reversed(moves[:-1]):new.append(dict(deepcopy(s),yaw=(s['yaw']+180)%360))
  new.append(dict(newstep(),name='Exit to waiting area',xyz=xyz(start.get())[:2]+[0],frame='ground'));alight[:]=new;which.set('alight');refresh()
 def draw(*_):
  cv.delete('all');W=max(cv.winfo_width(),200);H=max(cv.winfo_height(),180);typ=view.get();ax={'top':(0,1),'side':(1,2),'end':(0,2)}.get(typ);a0=math.radians(angle.get());basis=np.eye(3)[:,list(ax)] if ax else np.array([[math.cos(a0),-.35*math.sin(a0)],[-math.sin(a0),-.35*math.cos(a0)],[0,.94]])
  visible_meshes=[m for i,m in enumerate(meshlist) if i not in hidden];shown=[(m[1],m[2]) for m in visible_meshes];cloud=[v@basis for v,f in shown];pts=[s['xyz'] for s in current() if s['action']=='move'];
  try:pts=[xyz(start.get())]+pts
  except Exception:pass
  if mode.get()=='ramp' and ramp_on.get():
   try:pts+= [xyz(ramp_inner.get()),xyz(ramp_outer.get())]
   except Exception:pass
  if pts and not cloud:cloud.append(np.array(pts)@basis)
  if not cloud:return
  lo=np.min([v.min(0) for v in cloud],0);hi=np.max([v.max(0) for v in cloud],0);center=(lo+hi)/2;scale=min((W-24)/max(hi[0]-lo[0],.3),(H-24)/max(hi[1]-lo[1],.3))*zoom.get();projection[0]=(ax,center,scale,W,H)
  def project(v):return (v@basis-center)*[scale,-scale]+[W/2,H/2]
  total=sum(len(f) for v,f in shown);stride=max(1,math.ceil(total/9000))
  if render_mode.get()=='textured':
   from vehicle_render import raster
   from PIL import ImageTk
   key0=(tuple(sorted(hidden)),tuple(basis.ravel()),tuple(center),scale,W,H)
   if raster_key[0]!=key0:
    im=raster(visible_meshes,basis,center,scale,W,H);image_ref[0]=ImageTk.PhotoImage(im);raster_key[0]=key0
   cv.create_image(0,0,image=image_ref[0],anchor='nw')
  else:
   for v,f in shown:
    q=project(v)
    for tri in f[::stride]:
     a1,b,c=q[tri];cv.create_line(*a1,*b,*c,*a1,fill='#aab4bc')
  prev=None
  if mode.get()=='ramp' and ramp_on.get():
   try:
    a1,b1=project(np.array([xyz(ramp_inner.get()),xyz(ramp_outer.get())]));cv.create_line(*a1,*b1,fill='#9147b5',width=4);cv.create_oval(a1[0]-4,a1[1]-4,a1[0]+4,a1[1]+4,fill='#9147b5');cv.create_oval(b1[0]-4,b1[1]-4,b1[0]+4,b1[1]+4,fill='#9147b5');cv.create_text(*a1,text=tr('Inner'),anchor='se',fill='#9147b5');cv.create_text(*b1,text=tr('Outer'),anchor='nw',fill='#9147b5')
   except Exception:pass
  try:
   sx,sy=project(np.array(xyz(start.get())));cv.create_oval(sx-6,sy-6,sx+6,sy+6,fill='#3566b0');cv.create_text(sx+8,sy-8,text=tr('Start'),anchor='w',fill='#3566b0')
   if which.get()=='board':prev=(sx,sy)
  except Exception:pass
  for i,s in enumerate(current()):
   if s['action']!='move':continue
   x,y=project(np.array(s['xyz']));
   if prev:cv.create_line(*prev,x,y,fill='#087b65',width=2,arrow='last')
   prev=(x,y);color='#d35b19' if i==sel[0] else '#087b65';cv.create_oval(x-5,y-5,x+5,y+5,fill=color,outline='');cv.create_text(x+8,y-8,text=tr(str(i+1)),fill=color,anchor='w')
   if i==sel[0]:
    th=math.radians(s['yaw']);R=np.array([[math.cos(th),math.sin(th),0],[-math.sin(th),math.cos(th),0],[0,0,1]]);q=project(chairv@R.T+np.array(s['xyz']));
    for tri in chairf[::max(1,len(chairf)//700),:3]:
     a1,b,c=q[tri];cv.create_line(*a1,*b,*c,*a1,fill='#c65a24')
 def place(e):
  if not projection[0]:return
  ax,c,k,W,H=projection[0]
  if not ax:return
  if pick.get()!='step':
   var={'start':start,'inner':ramp_inner,'outer':ramp_outer}[pick.get()];q=xyz(var.get());q[ax[0]]=(e.x-W/2)/k+c[0];q[ax[1]]=-(e.y-H/2)/k+c[1];var.set(', '.join(f'{n:.4f}' for n in q));return
  if sel[0] is None:return
  s=current()[sel[0]]
  if s['action']!='move':return
  s['xyz'][ax[0]]=(e.x-W/2)/k+c[0];s['xyz'][ax[1]]=-(e.y-H/2)/k+c[1];refresh(sel[0])
 ls.bind('<<ListboxSelect>>',lambda e:(load(ls.curselection()[0]),draw()) if ls.curselection() else None);cv.bind('<Configure>',draw);cv.bind('<Button-1>',place);cv.bind('<B1-Motion>',place);view.trace_add('write',lambda *_:draw());render_mode.trace_add('write',lambda *_:draw());refresh()
 def mode_changed(*_):
  if mode.get()=='lift' and pick.get() in ('inner','outer'):pick.set('step')
  draw()
 mode.trace_add('write',mode_changed)
 for v in [start,ramp_inner,ramp_outer,ramp_width]:v.trace_add('write',lambda *_:draw())
 def accept():
  try:
   if not apply():return
   m=mode.get();cfg={'mode':m,'start':xyz(start.get()),'board':board,'alight':alight,'autoFloor':auto_floor.get()}
   allsteps=board+alight
   if r9:
    cfg['r9']=True;cfg['bays']=deepcopy(bay_list);cfg['stopRequestVar']=request_var.get().strip();cfg['stopRequestTrigger']=request_trigger.get().strip();cfg['humanPreset']=old.get('humanPreset','Default')
    if cfg['stopRequestVar'] and cfg['stopRequestVar'] not in names:raise ValueError('Stop request variable not found in original vehicle declarations')
    from universal import normalize_r9
    cfg=normalize_r9(cfg);allsteps=[s for b in cfg['bays'] for k in ('board','alight') for s in b[k]]
    cfg['board']=cfg['bays'][0]['board'];cfg['alight']=cfg['bays'][0]['alight']
   if not board or not alight or not all(any(s['action']=='move' for s in steps) for steps in [board,alight]):raise ValueError('Both routes need at least one move step')
   if m!='lift' and any(s['frame']=='lift' or (advanced.get() and s['condition']=='floor') for s in allsteps):raise ValueError('Lift steps require lift mode')
   for k in ['door','ground']+(['floor'] if m=='lift' else []):
    v,val,tol=controls[k];r={'name':v.get().strip(),'value':float(val.get()),'tol':float(tol.get())} if advanced.get() and v.get().strip() else {'name':'','value':1,'tol':.01}
    if r['tol']<0 or not all(math.isfinite(r[x]) for x in ['value','tol']):raise ValueError('Invalid '+k+' rule')
    cfg[k]=r
   if not auto_cal.get() and m=='ramp' and not ramp_on.get() and not messagebox.askyesno(tr('No ramp tracking'),tr('The current profile has NO ramp surface tracking. Bind the moving ramp mesh to enable it. Continue with legacy straight-line testing only?'),parent=w,default='no'):return
   if not auto_cal.get() and m=='ramp' and ramp_on.get():
    inner,outer=xyz(ramp_inner.get()),xyz(ramp_outer.get());width=float(ramp_width.get());assert math.isfinite(width) and width>0 and math.dist(inner,outer)>.15,'Invalid ramp geometry';cfg['rampGeometry']={'inner':inner,'outer':outer,'width':width};
    if ramp_device:cfg['rampGeometry']['device']=ramp_device
    elif math.hypot(inner[0]-outer[0],inner[1]-outer[1])<=.15:raise ValueError('Unbound ground-fit ramp requires horizontally separated inner and outer points')
    elif not messagebox.askyesno(tr('Approximate ramp'),tr('No animated mesh bound. Ground-fit mode estimates a ramp from the two points and ground height, not the actual moving mesh. Continue?'),parent=w):return
   cfg.setdefault('floor',{'name':'','value':1,'tol':.01});cfg['liftZ']=controls['liftZ'][0].get().strip() if m=='lift' else ''
   if not auto_cal.get() and m=='lift' and any(s['frame']=='lift' for s in board+alight) and not cfg['liftZ'] and not lift_device:raise ValueError('Bind the moving lift deck mesh first (or use advanced manual height binding).')
   for k,v in extra.items():
    cfg[k]=float(v.get()) if m=='lift' or k=='yaw' else (1 if k=='liftScale' else 0);assert math.isfinite(cfg[k])
   if not auto_cal.get() and m=='lift' and lift_device:cfg['liftDevice']=lift_device
   if m=='lift' and not any(s['frame']=='lift' for s in board+alight) and not messagebox.askyesno(tr('No lift waypoint'),tr('No lift-frame waypoint exists; the wheelchair will not follow the platform. Continue with legacy straight-line testing only?'),parent=w,default='no'):return
   if m=='lift' and lift_axes and cfg['liftZ']==lift_axes.get('z',{}).get('name') and cfg['liftScale']==lift_axes['z']['scale']:cfg['liftAxes']=lift_axes
   unknown=[n for n in [cfg['door']['name'],cfg['ground']['name'],cfg['floor']['name'],cfg['liftZ']] if n and n not in names]
   if unknown and not messagebox.askyesno(tr('Verify variables'),tr('Not found in declaration scan: '+', '.join(set(unknown))+'\nContinue only if verified in game.'),parent=w):return
   for step in allsteps:
    if not advanced.get() or not cfg.get(step['condition'],{}).get('name'):step['condition']='none'
   if auto_cal.get():
    from device_geometry import calibration_candidates
    from cabin_floor import load
    try: doors=load(bus)
    except (OSError,ValueError,IndexError): doors=[]
    dest=next((s['xyz'] for s in cfg['board'] if s['action']=='move' and s['frame']=='body'),cfg['start'])
    cfg['calibrationCandidates']=calibration_candidates(a.readtext(model_cfg),[(m[0],m[1]) for m in meshlist],pivots,m,doors,dest)
    if not cfg['calibrationCandidates']:raise ValueError('No supported animated device candidates in this model. Cannot calibrate.')
    cfg['calibrationRequired']=True
   cfg['bayYaw']=next((s['yaw'] for s in reversed(board) if s['action']=='move'),0)
   from r9_install import atomic_json
   stored[key]=cfg;atomic_json(path,stored);result.append((bus,cfg));w.destroy()
  except Exception as e:messagebox.showerror(tr('Profile'),tr(str(e)),parent=w)
 ttk.Button(right,text=tr('Save profile and continue export'),command=accept).pack(pady=8);w.transient(parent);w.grab_set();parent.wait_window(w);return result[0] if result else None
