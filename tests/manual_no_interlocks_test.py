"""Synthetic export test and Lua 5.4 state-machine test (Linux liblua). Not an in-game test."""
import tempfile, ctypes as c, ctypes.util
from pathlib import Path
import prepare as a, universal as u
from unittest.mock import patch
with tempfile.TemporaryDirectory() as td:
 r=Path(td);root=r/'game';v=root/'Vehicles'/'Example';(v/'Model').mkdir(parents=True);h=root/'Humans'/'aXYZ'/'person.hum';h.parent.mkdir(parents=True);h.touch();(v/'test.bus').write_text('[model]\nModel\\test.cfg\n[varnamelist]\n1\nold.txt\n');(v/'Model/test.cfg').write_text('[mesh]\noriginal.o3d\n');out=r/'export';out.mkdir()
 rule=dict(name='door',value=1,tol=.01);prof=dict(mode='ramp',door=rule,ground=dict(name='ramp',value=1,tol=.01),floor=rule,points=[[2,0,0],[1.5,0,0],[1,0,.3],[0,0,.3]],bayYaw=0,yaw=-90,liftZ='',liftScale=1,liftOffset=0)
 prof['start']=[2,0,0];prof['board']=[dict(name='enter',action='move',xyz=[0,0,0],yaw=0,speed=.4,frame='body',condition='ground'),dict(name='secure',action='secure',xyz=[0,0,0],yaw=0,speed=.4,frame='body',condition='door')];prof['alight']=[dict(prof['board'][1],action='unlock'),dict(prof['board'][0],xyz=[2,0,0])];
 with patch.object(a,'load_human',return_value=(a.chair(),[{}])):
  n,skips=u.export(root,v/'test.bus',prof,[h],{},out)
 assert n==1 and not skips and not list(v.glob('*WCU*'));assert len(list((out/'OpenOMSI/plugins').glob('*.lua')))==1
 assert '[varnamelist]\n2\nold.txt\nWCU_' in next((out/'OMSI2/Vehicles/Example').glob('*.bus')).read_text()
 print('Synthetic export PASS')
libname=ctypes_name=ctypes_util=ctypes_unused=None
lib=c.CDLL(ctypes.util.find_library('lua5.4'));lib.luaL_newstate.restype=c.c_void_p;L=lib.luaL_newstate();lib.luaL_openlibs.argtypes=[c.c_void_p];lib.luaL_openlibs(L);lib.luaL_loadstring.argtypes=[c.c_void_p,c.c_char_p];lib.lua_pcallk.argtypes=[c.c_void_p,c.c_int,c.c_int,c.c_int,c.c_longlong,c.c_void_p];lib.lua_tolstring.argtypes=[c.c_void_p,c.c_int,c.c_void_p];lib.lua_tolstring.restype=c.c_char_p
mock='''local vars={WCU_probe=0,door=1,ramp=1,floor=0,height=0};local t=0;local hk,ev,cb={}, {}, {};omsi={bus={file=function()return 'test.bus' end},var=function(k)return vars[k] end,set_var=function(k,v) vars[k]=v;return true end,speed=function()return 0 end,time=function()return t end,log=function()end,message=function()end,input={hotkey=function(k,f)hk[k]=f end},on=function(k,f)ev[k]=f end,every=function(k,f)cb[k]=f end};local function run(n) for i=1,n do t=t+.1;cb[.02]() end end\n'''
for mode in ['ramp','lift']:
 def step(name,x,z,action='move',frame='body',condition='ground'):
  return dict(name=name,action=action,xyz=[x,0,z],yaw=0,speed=.4,frame=frame,condition=condition)
 prof.update(mode=mode,bus='test.bus',styles=1,floor=dict(name='floor',value=1,tol=.01),liftZ='height',start=[2,0,0],yaw=0)
 prof['board']=[step('approach',1.5,0),step('deck',1,0,frame='lift' if mode=='lift' else 'body'),step('bay',0,.3,condition='floor' if mode=='lift' else 'ground'),step('secure',0,.3,'secure',condition='door')]
 prof['alight']=[step('unlock',0,.3,'unlock',condition='door'),step('deck',1,0,frame='lift' if mode=='lift' else 'body',condition='floor' if mode=='lift' else 'ground'),step('exit',2,0)]
 prof['door']['name']='';prof['ground']['name']='';prof['floor']['name']=''
 core=Path('core.lua').read_text();tail="""
 local key=hk['Ctrl+Alt+Digit7'];hk['Ctrl+Alt+Digit8']();assert(vars.WCU_visible==1);run(100);assert(vars.WCU_x==2)
 vars.door=0;vars.ramp=0;vars.floor=0
 key();run(10);key();run(100);assert(math.abs(vars.WCU_x-1.5)<.01);run(100);assert(vars.WCU_x==1.5)
 key();run(100);assert(vars.WCU_x==1)
 """
 if mode=='lift':tail+="vars.floor=0;vars.height=.3;run(100);assert(vars.WCU_z==.3 and vars.WCU_x==1);"
 tail+="key();run(100);assert(vars.WCU_x==0);run(100);assert(vars.WCU_visible==1);key();key();run(100);assert(vars.WCU_x==0);key();run(100);assert(vars.WCU_x==1);"
 if mode=='lift':tail+="vars.height=0;vars.floor=0;run(100);assert(vars.WCU_x==1 and vars.WCU_z==0);"
 tail+="run(100);assert(vars.WCU_visible==1);key();run(100);assert(vars.WCU_visible==0)"
 src=mock+'local PROFILE='+u.literal(prof)+'\nlocal POOL={{1}}\n'+core+tail
 if lib.luaL_loadstring(L,src.encode()) or lib.lua_pcallk(L,0,0,0,0,None):raise RuntimeError(lib.lua_tolstring(L,-1,None))
 print(mode+' manual one-step boarding/secure/unlock/alighting PASS')
