from device_test import run,base,step,prof,lift
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from cabin_floor import load
from Patch_existing import generate
import hashlib
with TemporaryDirectory() as td:
 root=Path(td);v=root/'Vehicles'/'MAN';v.mkdir(parents=True);bus=v/'EN92_WCU_test.bus';bus.write_text('[paths]\npaths.cfg\n[passengercabin]\ncabin.cfg\n');(v/'paths.cfg').write_text('[pathpnt]\n1.2\n4\n.65\n[pathpnt]\n0\n4\n.7\n[pathpnt]\n1.2\n0\n.5\n[pathpnt]\n0\n0\n.58\n[pathpnt]\n0\n-4\n1.2\n[pathlink]\n0\n1\n[pathlink]\n2\n3\n[pathlink]\n3\n4\n');(v/'cabin.cfg').write_text('[entry]\n0\n[exit]\n2\n');doors=load(bus);assert doors[1]['neighbors']==[[0.,0.,.58]]
 # Exercise the Lua patch generator using the exact original R8 core (optional during development).
 import os, zipfile
 orig=os.environ.get('R8_ZIP')
 if orig:
  with zipfile.ZipFile(orig) as z: old=z.read('Wheelchair_Universal_R8/core.lua').decode()
  plugin=root/'WCU_test.lua';plugin.write_text('local PROFILE={["bus"]="vehicles/man/en92_wcu_test.bus"}\nlocal POOL={{1}}\n'+old,encoding='utf-8');dest,n=generate(bus,plugin,root/'out');assert n==2 and 'PROFILE.cabinDoors=' in dest.read_text();assert 'PROFILE.cabinDoors=' not in plugin.read_text()
 p=dict(base,mode='ramp',autoFloor=True,start=[3,0,0],cabinDoors=doors,rampGeometry=deepcopy(prof['rampGeometry']),board=[step('enter',[0,0,0],yaw=0),step('bay',[0,1.4,0],yaw=180)],alight=[step('door',[0,0,0],yaw=90),step('exit',[3,0,0],'ground',90)])
 run(p,'''vars.angle=120;level=0;local key=hk['Ctrl+Alt+Digit7'];hk['Ctrl+Alt+Digit8']();key();run(1000);near(vars.WCU_z,.58);key();run(600);near(vars.WCU_z,.58);near(vars.WCU_y,-1.4);key();run(600);near(vars.WCU_z,.58);key();run(1000);assert(vars.WCU_visible==0)''')
 print('Native path parser, nearest correct door, inward floor overrides ramp hinge, multi-step boarding and alighting PASS')
