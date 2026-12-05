"""Exercise the real Tk profile manager in both languages with temporary data."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
import prepare as a, beta_locale, r9_studio, beta_keys
from r9_install import atomic_json,read_json

def descendants(w):
 for c in w.winfo_children():yield c;yield from descendants(c)
def btn(w,text):return next(c for c in descendants(w) if isinstance(c,ttk.Button) and c.cget('text')==beta_locale.tr(text))
real_tk=tk.Tk
for lang in ('en','zh'):
 beta_locale.LANG=lang
 with TemporaryDirectory() as td:
  d=Path(td);a.DATA=d/'settings';a.DATA.mkdir();root=d/'game';h=root/'Humans/aXYZ';h.mkdir(parents=True);(h/'man01.hum').touch();(h/'woman01.hum').touch();(root/'Vehicles').mkdir();atomic_json(a.DATA/'human_alignment.json',{'offsets':{},'enabled':{}})
  r9_studio.save_preset(a.DATA,'Test',{'offsets':{'axyz/man01.hum':[.1,0,0,0,0,0]},'enabled':{'axyz/man01.hum':False,'axyz/woman01.hum':True}})
  errors=[];done=[]
  def create():
   w=real_tk();w.report_callback_exception=lambda *e:errors.append(e)
   def operate():
    def choose():
     dlg=next(c for c in w.winfo_children() if isinstance(c,tk.Toplevel));ls=next(c for c in descendants(dlg) if isinstance(c,tk.Listbox));ls.selection_clear(0,'end');ls.selection_set(1);btn(dlg,'Load selected').invoke()
    w.after(100,choose);btn(w,'Passenger Profile Manager').invoke();assert read_json(a.DATA/'active_passenger_profile.json')['name']=='Test';assert read_json(a.DATA/'human_alignment.json')['enabled']['axyz/man01.hum'] is False
    def rename():
     dlg=next(c for c in w.winfo_children() if isinstance(c,tk.Toplevel));btn(dlg,'Rename').invoke();assert 'Renamed' in r9_studio.list_presets(a.DATA);dlg.destroy()
    w.after(100,rename);btn(w,'Passenger Profile Manager').invoke();assert read_json(a.DATA/'active_passenger_profile.json')['name']=='Renamed'
    def shortcut():
     dlg=next(c for c in w.winfo_children() if isinstance(c,tk.Toplevel));btn(dlg,'Save').invoke()
    w.after(100,shortcut);btn(w,'Custom keyboard shortcuts').invoke();assert beta_keys.load(a.DATA)==beta_keys.DEFAULTS;done.append(True);w.destroy()
   w.after(150,operate);w.after(5000,w.destroy);return w
  with patch.object(tk,'Tk',create),patch.object(a,'discover',return_value=(str(root),'')),patch.object(messagebox,'askyesno',return_value=True),patch.object(messagebox,'showerror',side_effect=lambda *x,**k:errors.append(x)),patch.object(messagebox,'showwarning',return_value=None),patch.object(simpledialog,'askstring',return_value='Renamed'):
   a.main()
  assert done and not errors, (lang,errors)
  print(lang,'real Tk load/rename and hotkey save PASS')
