"""R6 regression: real model animation semantics + mocked Lua runtime, not OMSI game."""
import ctypes as c, ctypes.util, math
from pathlib import Path
import numpy as np
from device_geometry import model_animation, transform
from universal import literal

RAMP_CFG='''[mesh]\nramp.o3d\n[newanim]\norigin_trans\n1\n0\n0.5\norigin_rot_z\n90\nanim_rot\nangle\n1\n'''
# Exact animation block and pivot from old E450 supplied model.cfg; no mesh asset copied.
LIFT_CFG='''[mesh]\nada_native_deck.o3d\n[newanim]\norigin_trans\n0.8400000\n-2.525\n0.8619577\norigin_rot_z\n90\nanim_rot\nDLC_ADA_native_deck_ang\n1\n[newanim]\nanim_trans\nDLC_ADA_native_deck_x\n1\n[newanim]\norigin_rot_y\n90\nanim_trans\nDLC_ADA_native_deck_z\n1\n'''
ramp=model_animation(RAMP_CFG,'ramp.o3d');lift=model_animation(LIFT_CFG,'ada_native_deck.o3d')
assert np.allclose(transform([1,0,1.5],ramp,{'angle':120}),[1+math.sqrt(.75),0,0])
assert np.allclose(transform([.84,-2.525,.8619577+.6858],lift,{'DLC_ADA_native_deck_ang':90,'DLC_ADA_native_deck_x':.3,'DLC_ADA_native_deck_z':-.5}),[1.8258,-2.525,.3619577])
parent='''[mesh]\nparent.o3d\n[mesh_ident]\nparent\n[newanim]\norigin_rot_y\n90\nanim_trans\nheight\n2\n[mesh]\nchild.o3d\n[animparent]\nparent\n[newanim]\nanim_trans\nshift\n1\n'''
assert np.allclose(transform([0,0,0],model_animation(parent,'child.o3d'),{'height':.2,'shift':.4}),[.4,0,.4])
P=np.eye(4);P[:3,0]=[0,0,1];P[:3,1]=[0,1,0];P[:3,2]=[-1,0,0];P[:3,3]=[1,0,.5]
assert np.allclose(transform([0,0,0],model_animation('[mesh]\nx.o3d\n[newanim]\norigin_from_mesh\nanim_trans\nz\n1\n','x.o3d',{'x.o3d':P}),{'z':.3}),[0,0,.3])
for bad in ['[mesh]\nx.o3d\n','[mesh]\nx.o3d\n[newanim]\norigin_from_mesh\nanim_trans\nz\n1\n','[mesh]\nx.o3d\n[newanim]\norigin_unsupported\nanim_trans\nz\n1\n']:
 try:model_animation(bad,'x.o3d');raise AssertionError('Unsupported binding was accepted')
 except ValueError:pass
print('Model animation order/sign, E450 reference, parent and pivot, unsupported rejection PASS')
lib=c.CDLL(ctypes.util.find_library('lua5.4'));lib.luaL_newstate.restype=c.c_void_p
lib.luaL_openlibs.argtypes=[c.c_void_p];lib.luaL_loadstring.argtypes=[c.c_void_p,c.c_char_p];lib.lua_pcallk.argtypes=[c.c_void_p,c.c_int,c.c_int,c.c_int,c.c_longlong,c.c_void_p];lib.lua_tolstring.argtypes=[c.c_void_p,c.c_int,c.c_void_p];lib.lua_tolstring.restype=c.c_char_p;lib.lua_close.argtypes=[c.c_void_p]
core=Path('core.lua').read_text()
mock='''local vars={WCU_probe=0,angle=0,DLC_ADA_native_deck_ang=90,DLC_ADA_native_deck_x=.3,DLC_ADA_native_deck_z=-.5};local t=0;local hk,ev,cb,log={}, {}, {}, {};local level=0;local speed=0
omsi={bus={file=function()return 'test.bus' end},body_frame=function()return 0,0,0,1,0,0,0,1,0,0,0,1 end,position=function()return 0,0,0,0 end,var=function(k)return vars[k] end,set_var=function(k,v) vars[k]=v;return true end,speed=function()return speed end,time=function()return t end,log=function(s)log[#log+1]=s;if s:find('WC stopped:',1,true)then error(s)end end,message=function()end,map={ground=function()return level end},input={hotkey=function(k,f)hk[k]=f end},on=function(k,f)ev[k]=f end,every=function(k,f)cb[k]=f end}
local function run(n,check)for i=1,n do t=t+.02;cb[.02]();if check then check()end end end
local function near(a,b,e)assert(type(a)=='number' and math.abs(a-b)<(e or .015),tostring(a)..' != '..tostring(b))end
'''
def run(prof,tail):
 L=lib.luaL_newstate();lib.luaL_openlibs(L);src=mock+'local PROFILE='+literal(prof)+'\nlocal POOL={{1}}\n'+core+'\n'+tail
 try:
  if lib.luaL_loadstring(L,src.encode()) or lib.lua_pcallk(L,0,0,0,0,None):
   raise RuntimeError(lib.lua_tolstring(L,-1,None))
 finally:lib.lua_close(L)
