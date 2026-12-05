"""Exercise actual list and export selection callbacks using synthetic HUM names."""
import tempfile, pathlib, tkinter as tk
from tkinter import ttk, filedialog, messagebox
from unittest.mock import patch
import prepare as a, universal as u
with tempfile.TemporaryDirectory() as td:
 root=pathlib.Path(td);a.DATA=root;h=root/'Humans'/'aXYZ';h.mkdir(parents=True);[(h/(name+'.hum')).touch() for name in ('alpha','beta','gamma')];out=root/'export';out.mkdir();captured=[];errors=[];real_tk=tk.Tk
 def make():
  w=real_tk();w.report_callback_exception=lambda *e:errors.append(e)
  def operate():
   try:
    def children(x):
     for c in x.winfo_children():yield c;yield from children(c)
    widgets=list(children(w));buttons={c.cget('text'):c for c in widgets if isinstance(c,ttk.Button)};ls=next(c for c in widgets if isinstance(c,tk.Listbox));ck=next(c for c in widgets if isinstance(c,ttk.Checkbutton));buttons['Deselect all'].invoke();assert all(x.startswith('[ ]') for x in ls.get(0,'end'));ls.selection_clear(0,'end');ls.selection_set(1);ls.event_generate('<<ListboxSelect>>');w.update();ck.invoke();assert ls.get(1).startswith('[x]');assert not ls.get(0).startswith('[x]');buttons['Export universal test package'].invoke();assert captured==['beta.hum'],captured;buttons['Select all'].invoke();assert all(x.startswith('[x]') for x in ls.get(0,'end'))
   except Exception as e:errors.append(e)
   finally:w.destroy()
  w.after(300,operate);return w
 def fake_export(root,bus,profile,selected,offsets,out):captured.extend(p.name for p in selected);return len(selected),[]
 with patch.object(tk,'Tk',make),patch.object(a,'discover',return_value=(str(root),'')),patch.object(a,'load_human',side_effect=ValueError('synthetic human preview')),patch.object(u,'config_dialog',return_value=(root/'test.bus',{})),patch.object(u,'export',side_effect=fake_export),patch.object(filedialog,'askdirectory',return_value=str(out)),patch.object(messagebox,'showinfo'),patch.object(messagebox,'showerror',side_effect=lambda *x,**kw:errors.append(x)):
  a.main()
 assert not errors,errors;print('Human selection GUI: deselect all, individual selection, export filter, select all PASS')
