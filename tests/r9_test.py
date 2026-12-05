"""R9 offline functional tests; native game callbacks are mocked, not an OMSI test."""
from pathlib import Path
import tempfile
from unittest.mock import patch
import prepare as a, universal as u
from r9_install import Installer,sha,read_json
from device_test import run,base,step,ramp
from r9_mesh import split_wheels
v,f,m,_=a.parse(a.BASE/'chair.o3d');parts=split_wheels(v,f);assert sum(len(x[1]) for x in parts)==len(f);assert all(len(x[1]) for x in parts)
print('R9 chair triangle conservation PASS')
bays=[dict(board=[step('bay',[0,y,.5])],alight=[step('exit',[3,0,0],'ground',90)]) for y in (0,.5)]
prof=dict(base,r9=True,mode='ramp',start=[3,0,0],rampGeometry=dict(inner=[1,0,.5],outer=[1,0,1.5],width=.9,device=dict(mesh='ramp.o3d',chain=ramp)),bays=bays,board=bays[0]['board'],alight=bays[0]['alight'])
run(prof,'''vars.angle=120;local brake=false;omsi.bus.handbrake=function()return brake end;omsi.bus.toggle_handbrake=function()brake=not brake;return true end
 local key=hk['Ctrl+Alt+Digit7'];local function click(i) vars[varname('WCU_click',i)]=1;run(1) end
 local function waiting() local a={} for i,q in pairs(passengers) do if q.state=='WAIT' and not q.bay then a[#a+1]=i end end;table.sort(a);return a end
 assert(spawn(2));assert(spawn(4));assert(not spawn(3));local ws=waiting();local i,j=ws[1],ws[2];if passengers[i].dest~=2 then i,j=j,i end;assert(#ws==2);key();run(5);assert(not selected and not brake)
 click(i);assert(selected==i and passengers[i].running);key();assert(not passengers[i].running);key();assert(brake and passengers[i].running);run(1600);assert(passengers[i].state=='PARKED' and not passengers[i].locked);assert(brake);local w=vars[varname('WCU_wheelL',i)];assert(w~=0);click(i);assert(not brake and passengers[i].locked);run(100);near(vars[varname('WCU_wheelL',i)],w)
 click(j);run(1600);assert(passengers[j].state=='PARKED' and passengers[j].bay~=passengers[i].bay);click(j);assert(not brake and passengers[j].locked)
 markDue(2,false);assert(passengers[i].due and not passengers[j].due);assert(waitingCapacity()==1);assert(spawn(5));local k=waiting()[1];click(j);assert(not selected and passengers[j].locked);click(k);assert(not selected);click(i);assert(selected==i and brake);key();run(1800);assert(not passengers[i] and passengers[j].locked and not brake);click(k);run(1800);assert(passengers[k].state=='PARKED');click(k);assert(not brake)
 hk['Ctrl+Alt+Digit4']();assert(not next(passengers) and not brake)
''')
print('R9 multi-passenger selection, capacity, random distinct bays, secure/brake, wheels, due-before-board, wrong passenger, reset PASS (mock)')
# Ordinary passenger gate with controlled mock states.
run(prof,'''vars.angle=120;local brake=false;omsi.bus.handbrake=function()return brake end;omsi.bus.toggle_handbrake=function()brake=not brake;return true end;omsi.bus.doors_open=function()return true end
 local busy=true;omsi.people={list=function()return busy and {{state='boarding',aboard=true}} or {} end};assert(spawn(2));local i=next(passengers);nativeScan();vars[varname('WCU_click',i)]=1;run(1);assert(not selected);busy=false;nativeScan();run(80);vars[varname('WCU_click',i)]=1;run(1);assert(selected==i and passengers[i].running);hk['Ctrl+Alt+Digit7']();omsi.bus.doors_open=function()return false end;nativeScan();hk['Ctrl+Alt+Digit7']();assert(not passengers[i].running)
''')
print('R9 ordinary passenger priority and closed-door gate PASS (mock)')
with tempfile.TemporaryDirectory() as td:
 d=Path(td);root=d/'game';op=d/'op';(op/'plugins').mkdir(parents=True);h=root/'Humans/aXYZ/person.hum';h.parent.mkdir(parents=True);h.touch();v=root/'Vehicles/Example';(v/'Model').mkdir(parents=True);model=v/'Model/test.cfg';model.write_text('[mesh]\noriginal.o3d\n');b1=v/'a.bus';b2=v/'b.bus';orig='[model]\nModel\\test.cfg\n[varnamelist]\n1\nold.txt\n[script]\n1\nold.osc\n';b1.write_text(orig);b2.write_text(orig);originals={p:sha(p) for p in (b1,b2,model,h)}
 outs=[]
 for num,bus in enumerate((b1,b2)):
  out=d/f'export{num}';out.mkdir()
  with patch.object(a,'load_human',return_value=(a.chair(),[{}])): n,skips=u.export(root,bus,prof,[h],{},out)
  assert n==1 and not skips;m=read_json(out/'r9_manifest.json');outs.append((out,m));cfg=next((out/'OMSI2/Vehicles/Example/Model').glob('*.cfg')).read_text();assert 'WCU_b4_select' in cfg and 'WCU_b4_wheelR' in cfg
 i=Installer(d/'data',root,op);out,m=outs[0];rel=next(iter(m['files']['vehicle']));conflict=root/rel;conflict.parent.mkdir(parents=True,exist_ok=True);conflict.write_bytes(b'unowned')
 try:i.install(out);raise AssertionError('unowned file overwritten')
 except ValueError:pass
 assert conflict.read_bytes()==b'unowned';conflict.unlink();assert not i.status(m['slug'])
 with patch('r9_install.atomic_json',side_effect=OSError('mock ledger write error')):
  try:i.install(out);raise AssertionError('expected error')
  except OSError:pass
 assert not i.status(m['slug']);assert not any((root/rel).exists() for rel in m['files']['vehicle']);assert not any((op/rel).exists() for rel in m['files']['lua'])
 for out,m in outs:i.install(out);assert i.verify(m['slug'])=={'installed':True,'originals_changed':[],'generated_changed':[]}
 shared=set(outs[0][1]['files']['vehicle']) & set(outs[1][1]['files']['vehicle']);assert any('WCU_Shared' in x for x in shared)
 out,m=outs[0];data=op/'plugins'/(m['slug']+'.data');data.mkdir();cal=data/'storage.json';cal.write_text('{}');i.uninstall(m['slug']);assert cal.is_file();assert all((root/x).is_file() for x in shared)
 i.install(out);i.uninstall(m['slug'],('lua',));assert i.status(m['slug'])['files'].get('vehicle');i.install(out,('lua',));i.uninstall(m['slug']);i.uninstall(outs[1][1]['slug']);assert not any((root/x).exists() for x in shared);assert all(sha(p)==h for p,h in originals.items());assert cal.exists()
