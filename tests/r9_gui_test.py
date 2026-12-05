"""Exercise the R9 bay editor itself with a synthetic bus and the project-owned chair geometry."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk, messagebox
import shutil, json
import prepare as a, vehicle_editor as ed

def children(w):
 for c in w.winfo_children():yield c;yield from children(c)
with TemporaryDirectory() as td:
 root=Path(td);a.DATA=root/'settings';v=root/'Vehicles/Example';(v/'Model').mkdir(parents=True);bus=v/'test.bus';bus.write_text('[model]\nModel\\test.cfg\n[varnamelist]\n1\nvars.txt\n');(v/'vars.txt').write_text('angle\n');(v/'Model/test.cfg').write_text('[mesh]\nplatform.o3d\n[newanim]\norigin_rot_z\n90\nanim_rot\nangle\n1\n');shutil.copy2(a.BASE/'chair.o3d',v/'Model/platform.o3d')
 w=tk.Tk();w.withdraw();errors=[];messages=[];w.report_callback_exception=lambda *e:errors.append(e)
 def operate():
  d=w.winfo_children()[0];widgets=list(children(d));btn={c.cget('text'):c for c in widgets if isinstance(c,ttk.Button)};combo=next(c for c in widgets if isinstance(c,ttk.Combobox) and tuple(c.cget('values'))==('Bay 1',));btn['Add'].invoke();btn['Reverse copy boarding to alighting'].invoke();btn['Copy bay'].invoke();assert tuple(combo.cget('values'))==('Bay 1','Bay 2');btn['Save profile and continue export'].invoke()
 with patch.object(messagebox,'showinfo',lambda *a,**k:None),patch.object(messagebox,'showerror',lambda *a,**k:messages.append(a)),patch.object(messagebox,'askyesno',lambda *a,**k:True):
  w.after(300,operate);w.after(8000,lambda:[c.destroy() for c in w.winfo_children()]);res=ed.edit(w,root,bus,r9=True)
 w.destroy();assert res and not errors and not messages,(res,errors,messages)
 saved=json.loads((a.DATA/'vehicle_profiles.json').read_text());assert len(saved['Vehicles/Example/test.bus']['bays'])==2;assert res[1]['calibrationRequired']
 print('R9 GUI: create route, reverse, copy bay, save multi-bay profile and calibration candidates PASS')
