"""Persistent R9 vehicle library and installation manager; Tk, offline, no runtime Python install."""
from beta_locale import tr
from pathlib import Path
import hashlib, json, os, re, shutil, tempfile
from copy import deepcopy
from r9_install import Installer, read_json, atomic_json

def slug_for(root,bus):
    return 'WCU_'+hashlib.sha256(str(Path(bus).resolve().relative_to(Path(root).resolve())).encode()).hexdigest()[:10]

def choose_original(root,key):
    from r9_install import safe_path
    path=safe_path(root,key)
    if not path.is_file() or path.suffix.casefold()!='.bus' or not key.startswith('Vehicles/') or re.search(r'_WCU_[0-9a-f]{10}$',path.stem,re.I):raise ValueError('Choose an existing original BUS file')
    return path

def read_people(root,preset):
    import prepare as a
    folder=a.resolve(root,'Humans/aXYZ')
    if not folder.is_dir():raise ValueError('Original Humans/aXYZ folder not found')
    people=sorted(p for p in folder.rglob('*') if p.is_file() and p.suffix.casefold()=='.hum')
    people=[p for p in people if preset.get('enabled',{}).get(a.key(p,root),True)]
    if not people:raise ValueError('Select at least one aXYZ human in the passenger profile')
    return people,preset.get('offsets',{})

def save_preset(data,name,preset):
    if not isinstance(name,str) or not 1<=len(name)<=60 or name!=name.strip() or name.endswith('.') or any(c in name for c in '<>:\"/\\|?*') or any(ord(c)<32 for c in name) or name in ('.','..') or re.fullmatch(r'(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?',name,re.I):raise ValueError('Use a short name without path characters')
    atomic_json(Path(data)/'human_presets'/(name+'.json'),preset)

def list_presets(data):
    return ['Default']+[p.stem for p in sorted((Path(data)/'human_presets').glob('*.json')) if p.stem!='Default']

def load_preset(data,name):
    if name=='Default':return read_json(Path(data)/'human_presets'/'Default.json',read_json(Path(data)/'human_alignment.json',{'offsets':{},'enabled':{}}))
    if name not in list_presets(data):raise ValueError('Unknown passenger profile')
    return read_json(Path(data)/'human_presets'/(name+'.json'))

def calibration_status(op,slug):
    p=Path(op)/'plugins'/(slug+'.data')/'storage.json'
    try:
        d=read_json(p,{})
        if isinstance(d,dict) and isinstance(d.get('device_calibration'),dict):return 'Saved'
    except (OSError,ValueError):return 'Invalid — calibrate in game'
    return 'Not saved / first calibration'

def build_export(data,root,bus,profile,preset,replace=True):
    import universal as u
    profile=dict(profile,r9=True)
    selected,adjust=read_people(root,preset)
    slug=slug_for(root,bus);base=Path(data)/'exports';base.mkdir(parents=True,exist_ok=True)
    dest=base/slug
    with tempfile.TemporaryDirectory(prefix='building_',dir=base) as tmp:
        stage=Path(tmp)/slug;stage.mkdir();n,skips=u.export(root,bus,profile,selected,adjust,stage)
        # Only replace a prior fully generated cache after successful export.
        previous=Path(tmp)/'previous'
        if dest.exists():
            if not (dest/'r9_manifest.json').is_file():raise ValueError('Refusing to replace unknown export folder')
            dest.rename(previous)
        try:stage.rename(dest)
        except Exception:
            if previous.exists():previous.rename(dest)
            raise
    return dest,n,skips

def install_dialog(bundle,uninstall=False):
    import tkinter as tk
    from tkinter import filedialog,messagebox
    import prepare as a
    w=tk.Tk();w.withdraw()
    try:
        game,op=a.discover()
        game=filedialog.askdirectory(parent=w,title=tr('Select OMSI 2 root'),initialdir=game or None)
        if not game:return
        op=filedialog.askdirectory(parent=w,title=tr('Select OpenOMSI root'),initialdir=op or None)
        if not op:return
        if not messagebox.askyesno(tr('Local use notice'), tr((a.BASE/'NOTICE.txt').read_text(encoding='utf-8')+'\n\nClose OMSI/OpenOMSI before proceeding. Continue?'),parent=w):return
        i=Installer(a.DATA,game,op);m=read_json(Path(bundle)/'r9_manifest.json')
        n=i.uninstall(m['slug']) if uninstall else i.install(bundle)
        messagebox.showinfo(tr('Done'),tr(f'{n} generated files changed. Original files were not written.'),parent=w)
    except Exception as e:messagebox.showerror(tr('Operation failed'),tr(str(e)),parent=w)
    finally:w.destroy()

