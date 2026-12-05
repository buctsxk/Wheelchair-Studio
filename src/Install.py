from pathlib import Path
import tkinter as tk
from tkinter import filedialog,messagebox
import shutil,json,re,datetime
import os
base=Path(os.environ.get("WCU_EXPORT_ROOT",str(Path(__file__).resolve().parent)))
r=tk.Tk();r.withdraw()
try:
 game=filedialog.askdirectory(title='Select OMSI 2 root');op=filedialog.askdirectory(title='Select OpenOMSI root') if game else ''
 if not game or not op:raise ValueError('Cancelled')
 if not (Path(game)/'Vehicles').is_dir() or not (Path(op)/'plugins').is_dir():raise ValueError('Invalid roots')
 pairs=[(p,Path(dst)/p.relative_to(base/src)) for src,dst in [('OMSI2',game),('OpenOMSI',op)] for p in (base/src).rglob('*') if p.is_file()]
 def generated(path):
  return bool(re.fullmatch(r'(?:[^/\\]+_)?WCU_[0-9a-f]{10}(?:_[A-Za-z0-9_]+)?\.(?:bus|cfg|txt|lua|o3d|bmp|png|dds|tga|jpg|jpeg)',path.name,re.I))
 conflicts=[(p,q) for p,q in pairs if q.exists() and (not q.is_file() or q.read_bytes()!=p.read_bytes())]
 unsafe=[str(q) for _,q in conflicts if not q.is_file() or not generated(q)]
 if unsafe:raise ValueError('Refusing to overwrite non-WCU files:\n'+'\n'.join(unsafe))
 manifest=base/"installed_files.json"
 prior=json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else []
 backup=base/'update_backup'/datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
 if conflicts and not messagebox.askyesno('Update existing WCU','Close OMSI/OpenOMSI first. Replace '+str(len(conflicts))+' existing generated WCU files? Originals are not touched. Old generated files will be backed up.'):raise ValueError('Cancelled')
 created=[];changed=[]
 try:
  for p,q in pairs:
   if q.exists():
    if q.read_bytes()==p.read_bytes():continue
    rel=p.relative_to(base);b=backup/rel;b.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(q,b);changed.append((q,b));shutil.copy2(p,q)
   else:q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q);created.append(str(q))
  manifest.write_text(json.dumps(list(dict.fromkeys(prior+created)),indent=2),encoding='utf-8')
 except Exception:
  for q in created:Path(q).unlink(missing_ok=True)
  for q,b in changed:shutil.copy2(b,q)
  raise
 messagebox.showinfo('Installed','WCU files installed/updated. Original files unchanged. Backups: '+str(backup) if changed else 'New test bus and plugin installed. Original files unchanged.')
except Exception as e:messagebox.showerror('Install',str(e))
