"""Verify actual Tk binding/export actions against a small synthetic game directory."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk,messagebox
import shutil,json
import prepare as a, vehicle_editor as ed, universal as u

def children(w):
 for c in w.winfo_children():yield c;yield from children(c)
for mode in ('ramp','lift'):
 with TemporaryDirectory() as td:
  root=Path(td);a.DATA=root;v=root/'Vehicles'/'Example';(v/'Model').mkdir(parents=True);h=root/'Humans'/'aXYZ'/'person.hum';h.parent.mkdir(parents=True);h.touch();bus=v/'test.bus';bus.write_text('[model]\nModel\\test.cfg\n[varnamelist]\n1\nvars.txt\n');(v/'vars.txt').write_text('angle\nheight\n');(v/'Model/test.cfg').write_text('[mesh]\nplatform.o3d\n[newanim]\norigin_rot_z\n90\nanim_rot\nangle\n1\n[newanim]\norigin_rot_y\n90\nanim_trans\nheight\n1\n');shutil.copy2(a.BASE/'chair.o3d',v/'Model/platform.o3d')
  w=tk.Tk();w.withdraw();errors=[];messages=[];w.report_callback_exception=lambda *e:errors.append(e)
  def operate():
   d=w.winfo_children()[0];widgets=list(children(d));buttons={c.cget('text'):c for c in widgets if isinstance(c,ttk.Button)};combos=[c for c in widgets if isinstance(c,ttk.Combobox)];kind=next(c for c in combos if tuple(c.cget('values'))==('ramp','lift'));kind.set(mode);d.update_idletasks()
   parts=next(c for c in widgets if isinstance(c,tk.Listbox) and c.size() and 'platform.o3d' in c.get(0));buttons['Add'].invoke()
   if mode=='lift':
    frame=next(c for c in combos if tuple(c.cget('values'))==('body','ground','lift'));frame.set('lift');buttons['Apply step values'].invoke();buttons['Add'].invoke()
   buttons['Reverse copy boarding to alighting'].invoke();buttons['Save profile and continue export'].invoke()
  with patch.object(messagebox,'showinfo',lambda *a,**k:None),patch.object(messagebox,'showerror',lambda *a,**k:messages.append(a)),patch.object(messagebox,'askyesno',lambda *a,**k:False):
   w.after(300,operate);w.after(7000,lambda:[c.destroy() for c in w.winfo_children()]);res=ed.edit(w,root,bus)
  w.destroy();assert res and not errors and not messages,(res,errors,messages)
  cfg=res[1];assert not cfg['door']['name'] and not cfg['ground']['name'] and not cfg['liftZ'];assert all(s['condition']=='none' for s in cfg['board']+cfg['alight'])
  assert cfg['calibrationRequired'] and cfg['calibrationCandidates'][0]['mesh']=='platform.o3d'
  if mode=='lift':assert cfg['board'][0]['frame']=='lift'
  out=root/'export';out.mkdir()
  with patch.object(a,'load_human',return_value=(a.chair(),[{}])):u.export(root,bus,cfg,[h],{},out)
  p=json.loads((out/'profile.json').read_text());assert p['calibrationRequired'] and p['calibrationCandidates'];lua=next((out/'OpenOMSI/plugins').glob('*.lua')).read_text();assert 'platform.o3d' in lua and 'angle' in lua and 'height' in lua
  assert not list(v.glob('*WCU*'))
  print(mode+' device mesh GUI binding, independent route export, no manual variable entry, original vehicle untouched PASS')
