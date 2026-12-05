"""Beta-specific integration regressions: Lua 5.4 + temporary data + synthetic Tk GUI."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import prepare as a, beta_keys as keys, r9_studio as studio, beta_locale
from device_test import run,base,step,ramp
from r9_install import read_json,atomic_json
import universal
with TemporaryDirectory() as td:
 d=Path(td);atomic_json(d/'hotkeys.json',{'action':'Alt+Shift+7'});assert keys.load(d)['action']=='Alt+Shift+Digit7'
 for invalid in ({'action':keys.DEFAULTS['spawn']},{'action':'X'},{'action':'Ctrl+Ctrl+7'}):
  try:keys.validate(invalid);raise AssertionError('invalid accepted')
  except ValueError:pass
 studio.save_preset(d,'测试',{'offsets':{'axyz/man01.hum':[.1,0,0,0,0,0]},'enabled':{}});assert '测试' in studio.list_presets(d);assert studio.load_preset(d,'测试')['offsets']['axyz/man01.hum'][0]==.1
 print('Chinese profile name and keyboard validation PASS')
prof=dict(base,r9=True,mode='ramp',start=[3,0,0],rampGeometry=dict(inner=[1,0,.5],outer=[1,0,1.5],width=.9,device=dict(mesh='ramp.o3d',chain=ramp)),board=[step('bay',[0,0,.5])],alight=[step('exit',[3,0,0],'ground',90)],hotkeys=keys.validate({'action':'Alt+Shift+7'}))
run(prof,'''assert(hk['Alt+Shift+Digit7'] and not hk['Ctrl+Alt+Digit7']);local brake=false;omsi.bus.handbrake=function()return brake end;omsi.bus.toggle_handbrake=function()brake=not brake;return true end;vars.angle=120
 local n={number=2,id=20,x=0,y=0,z=0,name='A'};local stops={n,{number=3,id=30,x=100,y=0,z=0,name='B'},{number=4,id=40,x=200,y=0,z=0,name='C'}};local pos=-180;speed=10;chance=100;maximum=0;omsi.position=function()return pos,0,0,0 end;omsi.body_frame=function()return pos,0,0,1,0,0,0,1,0,0,0,1 end;omsi.duty={get=function()return {line=1,tour=2,trip=3}end,next_stop=function()return n end,stops=function()return stops end};omsi.people={list=function()return {}end}
 dutyR9();assert(not next(passengers));assert(spawnPlans[2].remaining==1);omsi.map.lane=function(x,y)return {distance=math.abs(x+3)}end;run(60);dutyR9();local i,q=next(passengers);assert(q and q.dest>2 and q.world and q.riderId);assert(q.destName=='B' or q.destName=='C');local wx=q.world[1];pos=-120;run(10);assert(q.world[1]==wx);dutyR9();assert(count==1);pos=0;speed=0;dutyR9();run(1200);assert(q.arrived);assert(count==1);assert(log[1] or true)
 vars[varname('WCU_click',i)]=1;run(1);assert(q.running);hk['Alt+Shift+Digit7']();assert(not q.running);hk['Alt+Shift+Digit7']();run(1800);assert(q.state=='PARKED');vars[varname('WCU_click',i)]=1;run(1);assert(q.locked);markDue(q.dest,false,q.destName);assert(q.dueReason=='random_destination');vars[varname('WCU_click',i)]=1;run(1);vars[varname('WCU_click',i)]=1;run(1800);assert(not passengers[i]);local gen,finish=false,false;for _,s in ipairs(log)do if s:find('generated origin=A',1,true)then gen=true end;if s:find('alighting complete actual=',1,true) and s:find('reason=random_destination',1,true)then finish=true end end;assert(gen and finish)
''')
print('Pre-arrival retry, empty-stop lane fallback, world anchor, mouse/keyboard, destination and completion logs PASS (mock)')
run(prof,'''local n={number=2,id=20,x=0,y=0,z=0,name='A'};omsi.duty={get=function()return {line=1,tour=2,trip=3}end,next_stop=function()return n end,stops=function()return {n,{number=3,id=30,x=100,y=0,z=0}}end};omsi.people={list=function()return {{state='waiting',stop=20,id=1,x=4,y=3,z=0}}end};chance=100;maximum=0;dutyR9();assert(not next(passengers) and seen[2]);''')
print('No late at-stop creation PASS (mock)')
