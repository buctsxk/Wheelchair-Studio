from pathlib import Path
import json, tkinter as tk
from tkinter import messagebox
import os
base=Path(os.environ.get("WCU_EXPORT_ROOT",str(Path(__file__).resolve().parent)))
r=tk.Tk();r.withdraw()
try:
 manifest=base/'installed_files.json';files=json.loads(manifest.read_text(encoding="utf-8"));
 if not messagebox.askyesno('Uninstall','Close the game first. Remove only unchanged files added by this package?'):raise ValueError('Cancelled')
 skipped=[];removed=0
 for name in files:
  p=Path(name)
  if not p.exists():continue
  matches=[q for src in ['OMSI2','OpenOMSI'] for q in (base/src).rglob(p.name) if q.is_file() and str(p).replace('\\','/').endswith(q.relative_to(base/src).as_posix())]
  if len(matches)==1 and p.is_file() and p.read_bytes()==matches[0].read_bytes():p.unlink();removed+=1
  else:skipped.append(name)
 if skipped:manifest.write_text(json.dumps(skipped,indent=2),encoding="utf-8")
 else:manifest.unlink()
 messagebox.showinfo('Uninstall',f'Removed {removed}; retained {len(skipped)} modified/unmatched files.\n'+'\n'.join(skipped))
except Exception as e:messagebox.showerror('Uninstall',str(e))