print('R9 export, conflict rejection, failed-install rollback, shared asset refcounts, component install/uninstall and original hash conservation PASS')
# Calibration storage survives a simulated restart and changed path ordering.
d=dict(mesh='synthetic_ramp.o3d',chain=ramp,center=[1,0,1],inner=[1,0,.5],outer=[1,0,1.5],width=.9)
p=dict(prof,calibrationRequired=True,calibrationCandidates=[d]);p.pop('rampGeometry')
run(p,'''local saved={};omsi.storage={set=function(k,v)saved[k]=v end,get=function(k)return saved[k] end,save=function()end};io=nil
 assert(not calibrated);assert(not spawn(nil));hk['Ctrl+Alt+F6']();vars.angle=120;hk['Ctrl+Alt+F7']();hk['Ctrl+Alt+F9']();assert(calibrated and saved.device_calibration and saved.device_calibration.mesh=='synthetic_ramp.o3d');calibrated=false;PROFILE.rampGeometry=nil;restoreCandidate();assert(calibrated and PROFILE.rampGeometry);assert(spawn(nil))''')
print('R9 persistent calibration save/reload PASS (mock storage)')
run(prof,'''vars.angle=120;vars.request=0;PROFILE.stopRequestVar='request';chance=100;maximum=0;local brake=false;omsi.bus.handbrake=function()return brake end;omsi.bus.toggle_handbrake=function()brake=not brake;return true end;omsi.bus.doors_open=function()return true end
 local n={number=2,id=20,x=0,y=0,z=0,stops=true,name='Origin'};local stops={n,{number=3,id=30,x=100,y=0,z=0,name='Destination'}};local pos=-150;speed=10;omsi.position=function()return pos,0,0,0 end;omsi.body_frame=function()return pos,0,0,1,0,0,0,1,0,0,0,1 end;omsi.duty={get=function()return {line=1,tour=2,trip=3}end,next_stop=function()return n end,stops=function()return stops end};omsi.people={list=function()return {{state='waiting',stop=n.id,id=1,x=n.x+4,y=3,z=0,aboard=false}}end}
 dutyR9();local ids={}for i,q in pairs(passengers)do ids[#ids+1]=i;assert(q.dest==3 and q.destName=='Destination' and q.originName=='Origin' and q.world)end;assert(#ids==2);dutyR9();assert(count==2);run(20);assert(passengers[ids[1]]);pos=0;speed=0;dutyR9();run(1200);local i=ids[1];vars[varname('WCU_click',i)]=1;run(1);run(1800);assert(passengers[i].state=='PARKED');vars[varname('WCU_click',i)]=1;run(1);assert(passengers[i].locked and not brake)
 speed=12;n=stops[2];pos=40;dutyR9();run(20);assert(passengers[i].requested and not passengers[i].due and vars.request==1 and not brake);assert(not passengers[ids[2]])
 pos=100;speed=0;dutyR9();run(30);assert(passengers[i].due and brake);hk['Ctrl+Alt+Digit4']();assert(not brake)
''')
print('R9 automatic timetable spawn, destination request on approach, skipped waiting passenger and stop interlock PASS (mock)')
