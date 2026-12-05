from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import runpy,os,json,tkinter as tk
from tkinter import filedialog,messagebox
class Root:
 def withdraw(self):pass
with TemporaryDirectory() as td:
 root=Path(td);game=root/'game';op=root/'op';base=root/'export';(game/'Vehicles').mkdir(parents=True);(op/'plugins').mkdir(parents=True);(base/'OpenOMSI/plugins').mkdir(parents=True);(base/'OMSI2/Vehicles').mkdir(parents=True)
 name='WCU_123456789a.lua';old=op/'plugins'/name;old.write_text('old');src=base/'OpenOMSI/plugins'/name;src.write_text('new');native=game/'Vehicles/original.bus';native.write_text('original');forbidden=base/'OMSI2/Vehicles/original.bus';forbidden.write_text('modified');errors=[]
 def install():
  with patch.dict(os.environ,{'WCU_EXPORT_ROOT':str(base)}),patch.object(tk,'Tk',return_value=Root()),patch.object(filedialog,'askdirectory',side_effect=[str(game),str(op)]),patch.object(messagebox,'showerror',side_effect=lambda *x:errors.append(x)),patch.object(messagebox,'showinfo'),patch.object(messagebox,'askyesno',return_value=True):runpy.run_path('Install.py',run_name='__main__')
 install();assert errors and old.read_text()=='old' and native.read_text()=='original';errors.clear();forbidden.unlink();install();assert not errors and old.read_text()=='new' and native.read_text()=='original';backups=list((base/'update_backup').rglob(name));assert len(backups)==1 and backups[0].read_text()=='old';assert json.loads((base/'installed_files.json').read_text())==[]
 print('Installer: non-WCU conflict refused, WCU Lua update backed up, original unchanged PASS')