def open_manager(parent,root,save_current):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox,simpledialog
    import prepare as a, vehicle_editor, universal
    root=Path(root).resolve();data=a.DATA
    path=data/'vehicle_profiles.json';config=data/'studio_settings.json';cfg=read_json(config,{})
    if not (root/'Vehicles').is_dir():messagebox.showerror(tr('Vehicles'),tr('Select OMSI 2 root first'),parent=parent);return
    save_current()
    w=tk.Toplevel(parent);w.title(tr('Beta 1.0 — Vehicle library & installation'));w.geometry('980x680');w.transient(parent)
    current=tk.StringVar();op=tk.StringVar(value=cfg.get('openomsi',a.discover()[1]));preset=tk.StringVar(value='Default');status=tk.StringVar(value='Select a saved vehicle, or add an original BUS file.');profiles={};keys=[]
    top=ttk.Frame(w,padding=8);top.pack(fill='x');ttk.Label(top,text=tr('OpenOMSI root')).pack(side='left');ttk.Entry(top,textvariable=op).pack(side='left',fill='x',expand=True)
    def browse_op():
        p=filedialog.askdirectory(parent=w,title=tr('OpenOMSI root'));
        if p:op.set(p);cfg['openomsi']=p;atomic_json(config,cfg);refresh()
    ttk.Button(top,text=tr('Browse'),command=browse_op).pack(side='left')
    frame=ttk.Frame(w,padding=8);frame.pack(fill='both',expand=True);ls=tk.Listbox(frame,exportselection=False,width=55);ls.pack(side='left',fill='both',expand=True);side=ttk.Frame(frame);side.pack(side='left',fill='y',padx=10)
    ttk.Label(side,text=tr('Passenger profile')).pack(anchor='w');pc=ttk.Combobox(side,textvariable=preset,values=list_presets(data),state='readonly',width=32);pc.pack(fill='x')
    def read():return read_json(path,{})
    def selected():
        if not ls.curselection():raise ValueError('Select a vehicle profile')
        k=keys[ls.curselection()[0]];return k,profiles[k],choose_original(root,k)
    def installer():return Installer(data,root,op.get())
    def refresh(key=None):
        nonlocal profiles,keys
        profiles=read();keys=sorted(profiles);ls.delete(0,'end')
        for k in keys:
            name=k;flags=[]
            try:
                bus=choose_original(root,k);slug=slug_for(root,bus);rec=installer().status(slug);flags=[c for c,v in rec.get('files',{}).items() if v]
                name=bus.parent.name+' / '+bus.name+'  ['+('+'.join(flags) or 'not installed')+']'
            except Exception:pass
            ls.insert('end',name)
        pc.configure(values=list_presets(data))
        if key in keys:ls.selection_set(keys.index(key))
        elif keys:ls.selection_set(0)
        detail()
    def detail(_=None):
        try:
            k,p,bus=selected();slug=slug_for(root,bus);rec=installer().status(slug) if op.get() else {};stored=calibration_status(op.get(),slug) if op.get() else 'Choose OpenOMSI root';preset.set(p.get('humanPreset','Default') if p.get('humanPreset','Default') in list_presets(data) else 'Default');status.set(tr(f'{k}\nWheelchair bays: {len(p.get("bays",[])) or 1}\nCalibration: {stored}\nInstalled: {", ".join(rec.get("files",{})) or "none"}'))
        except Exception as e:status.set(tr(str(e)))
    ls.bind('<<ListboxSelect>>',detail)
    def protected(fn):
        def run():
            try:fn()
            except Exception as e:messagebox.showerror(tr('Beta 1.0'),tr(str(e)),parent=w)
        return run
    def add(copy=False):
        initial=selected()[1] if copy else None
        name=filedialog.askopenfilename(parent=w,title=tr('Select original bus'),initialdir=root/'Vehicles',filetypes=[('OMSI bus','*.bus')])
        if not name:return
        key=Path(name).resolve().relative_to(root).as_posix();bus=choose_original(root,key)
        if key in profiles and copy:raise ValueError('Destination already has a profile; edit it instead')
        r=vehicle_editor.edit(w,root,bus,r9=True,initial=initial)
        if r:refresh(key)
    def edit():
        k,p,bus=selected();r=vehicle_editor.edit(w,root,bus,r9=True)
        if r:refresh(k)
    def bind_preset(_=None):
        k,p,bus=selected();p['humanPreset']=preset.get();atomic_json(path,profiles);detail()
    pc.bind('<<ComboboxSelected>>',lambda e:protected(bind_preset)())
    def generate(components=None,lua_only=False):
        k,p,bus=selected();p['humanPreset']=preset.get();p['r9']=True;p=universal.normalize_r9(p);profiles[k]=p;atomic_json(path,profiles)
        if not messagebox.askyesno(tr('Local use / copyright'), tr((a.BASE/'NOTICE.txt').read_text(encoding='utf-8')+'\n\nClose the game before installation. Continue?'),parent=w):return
        cfg['openomsi']=op.get();atomic_json(config,cfg);i=installer() if components else None
        if lua_only:
            # Reuse installed model/POOL and change only the generated Lua. Count changes require full build.
            slug=slug_for(root,bus);old=Path(op.get())/'plugins'/(slug+'.lua');dest=data/'exports'/slug
            if not old.is_file():old=dest/'OpenOMSI'/'plugins'/(slug+'.lua')
            if not dest.is_dir():raise ValueError('Generate and install the full patch first')
            from r9_install import sha
            with tempfile.TemporaryDirectory(prefix='wcu_lua_',dir=data) as td:
                target=universal.update_lua(root,bus,p,old,Path(td));rel='plugins/'+target.name; (Path(td)/'OpenOMSI'/rel).parent.mkdir(parents=True,exist_ok=True)
                manifest=read_json(dest/'r9_manifest.json');m=deepcopy(manifest);m['files']['lua']={rel:sha(target)};atomic_json(Path(td)/'r9_manifest.json',m)
                i.install(Path(td),('lua',));shutil.copy2(target,dest/'OpenOMSI'/rel);atomic_json(dest/'r9_manifest.json',m);shutil.copy2(Path(td)/'profile.json',dest/'profile.json')
            n,skips=0,[]
        else:
            status.set(tr('Generating local assets and Lua...'));w.update_idletasks();dest,n,skips=build_export(data,root,bus,p,load_preset(data,preset.get()))
            if i:i.install(dest,components)
        refresh(k);messagebox.showinfo(tr('Beta 1.0'),tr(('Installed/updated.' if i else 'Generated.')+'\n'+str(dest)+f'\nVariants: {n}; skipped: {len(skips)}. Do not redistribute generated game assets.'),parent=w)
    def uninstall(components):
        k,p,bus=selected()
        if messagebox.askyesno(tr('Remove generated files'),tr('Close game first. Remove only recorded unchanged generated files? Profiles and calibration are retained.'),parent=w):
            n=installer().uninstall(slug_for(root,bus),components);refresh(k);messagebox.showinfo(tr('Uninstall'),tr(f'Removed {n} generated files. Configurations kept.'),parent=w)
    def remove():
        k,p,bus=selected();slug=slug_for(root,bus)
        if installer().status(slug):raise ValueError('Uninstall this vehicle first')
        if messagebox.askyesno(tr('Delete profile'),tr('Delete saved path profile? This does not delete game files or calibration.'),parent=w):profiles.pop(k);atomic_json(path,profiles);refresh()
    def share():
        k,p,bus=selected();name=filedialog.asksaveasfilename(parent=w,defaultextension='.json',filetypes=[('Compatibility JSON','*.json')])
        if name:
            # Only parameters, never generated geometry, texture, code or private absolute paths.
            allowed=('mode','start','board','alight','bays','autoFloor','door','ground','floor','liftZ','liftScale','liftOffset','yaw','bayYaw','calibrationRequired','stopRequestVar','stopRequestTrigger')
            clean={x:p[x] for x in allowed if x in p};clean['calibrationRequired']=True;atomic_json(name,{'schema':'WCU-R9-preset','vehicle':k,'profile':clean})
    def import_profile():
        name=filedialog.askopenfilename(parent=w,filetypes=[('Compatibility JSON','*.json')]);
        if not name:return
        doc=read_json(name)
        if doc.get('schema')!='WCU-R9-preset':raise ValueError('Not a WCU compatibility preset')
        k=doc['vehicle']
        try:bus=choose_original(root,k)
        except ValueError:
            file=filedialog.askopenfilename(parent=w,title=tr('Select matching original bus'),initialdir=root/'Vehicles',filetypes=[('OMSI bus','*.bus')]);
            if not file:return
            k=Path(file).resolve().relative_to(root).as_posix();bus=choose_original(root,k)
        if k in profiles and not messagebox.askyesno(tr('Replace paths'),tr('Replace existing path profile?'),parent=w):return
        r=vehicle_editor.edit(w,root,bus,r9=True,initial=doc['profile'])
        if r:refresh(k)
    def backup_settings():
        name=filedialog.asksaveasfilename(parent=w,defaultextension='.json',filetypes=[('Settings backup','*.json')]);
        if not name:return
        atomic_json(name,{'schema':'WCU-R9-settings','vehicles':read(),'humans':{n:load_preset(data,n) for n in list_presets(data)},'hotkeys':__import__('beta_keys').load(data)})
    def restore_settings():
        name=filedialog.askopenfilename(parent=w,filetypes=[('JSON','*.json')]);
        if not name:return
        doc=read_json(name)
        incoming=doc.get('vehicles',{}) if doc.get('schema')=='WCU-R9-settings' else doc
        if not isinstance(incoming,dict):raise ValueError('Invalid profile file')
        merged=read();count=0
        for k,v in incoming.items():
            if not isinstance(v,dict) or 'board' not in v or 'alight' not in v:continue
            try:choose_original(root,k)
            except ValueError:continue
            if k not in merged:merged[k]=v;count+=1
        atomic_json(path,merged)
        if doc.get('schema')=='WCU-R9-settings':
            if 'hotkeys' in doc and not (data/'hotkeys.json').exists():atomic_json(data/'hotkeys.json',__import__('beta_keys').validate(doc['hotkeys']))
            for n,v in doc.get('humans',{}).items():
                if n=='Default' and not (data/'human_alignment.json').is_file():atomic_json(data/'human_alignment.json',v);save_preset(data,'Default',v)
                elif n!='Default' and n not in list_presets(data):save_preset(data,n,v)
        refresh();messagebox.showinfo(tr('Import'),tr(f'{count} vehicle profiles added. Existing profiles and calibration untouched.'),parent=w)
    def verify():
        k,p,bus=selected();info=installer().verify(slug_for(root,bus));messagebox.showinfo(tr('Verify'),tr(json.dumps(info,indent=2)),parent=w)
    def log_export():
        k,p,bus=selected();name=filedialog.asksaveasfilename(parent=w,defaultextension='.txt');
        if not name:return
        p=Path(op.get());slug=slug_for(root,bus);lines=['WCU diagnostic for '+k]
        for q in sorted(p.rglob('*.log'),key=lambda q:q.stat().st_mtime,reverse=True)[:3]:
            text=q.read_text(encoding='utf-8',errors='replace').splitlines();lines.extend(x for x in text if 'WC Universal' in x or 'WC stopped' in x or slug in x)
        Path(name).write_text('\n'.join(lines),encoding='utf-8')
    for label,fn in [('Add vehicle',add),('Edit paths / calibration setup',edit),('Copy profile to another bus',lambda:add(True)),('Import compatibility preset',import_profile),('Export compatibility preset',share),('Generate local package',lambda:generate()),('Install / update all',lambda:generate(('vehicle','lua'))),('Install / update vehicle only',lambda:generate(('vehicle',))),('Install / update Lua only',lambda:generate(('lua',),True)),('Uninstall Lua',lambda:uninstall(('lua',))),('Uninstall vehicle patch',lambda:uninstall(('vehicle',))),('Uninstall all',lambda:uninstall(('vehicle','lua'))),('Verify originals & generated files',verify),('Export diagnostic log',log_export),('Back up settings',backup_settings),('Import old / backed-up settings',restore_settings),('Delete saved profile',remove)]:
        ttk.Button(side,text=tr(label),command=protected(fn)).pack(fill='x',pady=1)
    ttk.Label(w,textvariable=status,wraplength=940,padding=10).pack(fill='x');refresh();w.grab_set();parent.wait_window(w)
