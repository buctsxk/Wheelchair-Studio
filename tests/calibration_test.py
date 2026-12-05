from device_test import run, base, step, ramp, lift
from device_geometry import calibration_candidates
import numpy as np
from device_test import RAMP_CFG
# No keyword required: unknown mesh name, moving geometry.
v=np.array([[1,y,z] for y in (-.5,.5) for z in (.5,1.5)])
cs=calibration_candidates(RAMP_CFG.replace('ramp.o3d','part42.o3d'),[('part42.o3d',v)],{},'ramp')
assert len(cs)==1 and cs[0]['mesh']=='part42.o3d'
# Use exact reference surface endpoints, independent of the edge-estimation fixture.
d=dict(mesh='part42.o3d',chain=ramp,center=[1,0,1],inner=[1,0,.5],outer=[1,0,1.5],width=.9)
p=dict(base,mode='ramp',start=[3,0,0],calibrationRequired=True,calibrationCandidates=[d],board=[step('enter',[0,0,.5])],alight=[step('exit',[3,0,0],'ground',90)])
run(p,'''io=nil;local key=hk['Ctrl+Alt+Digit7'];local spawn=hk['Ctrl+Alt+Digit8'];spawn();assert(not vars.WCU_visible or vars.WCU_visible==0);hk['Ctrl+Alt+F6']();hk['Ctrl+Alt+F7']();assert(vars.WCU_visible==0);vars.angle=120;hk['Ctrl+Alt+F7']();assert(vars.WCU_visible==1);hk['Ctrl+Alt+F9']();assert(vars.WCU_visible==0);spawn();key();run(800);near(vars.WCU_x,0);near(vars.WCU_z,.5);key();run(800);assert(vars.WCU_visible==0)''')
# Lift initially upright, then deployed horizontally and at ground level.
c=[.84,-2.525,.8619577+.6858];d=dict(mesh='part99.o3d',chain=lift,center=c,plane=[[c[0],c[1]+.3,c[2]],[c[0],c[1],c[2]+.3]])
p=dict(base,mode='lift',start=[3.8,-2.525,.3619577],calibrationRequired=True,calibrationCandidates=[d],board=[step('deck',[0,0,0],'lift'),step('inside',[0,-2.525,.8619577])],alight=[step('deck',[0,0,0],'lift'),step('exit',[3.8,-2.525,0],'ground',90)])
run(p,'''io=nil;level=.3619577;vars.DLC_ADA_native_deck_ang=0;local key=hk['Ctrl+Alt+Digit7'];hk['Ctrl+Alt+F6']();vars.DLC_ADA_native_deck_ang=90;hk['Ctrl+Alt+F7']();assert(vars.WCU_visible==1);hk['Ctrl+Alt+F9']();hk['Ctrl+Alt+Digit8']();key();run(600);near(vars.WCU_x,1.8258);near(vars.WCU_z,.3619577);vars.DLC_ADA_native_deck_z=0;run(50);near(vars.WCU_z,.8619577);key();run(600);near(vars.WCU_x,0);key();run(600);vars.DLC_ADA_native_deck_z=-.5;run(50);key();run(600);assert(vars.WCU_visible==0)''')
print('Unbound ramp/lift calibration, no-match rejection, candidate marker, manual confirmation, device tracking PASS')