def step(name,xyz,frame='body',yaw=-90,action='move'):
 return dict(name=name,xyz=xyz,frame=frame,yaw=yaw,speed=.65,action=action,condition='none')
base=dict(bus='test.bus',styles=1,yaw=-90,door=dict(name=''),floor=dict(name=''),ground=dict(name=''),liftZ='',liftScale=1,liftOffset=0)
prof=dict(base,mode='ramp',start=[3,0,0],rampGeometry=dict(inner=[1,0,.5],outer=[1,0,1.5],width=.9,device=dict(mesh='ramp.o3d',chain=ramp)),board=[step('enter',[0,0,.5]),step('secure',[0,0,.5],action='secure')],alight=[step('unlock',[0,0,.5],action='unlock'),step('exit',[3,0,0],frame='ground',yaw=90)])
run(prof,'''local key=hk['Ctrl+Alt+Digit7'];local spawn=hk['Ctrl+Alt+Digit8'];spawn();near(vars.WCU_x,3);key();run(60);near(vars.WCU_x,3);assert(vars.WCU_visible==1) -- stowed blocks
 vars.angle=nil;key();run(60);near(vars.WCU_x,3) -- missing variable blocks
 vars.angle=120;key();local onRamp=false;local changed=false
 run(800,function()
  if vars.WCU_x>1.15 and vars.WCU_x<1.65 then
   local a=math.rad(vars.angle);local endx=1+math.sin(a);local endz=.5+math.cos(a);local expected=.5+(endz-.5)*(vars.WCU_x-1)/(endx-1)
   near(vars.WCU_z,expected,.025);assert(math.abs(vars.WCU_pitch)>8);onRamp=true
   if not changed then vars.angle=105;level=.5+math.cos(math.rad(105));changed=true end
  end
 end)
 assert(onRamp and changed);near(vars.WCU_x,0);near(vars.WCU_z,.5);assert(vars.WCU_visible==1);assert(log[#log]:find('Next: secure',1,true));run(200);near(vars.WCU_x,0)
 key();assert(log[#log]:find('Boarding complete',1,true));run(100);near(vars.WCU_x,0);key();run(100);near(vars.WCU_x,0)
 local outRamp=false;key();run(800,function()if vars.WCU_visible==1 and vars.WCU_x>1.15 and vars.WCU_x<1.65 then local a=math.rad(vars.angle);near(vars.WCU_z,.5+math.cos(a)*(vars.WCU_x-1)/math.sin(a),.025);outRamp=true end end);assert(outRamp and vars.WCU_visible==0)
''')
print('Dynamic animated ramp: stowed/missing var refused, one driver press crosses, live angle change, surface Z/pitch, reverse exit PASS')
# Independent second run with a different initial curb/angle.
run(prof,'''vars.angle=105;level=.5+math.cos(math.rad(105));local key=hk['Ctrl+Alt+Digit7'];hk['Ctrl+Alt+Digit8']();key();local seen=false;run(800,function()if vars.WCU_x>1.2 and vars.WCU_x<1.7 then near(vars.WCU_z,.5+math.cos(math.rad(105))*(vars.WCU_x-1)/math.sin(math.rad(105)),.025);seen=true end end);assert(seen);near(vars.WCU_x,0);near(vars.WCU_z,.5);assert(vars.WCU_visible==1)''')
print('Different initial curb height and deployed angle PASS')
deck=[.84,-2.525,.8619577+.6858];p=dict(base,mode='lift',start=[3.8,-2.525,.3619577],liftDevice=dict(mesh='ada_native_deck.o3d',chain=lift),board=[step('onto deck',deck,'lift'),step('inside',[0,-2.525,.8619577]),step('secure',[0,-2.525,.8619577],action='secure')],alight=[step('unlock',[0,-2.525,.8619577],action='unlock'),step('onto deck',deck,'lift'),step('exit',[3.8,-2.525,0],'ground',yaw=90)])
run(p,'''level=.3619577;local key=hk['Ctrl+Alt+Digit7'];hk['Ctrl+Alt+Digit8']();key();run(600);near(vars.WCU_x,1.8258);near(vars.WCU_y,2.525);near(vars.WCU_z,.3619577);run(100);near(vars.WCU_x,1.8258)
 vars.DLC_ADA_native_deck_z=0;vars.DLC_ADA_native_deck_x=.1;run(50);near(vars.WCU_x,1.6258);near(vars.WCU_z,.8619577);key();run(600);near(vars.WCU_x,0);key();key();key();run(600);near(vars.WCU_x,1.6258);near(vars.WCU_z,.8619577)
 vars.DLC_ADA_native_deck_x=.3;vars.DLC_ADA_native_deck_z=-.5;run(50);near(vars.WCU_x,1.8258);near(vars.WCU_z,.3619577);key();run(600);assert(vars.WCU_visible==0)''')
print('Lift binding without manual height/scale: E450 XYZ movement, waiting/boarding/alighting PASS')
