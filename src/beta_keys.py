"""User hotkeys shared between both editions; configure then regenerate Lua."""
import re
from pathlib import Path
from r9_install import read_json, atomic_json
DEFAULTS=dict(calibration_start='Ctrl+Alt+F6',calibration_scan='Ctrl+Alt+F7',calibration_cycle='Ctrl+Alt+F8',calibration_confirm='Ctrl+Alt+F9',spawn='Ctrl+Alt+Digit8',action='Ctrl+Alt+Digit7',reset='Ctrl+Alt+Digit4',settings='Ctrl+Alt+F10',release_mouse='Ctrl+Alt+F11')
LABELS=dict(calibration_start='Calibration: stowed',calibration_scan='Calibration: scan deployed',calibration_cycle='Calibration: next candidate',calibration_confirm='Calibration: confirm',spawn='Manual spawn',action='Wheelchair action / pause',reset='Reset wheelchair operation',settings='Open plugin settings',release_mouse='Release mouse focus')
def validate(keys):
    keys={k:keys.get(k,v) for k,v in DEFAULTS.items()};out={}
    for k,val in keys.items():
        # Known OpenOMSI binding forms; only digit/function keys with modifiers, no ordinary driving keys.
        val=str(val).strip();m=re.fullmatch(r'((?:(?:Ctrl|Alt|Shift)\+)+)(F(?:[1-9]|1[0-2])|(?:Digit)?[0-9])',val,re.I)
        if not m:raise ValueError('Invalid shortcut: '+val+' (use modifiers + F1–F12 or 0–9)')
        mods=m[1].lower().strip('+').split('+')
        if len(set(mods))!=len(mods):raise ValueError('Repeated modifier: '+val)
        key=m[2].upper() if m[2].upper().startswith('F') else 'Digit'+m[2][-1]
        val='+'.join([x for x in ('Ctrl','Alt','Shift') if x.lower() in mods]+[key])
        if val in out.values():raise ValueError('Duplicate shortcut: '+val)
        out[k]=val
    return out
def load(data):return validate(read_json(Path(data)/'hotkeys.json',{}))
def configure(parent,data):
    import tkinter as tk
    from tkinter import ttk,messagebox
    from beta_locale import tr
    w=tk.Toplevel(parent);w.title(tr('Custom keyboard shortcuts'));w.transient(parent);w.grab_set()
    vs={k:tk.StringVar(value=v.replace('Digit','')) for k,v in load(data).items()}
    for i,k in enumerate(DEFAULTS):
        ttk.Label(w,text=tr(LABELS[k])).grid(row=i,column=0,sticky='w',padx=8,pady=4)
        ttk.Entry(w,textvariable=vs[k],width=25).grid(row=i,column=1,padx=8)
    ttk.Label(w,text=tr('Use Ctrl/Alt/Shift + F1–F12 or 0–9. Save, then update Lua for each vehicle. Game-wide conflicts are not detectable here.'),wraplength=420).grid(row=9,columnspan=2,padx=8,pady=8)
    def save():
        try:atomic_json(Path(data)/'hotkeys.json',validate({k:v.get() for k,v in vs.items()}));w.destroy()
        except Exception as e:messagebox.showerror(tr('Custom keyboard shortcuts'),str(e),parent=w)
    def reset():
        for k,v in DEFAULTS.items():vs[k].set(v.replace('Digit',''))
    ttk.Button(w,text=tr('Restore defaults'),command=reset).grid(row=10,column=0,pady=8);ttk.Button(w,text=tr('Save'),command=save).grid(row=10,column=1,pady=8)
    parent.wait_window(w)
