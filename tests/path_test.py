"""Path acceptance: actual Lua in mocked runtime, not a game simulation of vehicle meshes."""
from device_test import run,base,step,ramp,lift,prof
from copy import deepcopy
from pathlib import Path
import tempfile,re
import universal as u,prepare as a
from unittest.mock import patch
p=dict(base,mode='ramp',autoFloor=True,start=[3,0,0],rampGeometry=deepcopy(prof['rampGeometry']),board=[step('enter',[0,0,0],yaw=0),step('bay',[0,1.4,0],yaw=180)],alight=[step('door',[0,0,0],yaw=90),step('exit',[3,0,0],'ground',90)])
run(p,'''vars.angle=120;level=0;local key=hk['Ctrl+Alt+Digit7'];hk['Ctrl+Alt+Digit8']();key()
 local px,py=vars.WCU_x,-vars.WCU_y;local motion=0;local onRamp=false;local changed=false;local turning=false;local passive=false
 local function check()
  local x,y=vars.WCU_x,-vars.WCU_y;local dx,dy=x-px,y-py
  if math.sqrt(dx*dx+dy*dy)>.00001 then
   local h=math.rad(vars.WCU_yaw);local cross=dx*math.cos(h)-dy*math.sin(h);local along=dx*math.sin(h)+dy*math.cos(h)
   near(cross,0,.003);assert(along>=-.003,'backwards translation '..x..' '..y..' '..dx..' '..dy..' '..vars.WCU_yaw);motion=motion+1
  end
  px,py=x,y
 end
 run(1000,function()
  if vars.WCU_x>1.2 and vars.WCU_x<1.6 then
   local ar=math.rad(vars.angle);near(vars.WCU_z,.5+math.cos(ar)*(vars.WCU_x-1)/math.sin(ar),.025);onRamp=true
   if not changed then passive=true;vars.angle=105;level=.5+math.cos(math.rad(105));changed=true;px,py=vars.WCU_x,-vars.WCU_y;return end
  elseif vars.WCU_x<.9 then near(vars.WCU_z,.5,.015) end
  if passive then px,py=vars.WCU_x,-vars.WCU_y;passive=false else check() end;if vars.WCU_x==0 and math.abs(vars.WCU_yaw)>1 then turning=true end
 end)
 assert(onRamp and changed and motion>100 and turning);near(vars.WCU_x,0);near(vars.WCU_z,.5);near(vars.WCU_yaw,0);assert(log[#log]:find('Next: bay',1,true))
 -- Stow the ramp before moving within the cabin; no second crossing is needed.
 vars.angle=0;run(40);key();run(500,check);near(vars.WCU_x,0);near(vars.WCU_y,-1.4);near(vars.WCU_z,.5);near(vars.WCU_yaw,180);assert(log[#log]:find('Boarding complete',1,true))
 -- Reverse cabin movement at another stop; then deploy to a different angle.
 key();run(500,check);near(vars.WCU_x,0);near(vars.WCU_y,0);near(vars.WCU_z,.5);near(vars.WCU_yaw,90)
 vars.angle=115;level=.5+math.cos(math.rad(115));key();local seen=false
 run(1000,function()if vars.WCU_visible==1 and vars.WCU_x>1.2 and vars.WCU_x<1.7 then local ar=math.rad(vars.angle);near(vars.WCU_z,.5+math.cos(ar)*(vars.WCU_x-1)/math.sin(ar),.025);seen=true end end);assert(seen and vars.WCU_visible==0)
''')
print('R8 path: forward-only motion, final yaw, Z=0 ignored, variable ramp, stowed cabin movement, reverse multistep PASS')
# Actual cabin local height remains stable even with a tilted/translating body frame.
run(p,'''vars.angle=120;level=0;local key=hk['Ctrl+Alt+Digit7'];hk['Ctrl+Alt+Digit8']();key();run(1000);near(vars.WCU_z,.5);local b=.12;local x=math.cos(b);local y=math.sin(b);omsi.body_frame=function()return 0,0,-.18,x,0,-y,0,1,0,y,0,x end;vars.angle=0;key();run(500);near(vars.WCU_z,.5);near(vars.WCU_y,-1.4);assert(vars.WCU_visible==1)''')
print('R8 path: body-local floor retained through changed kneeling transform PASS')
deck=[.84,-2.525,.8619577+.6858]
p=dict(base,mode='lift',autoFloor=True,start=[3.8,-2.525,.3619577],liftDevice=dict(mesh='deck.o3d',chain=lift),board=[step('deck',deck,'lift'),step('inside',[0,-2.525,0],yaw=0)],alight=[step('deck',deck,'lift'),step('exit',[3.8,-2.525,0],'ground',90)])
run(p,'''level=.3619577;local key=hk['Ctrl+Alt+Digit7'];hk['Ctrl+Alt+Digit8']();key();run(600);near(vars.WCU_z,.3619577);vars.DLC_ADA_native_deck_z=0;vars.DLC_ADA_native_deck_x=.1;run(60);near(vars.WCU_z,.8619577);key();run(600);near(vars.WCU_x,0);near(vars.WCU_z,.8619577);near(vars.WCU_yaw,0);vars.DLC_ADA_native_deck_z=-.5;run(30);key();run(60);near(vars.WCU_x,0);vars.DLC_ADA_native_deck_z=0;run(30);key();run(600);near(vars.WCU_z,.8619577);vars.DLC_ADA_native_deck_z=-.5;vars.DLC_ADA_native_deck_x=.3;run(50);near(vars.WCU_z,.3619577);key();run(600);assert(vars.WCU_visible==0)''')
print('R8 path: lift floor learned at driver-confirmed entry, body Z=0 ignored, wrong deck level blocked on return PASS')
with tempfile.TemporaryDirectory() as td:
 root=Path(td)/'game';v=root/'Vehicles'/'Example';m=v/'Model';m.mkdir(parents=True);h=root/'Humans/aXYZ/p.hum';h.parent.mkdir(parents=True);h.touch();bus=v/'test.bus';bus.write_text('[model]\nModel\\test.cfg\n[varnamelist]\n1\nvars.txt\n');src='[LOD]\n0.1\n\n[mesh]\noriginal.o3d\n\n[LOD]\n0\n\n[mesh]\nlow.o3d\n';(m/'test.cfg').write_text(src);out=Path(td)/'out';out.mkdir()
 with patch.object(a,'load_human',return_value=(a.chair(),[{}])):u.export(root,bus,p,[h],{},out)
 cfg=a.readtext(next((out/'OMSI2/Vehicles/Example/Model').glob('*.cfg')));sections=re.split(r'(?m)^\[LOD\]',cfg);assert len(sections)==3;assert 'original.o3d' in sections[1] and 'WCU_' in sections[1] and 'WCU_' not in sections[2] and sections[2].replace('\r\n','\n').strip()=='0\n\n[mesh]\nlow.o3d';assert (m/'test.cfg').read_text()==src
 print('R8 export: all added meshes in primary LOD, low LOD and source unchanged PASS')
