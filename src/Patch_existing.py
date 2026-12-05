"""Generate a Lua-only overwrite for an existing R8 export; never edits the game."""
from pathlib import Path
import re, json, hashlib, sys
from cabin_floor import load_graph
BASE=Path(__file__).resolve().parent

def literal(x):
    if isinstance(x,str): return json.dumps(x,ensure_ascii=False)
    if isinstance(x,(int,float)):return str(x)
    if isinstance(x,list):return '{'+','.join(map(literal,x))+'}'
    return '{'+','.join('['+literal(k)+']='+literal(v) for k,v in x.items())+'}'

def generate(bus,plugin,out):
    bus,plugin,out=map(Path,(bus,plugin,out))
    text=plugin.read_text(encoding='utf-8-sig'); marker='-- Universal wheelchair core, one passenger at a time.'
    i=text.index(marker);prefix=text[:i];old=text[i:]
    if hashlib.sha256(old.encode()).hexdigest() not in (BASE/'supported_core_hashes.txt').read_text().split():raise ValueError('Unknown Lua core. Use the original R8–R8.3 generated Lua.')
    match=re.search(r'\["bus"\]\s*=\s*("(?:\\.|[^"\\])*")',prefix)
    if not match:raise ValueError('Missing R8 bus identity')
    expected=json.loads(match.group(1));actual=bus.as_posix().lower()
    if not actual.endswith('/'+expected) and actual!=expected:raise ValueError('Select the WCU .bus matching the Lua (expected '+expected+')')
    if plugin.stem.lower() not in bus.stem.lower():raise ValueError('Bus and plugin IDs do not match')
    graph=load_graph(bus);data=graph.pop('doorRefs')
    output=out/'OpenOMSI'/'plugins'/plugin.name
    if output.resolve()==plugin.resolve():raise ValueError('Choose a separate export folder, not the game directory')
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(prefix+'PROFILE.cabinDoors='+literal(data)+'\nPROFILE.cabinGraph='+literal(graph)+'\n'+(BASE/'core.lua').read_text(encoding='utf-8'),encoding='utf-8')
    (out/'floor_report.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
    return output,len(data)

def main():
    if len(sys.argv)==4:
        print(generate(*sys.argv[1:]));return
    import tkinter as tk
    from tkinter import filedialog as fd,messagebox as mb
    root=tk.Tk();root.withdraw()
    try:
        bus=fd.askopenfilename(title='1. Select installed WCU .bus',filetypes=[('OMSI bus','*.bus')]);
        if not bus:return
        lua=fd.askopenfilename(title='2. Select installed R8–R8.3 WCU Lua',filetypes=[('Lua','*.lua')]);
        if not lua:return
        out=fd.askdirectory(title='3. Select separate empty output folder');
        if not out:return
        result,n=generate(bus,lua,out);mb.showinfo('Success',f'{n} native door references. Copy this Lua to OpenOMSI/plugins (overwrite existing WCU Lua):\n{result}')
    except Exception as e:mb.showerror('Patch failed',str(e));raise
    finally:root.destroy()
if __name__=='__main__':main()
