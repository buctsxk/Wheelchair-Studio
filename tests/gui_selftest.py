import tempfile, pathlib, shutil, tkinter as tk
import prepare as a, vehicle_editor as ed
from tkinter import ttk
with tempfile.TemporaryDirectory() as td:
 root=pathlib.Path(td);a.DATA=root;v=root/'Vehicles'/'Example';(v/'Model').mkdir(parents=True);bus=v/'test.bus';bus.write_text('[model]\nModel\\test.cfg\n[varnamelist]\n1\nvars.txt\n');(v/'vars.txt').write_text('door\nramp\n');(v/'Model/test.cfg').write_text('[mesh]\nchair.o3d\n');shutil.copy2(a.BASE/'chair.o3d',v/'Model/chair.o3d')
 w=tk.Tk();w.withdraw();errors=[];w.report_callback_exception=lambda *e:errors.append(e)
 def operate():
  dialog=w.winfo_children()[0];
  def children(x):
   for c in x.winfo_children():yield c;yield from children(c)
  buttons={c.cget('text'):c for c in children(dialog) if isinstance(c,ttk.Button)}
  buttons['Add'].invoke();buttons['Duplicate'].invoke();buttons['Up'].invoke();buttons['Delete'].invoke();buttons['Reverse copy boarding to alighting'].invoke();dialog.update_idletasks();dialog.destroy()
 w.after(700,operate);ed.edit(w,root,bus);w.destroy();assert not errors,errors;print('GUI editor opens with O3D; add, duplicate, move, delete, reverse copy PASS')
