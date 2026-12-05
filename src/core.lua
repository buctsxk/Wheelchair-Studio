-- Beta 1.0 wheelchair core: multiple riders, one active transfer. Generated PROFILE and POOL precede this file.
local p, enabled, chance, maximum, first, seen, trip, count = nil,false,5,3,false,{},nil,0
local settings={avoid=true,align=true}
-- Beta 1.0: pre-arrival spawn + stationary approach to configured start.
local spawnPlans={}
local riderSerial=0
local APPROACH_RADIUS,NO_NEW_SPAWN_RADIUS=200,25
local function vec(x,y,z) return {x,y,z} end
local function dot(a,b) return a[1]*b[1]+a[2]*b[2]+a[3]*b[3] end
local function add(a,b) return vec(a[1]+b[1],a[2]+b[2],a[3]+b[3]) end
local function sub(a,b) return vec(a[1]-b[1],a[2]-b[2],a[3]-b[3]) end
local function mul(a,k) return vec(a[1]*k,a[2]*k,a[3]*k) end
local function cross(a,b) return vec(a[2]*b[3]-a[3]*b[2],a[3]*b[1]-a[1]*b[3],a[1]*b[2]-a[2]*b[1]) end
local function frame()
 if type(omsi.body_frame)~='function' then
  if type(omsi.position)~='function' then return nil end
  local x,y,z,h=omsi.position(); if not h then return nil end
  local pitch,bank=0,0
  if type(omsi.bus.orientation)=='function' then
   local oh,op,ob=omsi.bus.orientation()
   if type(oh)~='number' or type(op)~='number' or type(ob)~='number' then return nil end
   h,pitch,bank=oh,op,ob
  else return nil end
  local a,b,c=math.rad(h),math.rad(pitch),math.rad(bank)
  local r0=vec(math.cos(a),-math.sin(a),0)
  local f0=vec(math.sin(a),math.cos(a),0)
  local f=add(mul(f0,math.cos(b)),vec(0,0,math.sin(b)))
  local u0=add(mul(f0,-math.sin(b)),vec(0,0,math.cos(b)))
  local r=add(mul(r0,math.cos(c)),mul(u0,-math.sin(c)))
  local u=add(mul(r0,math.sin(c)),mul(u0,math.cos(c)))
  return {o=vec(x,y,z),r=r,f=f,u=u}
 end
 local x,y,z,rx,ry,rz,fx,fy,fz,ux,uy,uz=omsi.body_frame()
 if not uz then return nil end
 return {o=vec(x,y,z),r=vec(rx,ry,rz),f=vec(fx,fy,fz),u=vec(ux,uy,uz)}
end
local function toWorld(f,p) return add(f.o,add(mul(f.r,p[1]),add(mul(f.f,p[2]),mul(f.u,p[3])))) end
local function toLocal(f,p) local d=sub(p,f.o);return vec(dot(d,f.r),dot(d,f.f),dot(d,f.u)) end
local function asText(v) return string.format('%.3f %.3f %.3f',v[1],v[2],v[3]) end

local function ground(p) if not omsi.map or not omsi.map.ground then return nil end;local z=omsi.map.ground(p[1],p[2]);if type(z)=="number" then return z end end
local function scenery(x,y,z,stopId,radius)
 local out={}
 if not settings.avoid or not omsi.map or type(omsi.map.objects_near)~='function' then return out end
 local ok,objects=pcall(omsi.map.objects_near,x,y,radius)
 if not ok or type(objects)~='table' then return out end
 for _,o in ipairs(objects) do
  if tostring(o.id)~=tostring(stopId) and type(o.x)=='number' and type(o.y)=='number' and type(o.z)=='number' and math.abs(o.z-z)<1.5 then
   local name=string.lower(tostring(o.name or '')..' '..tostring(o.file or '')..' '..tostring(o.path or '')..' '..tostring(o.type or ''))
   local shelter=name:find('shelter',1,true) or name:find('wartehalle',1,true) or name:find('busstop',1,true) or name:find('bus_stop',1,true)
   local r=shelter and 2.1 or .95
   out[#out+1]={x=o.x,y=o.y,r=r,id=o.id}
  end
 end
 return out
end
local function segmentClear(a,b,objects)
 local dx,dy=b[1]-a[1],b[2]-a[2];local l=dx*dx+dy*dy
 for _,o in ipairs(objects) do
  local t=l>1e-9 and math.max(0,math.min(1,((o.x-a[1])*dx+(o.y-a[2])*dy)/l)) or 0
  if (a[1]+t*dx-o.x)^2+(a[2]+t*dy-o.y)^2<o.r^2 then return false,o.id end
 end
 return true
end
-- Read-only native waiting people; never create or modify native NPCs.
local function waitingAnchor(n)
 local people={}
 if omsi.people and type(omsi.people.list)=='function' then
  local ok,ps=pcall(omsi.people.list,250);if ok and type(ps)=='table' then people=ps end
 end
 local nearbyStops={}
 if omsi.map and type(omsi.map.stops)=='function' then local ok,st=pcall(omsi.map.stops);if ok and type(st)=='table' then nearbyStops=st end end
 local function nearbyReference(p,d)
  if d>8 or #nearbyStops==0 then return false end
  local found=false
  for _,st in ipairs(nearbyStops) do
   if type(st.x)=='number' and type(st.y)=='number' then
    if tostring(st.id)==tostring(n.id) then found=true
    elseif (st.x-p.x)^2+(st.y-p.y)^2<=(d+1)^2 then return false end
   end
  end
  return found
 end
 local candidates={};local same,range,height=0,0,0;local states,nearStops={},{}
 for _,p in ipairs(people) do
  if not p.aboard and type(p.x)=='number' and type(p.y)=='number' and (p.x-n.x)^2+(p.y-n.y)^2<=22^2 then
   local key=tostring(p.state);states[key]=(states[key] or 0)+1
   if p.state=='waiting' then nearStops[tostring(p.stop)]=true end
  end
  if (p.state=='waiting' or p.state=='standing' or p.state=='to_bus') and not p.aboard and not p.ai_bus and type(p.x)=='number' and type(p.y)=='number' and type(p.z)=='number' then
   local dx,dy=p.x-n.x,p.y-n.y;local d=math.sqrt(dx*dx+dy*dy)
   local exact=tostring(p.stop)==tostring(n.id)
   if exact or (p.state=='waiting' and nearbyReference(p,d)) then
    same=same+1
    if d<.65 or d>22 then range=range+1
    elseif math.abs(p.z-n.z)>3 then height=height+1
    else candidates[#candidates+1]={p=p,d=d,dx=dx,dy=dy,exact=exact} end
   end
  end
 end
 table.sort(candidates,function(a,b) return a.d<b.d end)
 local best,bestScore,bestWhy,bestFacing
 local objects=scenery(n.x,n.y,n.z,n.id,27)
 local crowded,geometryRejected,slope,levelRejected,obstacleRejected=0,0,0,0,0
 for _,v in ipairs(candidates) do
  local p=v.p;local ux,uy=v.dx/v.d,v.dy/v.d
  local pg=ground(vec(p.x,p.y,p.z))
  for _,off in ipairs({{-.45,.85},{-.45,-.85},{-.65,.65},{-.65,-.65},{-.25,.85},{-.25,-.85},{0,.85},{0,-.85},{-.45,1.10},{-.45,-1.10},{0,1.35},{0,-1.35}}) do
   local q=vec(p.x+ux*off[1]-uy*off[2],p.y+uy*off[1]+ux*off[2],p.z+.02)
   local g=ground(q);local clear=true
   for _,other in ipairs(people) do
    if not other.aboard and type(other.x)=='number' and type(other.y)=='number' and type(other.z)=='number' and math.abs(other.z-p.z)<1 and (other.x-q[1])^2+(other.y-q[2])^2<.65^2 then clear=false;break end
   end
   local vx,vy=n.x-q[1],n.y-q[2];local distance=math.sqrt(vx*vx+vy*vy)
   local reliable=pg and math.abs(pg-p.z)<=.45
   local source=nil
   if not clear then crowded=crowded+1
   elseif distance<.65 or distance<v.d-.75 or distance>v.d+.65 then geometryRejected=geometryRejected+1
   elseif reliable then
    if not g or math.abs(g-pg)>.12 then slope=slope+1
    else q[3]=math.max(g,p.z+(g-pg))+.02;source='terrain+NPC' end
   elseif pg and math.abs(pg-p.z)>.45 then
    -- Elevated deck: terrain beneath the road is not the pedestrian surface.
    -- Stay close to a same-stop NPC and never snap to lower terrain.
    if g and math.abs(g-pg)<=.25 and math.abs(off[2])<=1.35 then q[3]=p.z+.02;source='elevated NPC'
    elseif not g and math.abs(off[2])<=.85 then q[3]=p.z+.02;source='NPC missing terrain'
    else slope=slope+1 end
   elseif math.abs(off[2])<=.85 then q[3]=p.z+.02;source='NPC missing terrain'
   else slope=slope+1 end
   if source and math.abs(q[3]-n.z)>3 then source=nil;levelRejected=levelRejected+1 end
   if source then
    -- Prefer the stop-facing side of an actual waiting NPC. Reject obstacles,
    -- rather than merely penalising a position that intersects a shelter.
    local clear=segmentClear(q,q,objects)
    if clear then
     local from=vec(p.x,p.y,p.z)
     -- Ignore footprints already covering the native NPC for this short side-step;
     -- the destination itself must nevertheless be clear.
     local crossing={}
     for _,o in ipairs(objects) do if (from[1]-o.x)^2+(from[2]-o.y)^2>=o.r^2 then crossing[#crossing+1]=o end end
     clear=segmentClear(from,q,crossing)
    end
    local score=distance+math.abs(off[2])*.2+(source=='terrain+NPC' and 0 or 2)+(v.exact and 0 or 100)
    if not clear then obstacleRejected=obstacleRejected+1 end
    if clear and (not bestScore or score<bestScore) then
     best,bestScore,bestFacing=q,score,vec(vx/distance,vy/distance,0)
     bestWhy='NPC '..tostring(p.id)..' at '..asText(vec(p.x,p.y,p.z))..' source='..source..' ground='..tostring(g)..' npcGround='..tostring(pg)..' spawnZ='..tostring(q[3])..' facing='..asText(bestFacing)..' offset='..off[1]..','..off[2]
    end
   end
  end
 end
 if best then return best,bestWhy,bestFacing end
 -- Experimental empty-stop fallback. Lane distances are a heuristic, not a sidewalk mesh query.
 local function laneDist(x,y)
  if not omsi.map or type(omsi.map.lane)~='function' then return nil end
  local ok,l=pcall(omsi.map.lane,x,y);if ok and type(l)=='table' and type(l.distance)=='number' and l.distance>=0 then return l.distance end
 end
 local baseLane=laneDist(n.x,n.y)
 if baseLane and baseLane<=12 then
  for _,radius in ipairs({1.25,2,3,4,5}) do
   for j=0,15 do
    local a=j*math.pi/8;local dx,dy=math.cos(a),math.sin(a)
    local q=vec(n.x+radius*dx,n.y+radius*dy,n.z)
    local z=ground(q);local ld=laneDist(q[1],q[2])
    -- Prefer moving away from the lane, never across it to the opposite side.
    if z and ld and ld>=2.8 and ld<=10 and ld>=baseLane-.25 and math.abs(z-n.z)<=.45 and segmentClear(q,q,objects) then
     local clear=true
     for _,off in ipairs({{.45,.35},{.45,-.35},{-.45,.35},{-.45,-.35},{0,0}}) do
      local x,y=q[1]+off[1],q[2]+off[2];local g=ground(vec(x,y,z));local l=laneDist(x,y)
      if not g or math.abs(g-z)>.12 or not l or l<2.2 then clear=false;break end
     end
     if clear then for k=1,4 do
      local l=laneDist(n.x+radius*dx*k/4,n.y+radius*dy*k/4)
      if not l or l<baseLane-.4 then clear=false;break end
     end end
     if clear then for _,other in ipairs(people) do
      if not other.aboard and type(other.x)=='number' and type(other.y)=='number' and type(other.z)=='number' and math.abs(other.z-z)<1 and (other.x-q[1])^2+(other.y-q[2])^2<.8^2 then clear=false;break end
     end end
     local score=radius+math.abs(ld-math.max(3.5,baseLane+.5))*.4+math.abs(z-n.z)*2
     if clear and (not bestScore or score<bestScore) then
      q[3]=z+.02;best,bestScore,bestFacing=q,score,vec(-dx,-dy,0)
      bestWhy='ground/lane fallback lane='..string.format('%.2f',ld)..' anchor='..asText(q)
     end
    end
   end
  end
 end
 if best then return best,bestWhy,bestFacing end
 local stateText,stopText={},{};for k,v in pairs(states) do stateText[#stateText+1]=k..':'..v end;for k in pairs(nearStops) do stopText[#stopText+1]=k end;table.sort(stateText);table.sort(stopText)
 return nil,string.format('no clear same-stop waiting NPC; same=%d candidates=%d range=%d NPCheight=%d crowded=%d geometry=%d slope=%d level=%d obstacle=%d objects=%d stop=%s nearbyStates=%s nearbyWaitingStops=%s',same,#candidates,range,height,crowded,geometryRejected,slope,levelRejected,obstacleRejected,#objects,tostring(n.id),table.concat(stateText,','),table.concat(stopText,','))
end

local defaultKeys={calibration_start="Ctrl+Alt+F6",calibration_scan="Ctrl+Alt+F7",calibration_cycle="Ctrl+Alt+F8",calibration_confirm="Ctrl+Alt+F9",spawn="Ctrl+Alt+Digit8",action="Ctrl+Alt+Digit7",reset="Ctrl+Alt+Digit4",settings="Ctrl+Alt+F10",release_mouse="Ctrl+Alt+F11"}
local function keyFor(k) return (PROFILE.hotkeys and PROFILE.hotkeys[k]) or defaultKeys[k] end
local function keyLabel(k) return (keyFor(k):gsub("Digit", "")) end
local function note(s) omsi.log('[WC Universal] '..s);omsi.message(s,4) end
local function active() local s=(omsi.bus.file() or ''):lower():gsub('\\','/');return s:sub(-#PROFILE.bus)==PROFILE.bus and omsi.var('WCU_probe')~=nil end
local R9=PROFILE.r9==true
if R9 then enabled=true end
local bays=PROFILE.bays or {{board=PROFILE.board,alight=PROFILE.alight}}
local passengers={}
local slotCount=R9 and #bays*2 or 1
local slot,selected=1,nil
local function varname(k,i) if R9 and i>1 and k~='WCU_probe' then return 'WCU_b'..i..'_'..k:sub(5) end;return k end
local function v(k,x) k=varname(k,slot); if not omsi.set_var(k,x) then error('Cannot write '..k) end end
local function match(r) if not r or not r.name or r.name=='' then return true end;local x=omsi.var(r.name);return type(x)=='number' and math.abs(x-r.value)<=r.tol end
local function ready(r) return math.abs(omsi.speed())<.05 and match(PROFILE.door) and match(r) end
local function visible(on) v('WCU_visible',on and 1 or 0);for i=1,PROFILE.styles do v('WCU_style'..i,on and p and p.style==i and 1 or 0) end end
local function wheelMotion(old,oldYaw,q,yaw)
 if not R9 or not p then return end
 local dx,dy,dz=q[1]-old[1],q[2]-old[2],q[3]-old[3]
 local t=math.rad(oldYaw or 0);local sign=(dx*math.sin(t)+dy*math.cos(t))<0 and -1 or 1
 local dist=sign*math.sqrt(dx*dx+dy*dy+dz*dz);local turn=math.rad(((yaw or 0)-(oldYaw or 0)+180)%360-180)
 p.wheels=p.wheels or {0,0};p.wheels[1]=(p.wheels[1]+math.deg((dist+.285*turn)/.30))%360;p.wheels[2]=(p.wheels[2]+math.deg((dist-.285*turn)/.30))%360
 v('WCU_wheelL',p.wheels[1]);v('WCU_wheelR',p.wheels[2])
end
local function pose(q,yaw,pitch) v('WCU_x',q[1]);v('WCU_y',-q[2]);v('WCU_z',q[3]);v('WCU_yaw',yaw or 0);v('WCU_pitch',pitch or 0);v('WCU_roll',0) end
local function clear() if active() then visible(false) end;if R9 then passengers[slot]=nil;if selected==slot then selected=nil end end;p=nil end
local function hasPassengers() if not R9 then return p~=nil end;return next(passengers)~=nil end
local function freeSlots() local out={} for i=1,slotCount do if not passengers[i] then out[#out+1]=i end end;return out end
local function useSlot(i) slot=i;p=passengers[i] end
local function availableBays()
 local used={};for _,q in pairs(passengers) do if q.bay then used[q.bay]=true end end
 local out={};for i=1,#bays do if not used[i] then out[#out+1]=i end end;return out
end
local function waitingCapacity(stopNo)
 local waiting,leaving,occupied=0,0,0
 for _,q in pairs(passengers) do if q.state=='WAIT' and not q.bay then waiting=waiting+1 else occupied=occupied+1;if q.due or (stopNo and q.locked and q.dest and q.dest<=stopNo) then leaving=leaving+1 end end end
 return math.max(0,#bays-occupied+leaving-waiting)
end
local function showAllHidden() local prev=slot;for i=1,slotCount do slot=i;visible(false) end;slot=prev end
local calibrated=not PROFILE.calibrationRequired
local function spawn(dest,anchor,stopId,stopNo,waitIndex,facing,originName,destName) if not calibrated then note('Calibrate device first: '..keyLabel('calibration_start')..', '..keyLabel('calibration_scan')..', '..keyLabel('calibration_confirm'));return false end;if not active() or (math.abs(omsi.speed())>.05 and not (R9 and anchor and stopNo)) then return false end;if R9 then local free=freeSlots();if #free==0 or waitingCapacity(stopNo)==0 then return false end;useSlot(free[math.random(#free)]) elseif p then return false end;local g=POOL[math.random(#POOL)];p={state='WAIT',phase='in',i=1,yaw=PROFILE.yaw,q={table.unpack(PROFILE.start)},style=g[math.random(#g)],dest=dest,last=omsi.time()};local f=frame();if anchor and f then p.world=anchor;p.q=toLocal(f,anchor);p.stopId=stopId;p.stopNo=stopNo;p.waitIndex=waitIndex elseif f and settings.align then local w=toWorld(f,p.q);local z=ground(w);if z and math.abs(z-w[3])<.7 then w[3]=z+.02;p.world=w;p.q=toLocal(f,w) end end;if R9 then
  -- Give waiting models distinct visible positions; shared approach starts at the selected passenger.
  local f=frame();if f then
   local base=p.world or toWorld(f,p.q);local chosen=nil
   for j=0,slotCount*2 do
    local w=add(base,mul(f.f,(j%2==0 and 1 or -1)*math.ceil(j/2)*1.1));local z=ground(w)
    if j==0 or (z and math.abs(z-base[3])<.20) then
     if j~=0 and z and math.abs(z-base[3])<.20 then w[3]=base[3] end
     local occupied=false;for _,other in pairs(passengers) do if other.world and dot(sub(other.world,w),sub(other.world,w))<.85^2 then occupied=true;break end end
     if not occupied and (j==0 or segmentClear(w,w,scenery(w[1],w[2],w[3],stopId,15))) then chosen=w;break end
    end
   end
   if not chosen then p=nil;return false end;p.world=chosen;p.q=toLocal(f,chosen)
   if stopNo then
    local a=math.rad(PROFILE.yaw);p.waitForward=facing or add(mul(f.r,math.sin(a)),mul(f.f,math.cos(a)))
    p.yaw=math.deg(math.atan(dot(p.waitForward,f.r),dot(p.waitForward,f.f)))
   end
  end
 else p.bay=slot end;p.trip=trip;p.wheels={0,0};riderSerial=riderSerial+1;p.riderId=riderSerial;p.originName=originName;p.destName=destName;if R9 then passengers[slot]=p;v('WCU_wheelL',0);v('WCU_wheelR',0) end;pose(p.q,p.yaw,0);visible(true);if R9 then omsi.log('[WC Universal] Rider '..p.riderId..' generated origin='..tostring(originName or stopNo or 'manual')..' destination='..tostring(destName or dest or 'manual')..' destinationNo='..tostring(dest)) end;note(R9 and 'Wheelchair waiting: click passenger after ordinary boarding/alighting' or 'Wheelchair waiting: open door, deploy device, '..keyLabel('action'));return true end
-- A driver command starts exactly one configured action. No automatic chaining.
local function heading(a,b) return (b-a+180)%360-180 end
-- Compile origin matrices from model.cfg in the editor. Evaluate live values in the
-- same model-space order/sign as OpenOMSI src/anim.rs. No private mesh API is assumed.
local animValues,animLast={},nil
local function deviceChains()
 return {PROFILE.liftDevice or false,(PROFILE.rampGeometry and PROFILE.rampGeometry.device) or false}
end
local function sampleDevice(now)
 local dt=animLast and math.max(0,math.min(.2,now-animLast)) or 0;animLast=now
 for _,dev in ipairs(deviceChains()) do if dev then
  for _,a in ipairs(dev.chain) do
   local n=omsi.var(a.name)
   if type(n)~='number' or n~=n or math.abs(n)==math.huge then animValues[a]=nil
   else
    local dest=n*a.scale+(a.offset or 0);local old=animValues[a]
    if old~=nil then
     if (a.delay or 0)>0 then dest=old+(dest-old)*math.min(1,dt*a.delay) end
     if (a.maxSpeed or 0)>0 then local d=dt*a.maxSpeed;dest=old+math.max(-d,math.min(d,dest-old)) end
    end
    animValues[a]=dest
   end
  end
 end end
end
local function devicePoint(dev,point)
 local q=vec(table.unpack(point))
 for _,a in ipairs(dev.chain) do
  local n=animValues[a];if n==nil then return nil end
  if a.kind=='trans' then q=add(q,mul(a.axis,n))
  else
   local t=math.rad(-n);local d=sub(q,a.origin);local c=math.cos(t)
   q=add(a.origin,add(mul(d,c),add(mul(cross(a.axis,d),math.sin(t)),mul(a.axis,dot(a.axis,d)*(1-c)))))
  end
 end
 return q
end
-- Live calibration. Candidates originate in the local model.cfg, never guessed variable names.
local calibration=nil
local selectedCandidate=nil
local floorZ=nil
-- Native cabin path points are in vehicle-local metres. Select the door
-- corresponding to the calibrated device, then its inward connected node.
local function nativeDoor(ref)
 if not ref then return nil end
 local best,dist=nil,math.huge
 for _,d in ipairs(PROFILE.cabinDoors or {}) do
  local a=d.door;local dx,dy=a[1]-ref[1],a[2]-ref[2]
  local cost=dx*dx+dy*dy
  if cost<dist then best=d;dist=cost end
 end
 if not best or dist>2.5^2 then return nil end
 return best
end
local function nativeFloor(ref)
 local best=nativeDoor(ref);if not best then return nil end
 local a=best.door;local side=a[1]>=0 and 1 or -1
 local chosen,score=nil,math.huge
 for _,b in ipairs(best.neighbors or {}) do
  local inward=(a[1]-b[1])*side;local dy=b[2]-a[2];local dz=b[3]-a[3]
  local len=math.sqrt(inward*inward+dy*dy)
  if inward>.12 and len<=2.5 and math.abs(dz)<=.35 then
   local cost=len+math.abs(dy)*.35
   if cost<score then chosen=b;score=cost end
  end
 end
 local z=(chosen or a)[3]
 omsi.log(string.format('[WC Universal] Native cabin floor Z=%.4f (door path %s, %s)',z,tostring(best.index),chosen and 'inward node' or 'door node'))
 return z
end
-- Native paths are local to the body. Door nodes are excluded from ordinary cabin routing.
local function xyDist(a,b) return math.sqrt((a[1]-b[1])^2+(a[2]-b[2])^2) end
local graph=PROFILE.cabinGraph
local doorSet={};if graph then for _,i in ipairs(graph.doors) do doorSet[i]=true end end
local function projectEdge(q,a,b)
 local dx,dy=b[1]-a[1],b[2]-a[2];local l=dx*dx+dy*dy
 local t=l>1e-9 and math.max(0,math.min(1,((q[1]-a[1])*dx+(q[2]-a[2])*dy)/l)) or 0
 return add(a,mul(sub(b,a),t)),t
end
local function nearestAisle(q)
 if not graph then return nil end
 local best,dist=nil,math.huge
 for _,e in ipairs(graph.links) do
  if not doorSet[e[1]] and not doorSet[e[2]] then
   local a,b=graph.points[e[1]],graph.points[e[2]]
   local v,t=projectEdge(q,a,b);local d=xyDist(q,v)
   if d<dist then best={q=v,a=e[1],b=e[2],t=t};dist=d end
  end
 end
 return best
end
local function cabinHeight(q)
 local a=nearestAisle(q);return a and a.q[3] or floorZ
end
local function deckPoint(d)
 -- Preserve the already game-tested EN92 deck correction only for that exact mesh/vehicle.
 if PROFILE.bus:lower():find('en92',1,true) and d.mesh:lower():match('hublift_2%.o3d$') then
  return {d.center[1]-.12,d.center[2],d.center[3]+.002}
 end
 return d.center
end
local function deckCandidate(d)
 if PROFILE.bus:lower():find('en92',1,true) then return d.mesh:lower():match('hublift_2%.o3d$')~=nil end
 return true
end
local function cabinPath(from,to)
 if not graph then return {} end
 local u,v=nearestAisle(from),nearestAisle(to)
 if not u or not v then return nil end
 local pts=graph.points;local n=#pts;local start,goal=n+1,n+2;local adj={}
 for i=1,n+2 do adj[i]={} end
 local function link(i,j,w) adj[i][#adj[i]+1]={j,w};adj[j][#adj[j]+1]={i,w} end
 for _,e in ipairs(graph.links) do if not doorSet[e[1]] and not doorSet[e[2]] then link(e[1],e[2],xyDist(pts[e[1]],pts[e[2]])) end end
 for _,pair in ipairs({{start,u},{goal,v}}) do local i,e=pair[1],pair[2];link(i,e.a,xyDist(e.q,pts[e.a]));link(i,e.b,xyDist(e.q,pts[e.b])) end
 if (u.a==v.a and u.b==v.b) or (u.a==v.b and u.b==v.a) then link(start,goal,xyDist(u.q,v.q)) end
 local dist,prev,done={[start]=0},{},{}
 for _=1,n+2 do
  local k,best=nil,math.huge;for i,d in pairs(dist) do if not done[i] and d<best then k,best=i,d end end
  if not k or k==goal then break end;done[k]=true
  for _,e in ipairs(adj[k]) do local x=best+e[2];if x<(dist[e[1]] or math.huge) then dist[e[1]]=x;prev[e[1]]=k end end
 end
 if not dist[goal] then return nil end
 local route={v.q};local k=prev[goal]
 while k and k~=start do table.insert(route,1,pts[k]);k=prev[k] end
 table.insert(route,1,u.q);return route
end
local function doorConnection(ref)
 local d=nativeDoor(ref);if not d then return nil end
 local best,dist=nil,math.huge
 for _,q in ipairs(d.neighbors or {}) do
  local a=nearestAisle(q)
  if a then local cost=xyDist(q,a.q)+xyDist(q,d.door)*.1;if cost<dist then best,dist=q,cost end end
 end
 return d.door,best
end
local function readCandidate(dev,point)
 local q=vec(table.unpack(point))
 for _,a in ipairs(dev.chain) do
  local v=omsi.var(a.name);if type(v)~='number' or v~=v or math.abs(v)==math.huge then return nil end
  local n=v*a.scale+(a.offset or 0)
  if a.kind=='trans' then q=add(q,mul(a.axis,n)) else
   local t=math.rad(-n);local d=sub(q,a.origin);local c=math.cos(t)
   q=add(a.origin,add(mul(d,c),add(mul(cross(a.axis,d),math.sin(t)),mul(a.axis,dot(a.axis,d)*(1-c)))))
  end
 end
 return q
end
local function candidateById(id)
 return (PROFILE.calibrationCandidates or {})[id]
end
local function applyCandidate(id)
 local d=candidateById(id);if not d or (PROFILE.mode=='lift' and not deckCandidate(d)) then return false end
 if PROFILE.mode=='ramp' then PROFILE.rampGeometry={inner=d.inner,outer=d.outer,width=d.width,device=d}
 else PROFILE.liftDevice=d;PROFILE.liftZ='' end
 floorZ=nil
 calibrated=true;selectedCandidate=id;animValues={};animLast=nil;return true
end
local function calibrationPath()
 return 'WCU_calibration_'..PROFILE.bus:gsub('[^%w]','_')..'_'..(PROFILE.calibrationSignature or 'test')..'.txt'
end
local function candidateKey(d)
 local parts={d.mesh,tostring(d.estimated or false),asText(d.center)}
 for _,a in ipairs(d.chain or {}) do parts[#parts+1]=a.name;parts[#parts+1]=a.kind;parts[#parts+1]=asText(a.origin);parts[#parts+1]=asText(a.axis) end
 return table.concat(parts,'|')
end
local function persistCandidate(id)
 local d=candidateById(id)
 local record={key=candidateKey(d),mesh=d.mesh,estimated=d.estimated==true,scale=d.chain[1].scale,offset=d.chain[1].offset or 0}
 if omsi.storage and omsi.storage.set then
  local ok=pcall(function()omsi.storage.set('device_calibration',record);omsi.storage.save() end);if ok then return true end
 end
 if R9 then return false end
 if not io or type(io.open)~='function' then return false end
 local ok,res=pcall(function() local f=io.open(calibrationPath(),'w');if not f then return false end;f:write(tostring(id),'\n',d.mesh,'\n',tostring(record.scale),'\n',tostring(record.offset),'\n');f:close();return true end)
 return ok and res==true
end
local function restoreCandidate()
 if not PROFILE.calibrationRequired then return end
 calibrated=false;selectedCandidate=nil
 if omsi.storage and omsi.storage.get then
  local ok,r=pcall(omsi.storage.get,'device_calibration');if ok and type(r)=='table' then
   for id,d in ipairs(PROFILE.calibrationCandidates or {}) do if candidateKey(d)==r.key then
    if d.estimated then if type(r.scale)~='number' or type(r.offset)~='number' or math.abs(r.scale)~=math.abs(d.chain[1].scale) or r.offset~=r.offset or math.abs(r.offset)>1e5 then return end;d.chain[1].scale=r.scale;d.chain[1].offset=r.offset end
    applyCandidate(id);return
   end end
  end
 end
 if R9 then return end
 if not io or type(io.open)~='function' then return end
 local ok,id,mesh,scale,offset=pcall(function()local f=io.open(calibrationPath(),'r');if not f then return end;local i=tonumber(f:read('*l'));local m=f:read('*l');local sc=tonumber(f:read('*l'));local of=tonumber(f:read('*l'));f:close();return i,m,sc,of end)
 if ok and id and candidateById(id) and candidateById(id).mesh==mesh then
  local d=candidateById(id);if d.estimated then if not scale or not offset or math.abs(scale)~=math.abs(d.chain[1].scale) then return end;d.chain[1].scale=scale;d.chain[1].offset=offset end
  applyCandidate(id)
 end
end
local function snapshotCandidate(d)
 local out={}
 for i,a in ipairs(d.chain or {}) do
  local n=omsi.var(a.name)
  if type(n)=='number' and n==n and math.abs(n)<math.huge then out[i]=n end
 end
 return out
end
local function motionAmount(d,base,now)
 local best=0
 for i,a in ipairs(d.chain or {}) do
  if base[i]~=nil and now[i]~=nil and (a.scale or 0)~=0 then
   local x=math.abs((now[i]-base[i])*a.scale)
   local threshold=a.kind=='rot' and .15 or .001
   if x>threshold then best=math.max(best,x/threshold) end
  end
 end
 return best
end
local function approximateRampAtCalibration(d,base,now)
 -- Infer which direction the live variable moves on deployment; preserve the
 -- fully-stowed raw baseline throughout the trip. Never freeze the open angle.
 if not d.estimated or base[1]==nil or now[1]==nil then return end
 local a=d.chain[1];local sign=now[1]>=base[1] and 1 or -1
 a.scale=math.abs(a.scale)*sign;a.offset=-base[1]*a.scale
end
-- TEMP2: terrain-assisted correction for approximate geometry only.
local function fitEstimated(d,a,b)
 if not d.estimated then return a,b end
 local f=frame();if not f then return a,b end
 local w=toWorld(f,b);local z=ground(w)
 if z and math.abs(f.u[3])>.5 then
  local err=z+.02-w[3]
  -- Road/curb queries can be imperfect. Limit correction and preserve live XY.
  local correction=math.max(-.35,math.min(.35,err))/f.u[3]
  b=vec(b[1],b[2],b[3]+correction)
 end
 return a,b
end
local function validRampGeometry(d)
 local a,b=readCandidate(d,d.inner),readCandidate(d,d.outer)
 if not a or not b then return false end
 local dx,dy=b[1]-a[1],b[2]-a[2]
 local len=math.sqrt(dx*dx+dy*dy)
 local door=nativeDoor(a)
 if d.estimated and (not door or math.abs(a[3]-door.door[3])>.4) then return false end
 -- Actual movement geometry is checked only after identification. No terrain
 -- query or fixed fully-open angle is required to identify the device.
 return len>.15 and math.abs(b[3]-a[3])<=len*1.05 and
  (PROFILE.start[1]-a[1])*dx+(PROFILE.start[2]-a[2])*dy>0
end
local function beginCalibration()
 if not active() or hasPassengers() or math.abs(omsi.speed())>.05 or not PROFILE.calibrationRequired then return end
 slot=1;calibration={base={},raw={},rank={},index=1};calibrated=false;selectedCandidate=nil;visible(false)
 for i,d in ipairs(PROFILE.calibrationCandidates) do calibration.raw[i]=snapshotCandidate(d);calibration.base[i]=readCandidate(d,d.center) end
 note('Calibration started. Deploy ramp, release control, then '..keyLabel('calibration_scan')..'.')
end
local function showCandidate()
 local r=calibration and calibration.rank[calibration.index];if not r then return end
 local d=candidateById(r.id);local q=readCandidate(d,PROFILE.mode=='lift' and deckPoint(d) or d.center);if not q then return end
 local yaw,pitch=PROFILE.yaw,0
 if PROFILE.mode=='ramp' then
  local a,b=readCandidate(d,d.inner),readCandidate(d,d.outer)
  if a and b then
   a,b=fitEstimated(d,a,b);local dx,dy=b[1]-a[1],b[2]-a[2];local l=math.sqrt(dx*dx+dy*dy)
   if l>.15 then q=mul(add(a,b),.5);yaw=math.deg(math.atan(-dx,-dy));pitch=math.deg(math.atan((b[3]-a[3])/l)) end
  end
 end
 pose(q,yaw,pitch);v('WCU_visible',1);for i=1,PROFILE.styles do v('WCU_style'..i,0) end
 note('Candidate '..calibration.index..'/'..#calibration.rank..' [ID '..r.id..'] '..d.mesh..(d.estimated and ' [estimated geometry]' or '')..' — verify chair marker; '..keyLabel('calibration_cycle')..' next, '..keyLabel('calibration_confirm')..' accept.')
end
local function scanLiftCalibration()
 if not active() or not calibration or hasPassengers() or math.abs(omsi.speed())>.05 then return end
 local f=frame();if not f then note('Vehicle frame unavailable');return end
 calibration.rank={};calibration.index=1
 for i,d in ipairs(PROFILE.calibrationCandidates) do
  local q=readCandidate(d,d.center);local base=calibration.base[i]
  if q and base and dot(sub(q,base),sub(q,base))>.015^2 then
   local w=toWorld(f,q);local z=ground(w);local score=math.abs(q[2]-PROFILE.start[2])*.35
   local good=false
   if PROFILE.mode=='ramp' then
    local a,b=readCandidate(d,d.inner),readCandidate(d,d.outer)
    if a and b then local dx,dy=b[1]-a[1],b[2]-a[2];local len=math.sqrt(dx*dx+dy*dy);local bw=toWorld(f,b);local gz=ground(bw)
     good=len>.25 and math.abs(b[3]-a[3])<=len*1.05 and (PROFILE.start[1]-a[1])*dx+(PROFILE.start[2]-a[2])*dy>0 and gz~=nil and math.abs(bw[3]-gz)<.55
     score=score+(gz and math.abs(bw[3]-gz)*3 or 10)+math.abs(a[2]-PROFILE.start[2])*.5
    end
   else
    local a,b=readCandidate(d,d.plane[1]),readCandidate(d,d.plane[2]);local n=a and b and cross(sub(a,q),sub(b,q))
    good=deckCandidate(d) and n and math.abs(n[3])>.07 and z~=nil and math.abs(w[3]-z)<.65 and math.abs(q[1])>.8
    score=score+(z and math.abs(w[3]-z)*3 or 10)
   end
   if good then calibration.rank[#calibration.rank+1]={id=i,score=score} end
  end
 end
 table.sort(calibration.rank,function(a,b)return a.score<b.score end)
 if #calibration.rank==0 then visible(false);note('No valid moving device found. Check fully deployed position and retry F7.');return end
 showCandidate()
end
local function scanCalibration()
 if PROFILE.mode=='lift' then return scanLiftCalibration() end
 if not active() or not calibration or hasPassengers() or math.abs(omsi.speed())>.05 then return end
 calibration.rank={};calibration.index=1
 for i,d in ipairs(PROFILE.calibrationCandidates) do
  local raw=snapshotCandidate(d);local base=calibration.raw[i] or {}
  local movement=motionAmount(d,base,raw)
  if movement>0 then
   if d.estimated then
    approximateRampAtCalibration(d,base,raw)
    omsi.log(string.format('[WC R8.5] %s %.5f -> %.5f; estimated hinge %s',d.chain[1].name,base[1],raw[1],asText(d.inner)))
   end
   -- Names only rank actual moving candidates; geometry does not discard them.
   local name=(d.mesh or ''):lower();local priority=(name:find('ramp',1,true) or name:find('rampe',1,true) or name:find('pandus',1,true)) and 0 or 10000;priority=priority+(d.estimated and 100 or 0)+(d.doorRank or 0)
   calibration.rank[#calibration.rank+1]={id=i,score=priority-math.min(movement,999)}
  end
 end
 table.sort(calibration.rank,function(a,b)return a.score<b.score end)
 if #calibration.rank==0 then
  visible(false)
  note('No animation change detected. Fully stow, F6, deploy, release, F7.')
  return
 end
 showCandidate()
end
local function cycleCalibration()
 if active() and calibration and #calibration.rank>0 and math.abs(omsi.speed())<.05 then calibration.index=calibration.index%#calibration.rank+1;showCandidate() end
end
local function confirmCalibration()
 if not active() or not calibration or hasPassengers() or math.abs(omsi.speed())>.05 then return end
 local r=calibration.rank[calibration.index];if not r then return end
 local d=candidateById(r.id)
 if PROFILE.mode=='ramp' and not validRampGeometry(d) then note('Moving device identified, but ramp is not outward/open enough. Adjust ramp, then F7 again.');return end
 if applyCandidate(r.id) then
  if PROFILE.mode=='ramp' then local d=candidateById(r.id);local a=readCandidate(d,d.inner);if a then floorZ=nativeFloor(a) or a[3] end end
  calibration=nil;visible(false);local saved=persistCandidate(r.id);note('Device accepted: '..d.mesh..(saved and ' — saved locally.' or ' — session only: storage unavailable; repeat after restart.')) end
end
restoreCandidate()
local rampSurface
local function target(step)
 local q={table.unpack(step.xyz)}
 if step.frame=='lift' then
  if PROFILE.liftDevice then if PROFILE.calibrationRequired then q=deckPoint(PROFILE.liftDevice) end;q=devicePoint(PROFILE.liftDevice,q);if not q then return nil end
  else
   local z=omsi.var(PROFILE.liftZ);if type(z)~='number' then return nil end;q[3]=q[3]+PROFILE.liftOffset+PROFILE.liftScale*z
   for i,k in ipairs({'x','y'}) do local a=PROFILE.liftAxes and PROFILE.liftAxes[k];if a then local n=omsi.var(a.name);if type(n)~='number' then return nil end;q[i]=q[i]+n*a.scale end end
  end
 end
 if step.frame=='body' and PROFILE.autoFloor then
  if PROFILE.mode=='ramp' and floorZ==nil and rampSurface then local a=rampSurface();if a then floorZ=nativeFloor(a) or a[3] end end
  if floorZ==nil then return nil end
  q[3]=cabinHeight(q) or floorZ -- local aisle height; entered Z ignored in auto mode
 end
 if step.frame=='ground' then local f=frame();if not f then return nil end;local w=toWorld(f,q);local z=ground(w);if not z then return nil end;w[3]=z+step.xyz[3];q=toLocal(f,w) end
 return q
end
-- The bound ramp uses its actual scripted animation geometry. The optional
-- unbound ground-fit fallback only estimates the contact surface.
rampSurface=function()
 local g=PROFILE.rampGeometry;if PROFILE.mode~='ramp' or not g then return nil end
 local a,b
 if g.device then
  a=devicePoint(g.device,g.inner);b=devicePoint(g.device,g.outer)
  if not a or not b then return nil end
  a,b=fitEstimated(g.device,a,b)
 else
  local f=frame();if not f then return nil end
  a=vec(table.unpack(g.inner));b=vec(table.unpack(g.outer));local w=toWorld(f,b);local z=ground(w);if not z or math.abs(f.u[3])<.5 then return nil end
  b[3]=b[3]+(z+g.outer[3]-w[3])/f.u[3]
 end
 local dx,dy=b[1]-a[1],b[2]-a[2];local len=math.sqrt(dx*dx+dy*dy)
 -- Refuse a stowed/near-vertical or inward-pointing device. The operator still
 -- controls deployment; this geometry check is not a vehicle-variable interlock.
 if len<.15 or math.abs(b[3]-a[3])>len*1.05 or (PROFILE.start[1]-a[1])*dx+(PROFILE.start[2]-a[2])*dy<=0 then return nil end
 return a,b
end
local function rampSide(q,a,b)
 local dx,dy=b[1]-a[1],b[2]-a[2];local l=dx*dx+dy*dy
 if l<.000001 then return nil end
 return ((q[1]-a[1])*dx+(q[2]-a[2])*dy)/l,math.abs((q[1]-a[1])*dy-(q[2]-a[2])*dx)/math.sqrt(l)
end
-- Route sub-guides are internal: one keypress still executes one configured action.
local function approachCheck(a,b)
 local dz=math.abs(a[3]-b[3]);local dev=PROFILE.rampGeometry and PROFILE.rampGeometry.device
 local temp=dev and dev.estimated and p and not p.stopId
 local limit=temp and .80 or .55
 if dz>limit then return false,string.format('Approach height mismatch: %.2f m (limit %.2f)',dz,limit) end
 local ok,id=segmentClear(a,b,scenery(a[1],a[2],a[3],p.stopId,15))
 if not ok then
  if not temp then return false,'Approach obstacle: '..tostring(id) end
  omsi.log('[WC R8.5] Manual test: approximate scenery footprint ignored: '..tostring(id))
 end
 return true
end
local function makeRoute(st,q)
 local from=p.q;local out={};local last=from
 local function put(a,exterior)
  if not a then return false end
  if xyDist(a,last)>.015 or math.abs(a[3]-last[3])>.015 then out[#out+1]={q=a,exterior=exterior};last=a end
  return true
 end
 local function groundAt(x,y)
  local f=frame();if not f then return nil end
  local w=toWorld(f,{x,y,0});local z=ground(w);if not z then return nil end
  w[3]=z+.02;return toLocal(f,w)
 end
 local function cabin(a,b)
  if not graph then return true end
  local path=cabinPath(a,b);if not path then return false end
  for _,v in ipairs(path) do put(v) end;return true
 end
 local function approach(a,b,ref,exit)
  -- Parallel to vehicle side, then normal to the device. Do not cross the body diagonally.
  local side=(ref[1]>=0) and 1 or -1
  if math.abs(a[2]-b[2])<.04 then return true end
  local x=side*math.max(side*a[1],side*b[1],side*ref[1]+.65)
  local u,v=groundAt(x,a[2]),groundAt(x,b[2]);if not u or not v then return false end
  put(u,true);put(v,true);return true
 end
 local function gate(ref,enter,dest)
  if not graph then return true end
  local door,neighbor=doorConnection(ref);if not door or not neighbor then return false end
  if enter then put(door);put(neighbor);return cabin(neighbor,dest)
  else if not cabin(from,neighbor) then return false end;put(neighbor);put(door);return true end
 end
 if PROFILE.mode=='ramp' and PROFILE.rampGeometry then
  local a,b=rampSurface();local crossingIn=p.phase=='in' and (p.state=='WAIT' or p.world~=nil) and st.frame=='body'
  local crossingOut=p.phase=='out' and st.frame=='ground' and p.state~='OUTSIDE'
  -- Support earlier explicit outside/body waypoints as well.
  if a and b then local u,v=rampSide(from,a,b),rampSide(q,a,b);crossingIn=crossingIn or (u>.001 and v<=.001);crossingOut=crossingOut or (u<=.001 and v>.001) end
  if crossingIn or crossingOut then
   if not a or not b then return nil,'Ramp surface unavailable or not deployed' end
   if crossingIn then
    if not approach(from,b,b,false) then return nil,'Ground alignment unavailable' end
    out[#out+1]='outer';out[#out+1]='inner';last=a
    if not gate(a,true,q) then return nil,'No connected cabin path from ramp' end
   else
    if not gate(a,false,q) then return nil,'No connected cabin path to ramp' end
    out[#out+1]='inner';out[#out+1]='outer';last=b
    if not approach(b,q,b,true) then return nil,'Ground alignment unavailable' end
   end
  elseif st.frame=='body' and not cabin(from,q) then return nil,'No connected cabin path' end
 elseif PROFILE.mode=='lift' then
  if st.frame=='lift' and p.phase=='in' then
   if not approach(from,q,q,false) then return nil,'Ground alignment unavailable' end
  elseif st.frame=='body' and p.follow then
   if not gate(from,true,q) then return nil,'No connected cabin path from lift' end
  elseif st.frame=='body' then if not cabin(from,q) then return nil,'No connected cabin path' end
  elseif st.frame=='lift' and p.phase=='out' then if not gate(q,false,q) then return nil,'No connected cabin path to lift' end
  elseif st.frame=='ground' and p.follow then if not approach(from,q,from,true) then return nil,'Ground alignment unavailable' end end
 end
 -- Check ground-only subsegments against existing scenery API. The device itself is not terrain.
 local f=frame();local prev=from
 if f then for _,g in ipairs(out) do
  if type(g)=='table' then if g.exterior then local a,b=toWorld(f,prev),toWorld(f,g.q);local ok,why=approachCheck(a,b);if not ok then return nil,why end end;prev=g.q
  elseif g=='outer' or g=='inner' then
   local a,b=rampSurface();if g=='outer' and (prev~=a) and (#out>0) then
    local w1,w2=toWorld(f,prev),toWorld(f,b)
    -- Only validate the exterior approach; do not treat the actual ramp as scenery.
    if p.phase=='in' then local ok,why=approachCheck(w1,w2);if not ok then return nil,why end end
   end
   prev=g=='outer' and b or a
  end
 end end
 if #out==0 then return nil end
 out[#out+1]='target';return out
end
local function guideTarget(st)
 if not p.guides then return target(st) end
 local k=p.guides[p.guide];if type(k)=='table' then return k.q end;if k=='target' then return target(st) end
 local a,b=rampSurface();if not a then return nil end
 return k=='inner' and a or k=='outer' and b or target(st)
end
local function rampSegment()
 if PROFILE.mode~='ramp' or not p.guides or p.guide<2 then return nil end
 local a,b=p.guides[p.guide-1],p.guides[p.guide]
 if a=='outer' and b=='inner' then return -1 elseif a=='inner' and b=='outer' then return 1 end
end
local function onRamp()
 if not rampSegment() then return nil end
 local a,b=rampSurface();if not a then return nil end
 local t,lateral=rampSide(p.q,a,b)
 if not t or t<-.001 or t>1.001 or lateral>(PROFILE.rampGeometry.width or 1)/2 then return nil end
 return a,b,math.max(0,math.min(1,t))
end
local function rampPitch()
 local a,b=onRamp();if not a then return 0 end
 local dx,dy=b[1]-a[1],b[2]-a[2];local l=math.sqrt(dx*dx+dy*dy)
 local yaw=math.rad(p.yaw or 0);local along=(dx*math.sin(yaw)+dy*math.cos(yaw))/l
 -- OMSI mesh animation uses a negative right-handed pitch angle.
 return -math.deg(math.atan((b[3]-a[3])/l))*along
end
local function allowed(step)
 if math.abs(omsi.speed())>.05 then return false end
 if step.condition~='none' and not match(PROFILE.door) then return false end
 if step.condition=='ground' or step.condition=='floor' then return match(PROFILE[step.condition]) end
 return true
end
local function list() local b=R9 and bays[p.bay] or PROFILE;return p.phase=='out' and b.alight or b.board end
local function finish()
 local steps=list();local st=steps[p.i];if st.action=='move' and st.frame=='body' and p.phase=='in' then p.state='CABIN' elseif st.action=='move' and st.frame=='ground' and p.phase=='out' then p.state='OUTSIDE' end;p.running=false;p.guides=nil;p.guide=nil;p.rampProgress=nil;p.i=p.i+1
 if p.i>#steps then
  if p.phase=='out' then if R9 then omsi.log('[WC Universal] Rider '..tostring(p.riderId)..' alighting complete actual='..tostring(p.actualStopName or p.actualStopNo or 'manual/unknown')..' actualNo='..tostring(p.actualStopNo)..' planned='..tostring(p.destName or p.dest)..' reason='..tostring(p.dueReason or 'manual')) end;clear();note('Alighting complete');return end
  p.state='PARKED';p.phase='out';p.i=1;if R9 then p.locked=false;note('Boarding complete; click wheelchair to secure') else note('Boarding complete; next command starts alighting') end;return
 end
 note('Next: '..steps[p.i].name..' (click or '..keyLabel('action')..')')
end
local function confirm()
 if not active() or not calibrated or not p or p.running then return end
 local st=list()[p.i or 1];p.i=p.i or 1
 if not st or not allowed(st) then note('Step blocked: check vehicle/device');return end
 if st.action=='wait' then finish();return end
 if st.action=='unlock' then p.locked=false;finish();return end
 if st.action=='secure' then p.locked=true;finish();return end
 if p.locked then note('Unlock first');return end
 sampleDevice(omsi.time());
 -- A lift-to-cabin command is the driver's confirmation that the deck is at floor level.
 if PROFILE.autoFloor and PROFILE.mode=='lift' and st.frame=='body' and p.follow then
  local deck=target(p.follow);if not deck then note('Deck position unavailable');return end
  if floorZ==nil then floorZ=nativeFloor(deck) or deck[3] end;if math.abs(deck[3]-floorZ)>.08 then note('Raise lift to cabin floor first');return end
 end
 local q=target(st);if not q then note('Target height unavailable');return end
 if PROFILE.mode=='lift' and PROFILE.autoFloor and PROFILE.liftDevice and ((st.frame=='lift' and p.phase=='in') or (st.frame=='ground' and p.follow)) then
  local f=frame();local deck=st.frame=='lift' and q or target(p.follow);local w=f and deck and toWorld(f,deck);local z=w and ground(w)
  if not z or math.abs(w[3]-z)>.12 then note('Lower lift to ground first');return end
 end
 if p.world then local f=frame();if not f then note('Vehicle frame unavailable');return end;p.q=toLocal(f,p.world) end
 local route,why
 if not p.guides then route,why=makeRoute(st,q) end
 if why then note(why);return end
 if p.world then
  local f=frame();local w=toWorld(f,q)
  if PROFILE.mode=='ramp' and st.frame=='body' then local a,b=rampSurface();if not b then note('Ramp ground unavailable');return end;w=toWorld(f,b) end
  if not route then local ok,why=approachCheck(p.world,w);if not ok then note(why);return end end
  p.world=nil
 end
 if not p.guides then p.guides=route;p.guide=1 end
 if PROFILE.autoFloor and PROFILE.mode=='lift' and st.frame=='lift' and p.phase=='out' and floorZ and math.abs(q[3]-floorZ)>.08 then note('Raise lift to cabin floor first');return end
 p.follow=nil;p.running=true;p.last=omsi.time();note('Moving: '..st.name)
end
-- The waiting chair remains world-anchored during vehicle motion. Once stopped at
-- its own stop, it may roll to the vehicle-relative start point, but never board automatically.
local function stageWaiting(f,dt)
 if not p.stopNo or not p.world or p.bay or p.state~='WAIT' then return false end
 local function renderWaiting()
  p.q=toLocal(f,p.world)
  if p.waitForward then p.yaw=math.deg(math.atan(dot(p.waitForward,f.r),dot(p.waitForward,f.f))) end
  pose(p.q,p.yaw or PROFILE.yaw,0)
 end
 renderWaiting()
 if not p.arrived or p.stageDone or math.abs(omsi.speed())>.05 then return true end
 local function skip(why)
  p.stageDone=true;p.stageTarget=nil
  omsi.log('[WC Universal] Start approach skipped: '..why..'; passenger stays selectable at waiting position')
 end
 if not p.stageTarget then
  local from=p.world;local localFrom=toLocal(f,from);local q={table.unpack(PROFILE.start)}
  local k=(p.waitIndex or 1)-1;q[2]=q[2]+(k%2==1 and 1 or -1)*math.ceil(k/2)*1.15
  local side=q[1]>=0 and 1 or -1
  local edge=0;for _,d in ipairs(PROFILE.cabinDoors or {}) do if d.door and side*d.door[1]>edge then edge=side*d.door[1] end end
  if side*q[1]<edge+.45 or side*localFrom[1]<edge+.35 then skip('start or waiting point is not safely outside the same vehicle side');return true end
  local w=toWorld(f,q);local g0,g1=ground(from),ground(w)
  local length=xyDist(from,w)
  if not g0 or not g1 or math.abs(g0-from[3])>.25 or length>25 or math.abs(g1-g0)>.18 then skip('unverified pedestrian surface or excessive approach distance');return true end
  -- Sample along the exterior segment. A curb/drop or uncertain elevated deck is not crossed.
  for i=1,math.max(1,math.ceil(length/.35)) do
   local a=i/math.max(1,math.ceil(length/.35));local sample=add(from,mul(sub(w,from),a));local z=ground(sample)
   if not z or math.abs(z-g0)>.18 then skip('uneven approach surface');return true end
  end
  w[3]=g1+(from[3]-g0)
  if not segmentClear(from,w,scenery(from[1],from[2],from[3],p.stopId,math.max(15,length+2))) then skip('scenery in approach');return true end
  p.stageTarget=w
  omsi.log('[WC Universal] Start approach target='..asText(w))
 end
 local w=p.stageTarget;local old=p.q;local oldYaw=p.yaw;local dx,dy=w[1]-p.world[1],w[2]-p.world[2];local len=math.sqrt(dx*dx+dy*dy)
 if len<.025 then p.stageDone=true;p.stageTarget=nil;note('Wheelchair at boarding start: click to board after ordinary service');return true end
 local direction=vec(dx/len,dy/len,0);local want=math.deg(math.atan(dot(direction,f.r),dot(direction,f.f)));local delta=heading(p.yaw or PROFILE.yaw,want);local turn=math.min(math.abs(delta),90*dt)
 p.yaw=(p.yaw or PROFILE.yaw)+(delta<0 and -turn or turn)
 local a=math.rad(p.yaw);p.waitForward=add(mul(f.r,math.sin(a)),mul(f.f,math.cos(a)));p.waitForward[3]=0
 if math.abs(delta)<=turn+.01 then
  local fraction=math.min(1,.55*dt/len);local nextp=add(p.world,mul(sub(w,p.world),fraction));local prevZ,z=ground(p.world),ground(nextp)
  if not z or not prevZ or math.abs(z-prevZ)>.15 then skip('ground changed during approach');return true end
  nextp[3]=z+(p.world[3]-prevZ);p.world=nextp
 end
 p.q=toLocal(f,p.world);wheelMotion(old,oldYaw,p.q,p.yaw);pose(p.q,p.yaw,0);return true
end
local function tick()
 if not active() then p=nil;animValues={};animLast=nil;return end
 local now=omsi.time();sampleDevice(now);if calibration and math.abs(omsi.speed())>.05 then calibration=nil;visible(false) end;if not p then return end
 local dt=math.max(0,math.min(.1,now-p.last));p.last=now
 if R9 and p.stopNo and p.world and p.state=='WAIT' and not p.bay then local f=frame();if f then stageWaiting(f,dt) end;return end
 if R9 and p.state=='WAIT' and not p.bay and math.abs(omsi.speed())>.05 then clear();return end
 if p.world then if p.phase=='in' and p.i==1 and not p.running and math.abs(omsi.speed())>.05 and (not R9 or not p.bay) then clear();return end;local f=frame();if f then p.q=toLocal(f,p.world);pose(p.q,p.yaw or PROFILE.yaw,0) end end
 if p.follow then local q=target(p.follow);if q then p.q=q;pose(q,p.yaw,0) end end
 if not p.running then
  if p.rampProgress and rampSegment() then local ra,rb=rampSurface();if ra then p.q=add(ra,mul(sub(rb,ra),p.rampProgress));pose(p.q,p.yaw,rampPitch()) end end
  return
 end
 local st=list()[p.i];if not allowed(st) then p.running=false;note('Step stopped; restore conditions and press again');return end
 local q=guideTarget(st);if not q then p.running=false;note('Step stopped: target unavailable');return end
 local d=sub(q,p.q);local len=math.sqrt(dot(d,d));local a=len<.001 and 1 or math.min(1,st.speed*dt/len)
 local intermediate=p.guides and p.guide<#p.guides;local want=st.yaw;local before,oldYaw=p.q,p.yaw
 local function turn(w) local dy=heading(p.yaw or PROFILE.yaw,w);local da=math.min(math.abs(dy),90*dt);p.yaw=(p.yaw or PROFILE.yaw)+(dy<0 and -da or da);return math.abs(dy)<=da+.01 end
 if rampSegment() then
  local ra,rb=rampSurface();if not ra then p.running=false;note('Ramp surface unavailable');return end
  local delta=sub(rb,ra);local length=math.sqrt(dot(delta,delta));local sign=rampSegment();local boarding=sign==-1
  want=math.deg(math.atan(delta[1]*sign,delta[2]*sign));p.rampProgress=p.rampProgress or (boarding and 1 or 0)
  -- Track a fractional position on the moving ramp, even when its angle changes.
  if turn(want) then p.rampProgress=math.max(0,math.min(1,p.rampProgress+sign*st.speed*dt/length)) end
  p.q=add(ra,mul(delta,p.rampProgress));a=((boarding and p.rampProgress==0) or (not boarding and p.rampProgress==1)) and 1 or 0
 else
  -- Turn toward travel direction before translating. Final yaw is a separate in-place action.
  local horizontal=math.sqrt(d[1]^2+d[2]^2)
  if horizontal>.002 then
   want=math.deg(math.atan(d[1],d[2]))
   if not turn(want) then wheelMotion(before,oldYaw,p.q,p.yaw);pose(p.q,p.yaw,0);return end
  end
  local prev=p.q;p.q=add(p.q,mul(d,a))
  local g=p.guides and p.guides[p.guide];local exterior=(type(g)=='table' and g.exterior) or (g=='target' and st.frame=='ground') or (g=='outer' and not rampSegment()) or (not p.guides and st.frame=='ground')
  if exterior and settings.align and a<1 and ((q[1]-p.q[1])^2+(q[2]-p.q[2])^2)>.06^2 then local f=frame();if f then local old=toWorld(f,prev);local w=toWorld(f,p.q);local z0,z=ground(old),ground(w);if z and z0 and math.abs(old[3]-z0)<.25 and math.abs(z-z0)<.15 then w[3]=z+.02;p.q=toLocal(f,w) end end end
 end
 wheelMotion(before,oldYaw,p.q,p.yaw);pose(p.q,p.yaw,rampPitch())
 if a==1 and intermediate then p.q=q;p.guide=p.guide+1;p.rampProgress=nil;return end
 if a==1 then
  p.q=q
  if len>.002 then return end -- complete translation before beginning final rotation
  local old=p.yaw;local done=turn(st.yaw);wheelMotion(q,old,q,p.yaw);pose(q,p.yaw,0)
  if done then p.yaw=st.yaw;pose(q,p.yaw,0);if st.frame=='lift' then p.follow=st end;finish() end
 end
end
-- R9 operator state. The existing motion kernel is called with a single selected passenger.
local nativeQuietSince=nil
local here=nil
local dueText=''
local lastRequestAt=-math.huge
local ownsRequestVar=false
local brakeOwned=false
local lastBrakeAttempt=-math.huge
local fault=false
local function waitingForExit()
 for _,q in pairs(passengers) do if q.due and q.phase=='out' then return true end end
 return false
end
local function nativeDone()
 if not omsi.people or type(omsi.people.list)~='function' then
  if not here and not trip then return true end -- explicitly manual testing off duty
  return false
 end
 return nativeQuietSince~=nil and omsi.time()-nativeQuietSince>=1.25
end
local function nativeScan()
 local doors=nil;if type(omsi.bus.doors_open)=='function' then doors=omsi.bus.doors_open() end
 if doors==false then nativeQuietSince=nil;return end
 if math.abs(omsi.speed())>.05 then nativeQuietSince=nil;return end
 if omsi.bus.ticket_request then local ticket=omsi.bus.ticket_request();if ticket and ticket~="" then nativeQuietSince=nil;return end end
 if not omsi.people or not omsi.people.list then return end
 local ok,people=pcall(omsi.people.list,35)
 if not ok or type(people)~='table' then nativeQuietSince=nil;return end
 for _,q in ipairs(people) do
  if q.state=='boarding' and (q.aboard or not q.ai_bus) or q.state=='to_bus' and not q.ai_bus or q.state=='leaving' and (q.aboard or not q.ai_bus) then
   nativeQuietSince=nil;return
  end
 end
 nativeQuietSince=nativeQuietSince or omsi.time()
end
local function releaseBrake()
 if not brakeOwned then return end
 -- Never release a brake which was on before we acquired it, or another bus's brake.
 if active() and omsi.bus.handbrake and omsi.bus.toggle_handbrake and omsi.bus.handbrake()==true and math.abs(omsi.speed())<.05 then omsi.bus.toggle_handbrake() end
 brakeOwned=false
end
local function needsBrake()
 for _,q in pairs(passengers) do
  if q.bay and (q.state~='PARKED' or not q.locked or q.due) then return true end
 end
 return false
end
local function enforceBrake()
 if not active() then brakeOwned=false;return end
 if not needsBrake() then releaseBrake();return end
 -- 0.3.x stable supports the parking-brake action; hold_controls is used only when present.
 if math.abs(omsi.speed())>.05 then return end
 local now=omsi.time()
 if omsi.bus.hold_controls then pcall(omsi.bus.hold_controls,{throttle=0,brake=1},.20) end
 if omsi.bus.handbrake and omsi.bus.toggle_handbrake and omsi.bus.handbrake()==false and now-lastBrakeAttempt>.25 then
  lastBrakeAttempt=now;local ok,v=pcall(omsi.bus.toggle_handbrake);if ok and v~=false then brakeOwned=true end
  note('Complete wheelchair operation and secure all wheelchairs before departure.')
 elseif not omsi.bus.handbrake and not omsi.bus.hold_controls and now-lastBrakeAttempt>3 then
  lastBrakeAttempt=now;note('WARNING: this game build does not expose an enforced departure interlock.')
 end
end
local function stopRequest()
 local out={};for _,q in pairs(passengers) do if (q.due or q.requested) and q.bay then out[#out+1]=q.bay end end;table.sort(out)
 local text=table.concat(out,', ')
 if text~='' then
  local now=omsi.time();if text~=dueText or now-lastRequestAt>10 then note('Wheelchair stop requested: bay '..text..'. Ordinary passengers first.');lastRequestAt=now end
  -- Use configured trigger/var on the clone only; never clear ordinary passenger requests.
  if PROFILE.stopRequestTrigger and PROFILE.stopRequestTrigger~='' and omsi.trigger then
   if not omsi.bus.stop_requested or omsi.bus.stop_requested()~=true then
    if now-(PROFILE.requestSentAt or -math.huge)>1 then pcall(omsi.trigger,PROFILE.stopRequestTrigger);PROFILE.requestSentAt=now end
   end
  elseif PROFILE.stopRequestVar and PROFILE.stopRequestVar~='' then
   local x=omsi.var(PROFILE.stopRequestVar);if type(x)=='number' and x==0 then ownsRequestVar=omsi.set_var(PROFILE.stopRequestVar,1)==true end
  end
 elseif ownsRequestVar and nativeDone() and PROFILE.stopRequestVar and PROFILE.stopRequestVar~='' then
  if omsi.var(PROFILE.stopRequestVar)==1 then omsi.set_var(PROFILE.stopRequestVar,0) end;ownsRequestVar=false
 end
 dueText=text
end
local commandR9
local function selectPassenger(i)
 if not active() or math.abs(omsi.speed())>.05 then return end
 local q=passengers[i];if not q then return end
 if selected and selected~=i then
  local old=passengers[selected]
  if old and (old.state~='WAIT' or old.bay or old.running) then note('Complete current wheelchair operation first.');return end
 end
 if q.state=='PARKED' and not q.locked then
  if selected~=i then note('Select the active wheelchair first.');return end
  q.locked=true;q.phase='out';selected=nil;note('Wheelchair secured in bay '..q.bay);enforceBrake();return
 end
 if selected==i and q.bay and q.state~='PARKED' then commandR9();return end
 if not nativeDone() then note('Wait until ordinary passengers have finished boarding and alighting.');return end
 if q.state=='WAIT' and not q.bay then
  if q.stopNo and not q.arrived then note('Stop at this passenger\'s scheduled stop first.');return end
  if q.stageTarget and not q.stageDone then note('Wheelchair is approaching the boarding start.');return end
  if waitingForExit() then note('Wheelchairs must alight before boarding.');return end
  if #availableBays()==0 then note('No vacant wheelchair bay.');return end
  selected=i;commandR9();return
 end
 if q.state=='PARKED' and q.locked then
  if not q.due and q.dest then note('This passenger is not exiting at this stop.');return end
  q.locked=false;q.phase='out';q.state='ALIGHT';q.i=1;selected=i;enforceBrake();if not omsi.bus.hold_controls and (not omsi.bus.handbrake or omsi.bus.handbrake()~=true) then q.locked=true;q.state='PARKED';selected=nil;note('Departure interlock unavailable; release blocked.');return end;note('Wheelchair released. Click again or '..keyLabel('action')..' to alight.');return
 end
 if selected==i then note('Wheelchair selected; continue with '..keyLabel('action')..'.') end
end
commandR9=function()
 if not active() or not calibrated or math.abs(omsi.speed())>.05 then return end
 if not selected or not passengers[selected] then
  local eligible={}
  for i,q in pairs(passengers) do
   if (q.state=='WAIT' and not q.bay and (not q.stopNo or q.arrived) and not waitingForExit() and #availableBays()>0) or (q.state=='PARKED' and q.locked and (q.due or not q.dest)) then eligible[#eligible+1]=i end
  end
  if #eligible~=1 then note('Click a wheelchair passenger first.');return end
  selectPassenger(eligible[1]);return
 end
 useSlot(selected)
 if p.stopNo and p.state=='WAIT' and not p.arrived then note('Stop at this passenger\'s scheduled stop first.');return end
 if p.stageTarget and not p.stageDone then note('Wheelchair is approaching the boarding start.');return end
 if p.running then p.running=false;note('Wheelchair paused; click or '..keyLabel('action')..' to resume.');return end
 if p.state=='PARKED' then selectPassenger(selected);return end
 if not nativeDone() then note('Wait for ordinary passenger service to finish.');return end
 if p.phase=='in' and waitingForExit() then note('Wheelchairs must alight before boarding.');return end
 local assigned=false
 if not p.bay then
  local free=availableBays();if #free==0 then note('No vacant wheelchair bay.');return end
  p.bay=free[math.random(#free)];assigned=true
 end
 enforceBrake()
 if not omsi.bus.hold_controls and (not omsi.bus.handbrake or omsi.bus.handbrake()~=true) then if assigned then p.bay=nil end;note("Departure interlock unavailable; operation blocked.");return end
 confirm();if assigned and p.state=="WAIT" and not p.running and p.i==1 then p.bay=nil end;enforceBrake()
end
local function clearAll()
 if active() then
  for i=1,slotCount do useSlot(i);visible(false);v('WCU_click',0) end
 end
 passengers={};p=nil;slot=1;selected=nil;nativeQuietSince=nil;here=nil;dueText='';calibration=nil;ownsRequestVar=false
 releaseBrake();fault=false
end
local function multiTick()
 if not active() then passengers={};p=nil;selected=nil;brakeOwned=false;return end
 if calibration then slot=1;p=nil;tick();return end
 sampleDevice(omsi.time())
 for i=1,slotCount do
  useSlot(i)
  local click=omsi.var(varname('WCU_click',i))
  if click and click~=0 then v('WCU_click',0);selectPassenger(i) end
  if p then tick() end
 end
 enforceBrake()
end
local function markDue(n,force,stopName,reason)
 for _,q in pairs(passengers) do
  if q.bay and q.phase=='out' and (force or (q.dest and n and n>=q.dest)) then
   if not q.due then
    q.dueReason=force and (reason or 'forced_trip_end') or (n==q.dest and 'random_destination' or 'missed_destination')
    omsi.log('[WC Universal] Rider '..tostring(q.riderId)..' destination due planned='..tostring(q.destName or q.dest)..' actual='..tostring(stopName or n)..' reason='..q.dueReason)
   end
   q.due=true;if n then q.actualStopNo=n;q.actualStopName=stopName end
  end
 end
end
local function dutyR9()
 if not active() or not calibrated then return end
 nativeScan()
 if not omsi.duty then return end
 local d,n=omsi.duty.get(),omsi.duty.next_stop()
 if type(d)~='table' then stopRequest();return end
 local k=table.concat({tostring(d.line),tostring(d.tour),tostring(d.trip)},'|')
 if k~=trip then
  if trip then markDue(nil,true,nil,'trip_change');for i,q in pairs(passengers) do if q.state=='WAIT' and not q.bay then useSlot(i);clear() end end end
  trip=k;seen={};spawnPlans={};count=0;here=nil
 end
 if type(n)~='table' or type(n.number)~='number' or type(n.x)~='number' or type(n.y)~='number' then stopRequest();return end
 local x,y=omsi.position();if not x or not y then return end
 local stopped=math.abs(omsi.speed())<.05
 local dist=math.sqrt((x-n.x)^2+(y-n.y)^2)
 -- Preserve the current service stop when the timetable advances during ordinary boarding.
 if here and stopped and (x-here.x)^2+(y-here.y)^2<=35^2 and here.number~=n.number then stopRequest();return end
 if here and ((x-here.x)^2+(y-here.y)^2>35^2 or not stopped) then
  local old=here.number;here=nil
  for i,q in pairs(passengers) do if q.state=='WAIT' and not q.bay and q.stopNo==old then useSlot(i);clear() end end
 end
 -- Remove only waiting riders for a passed stop, not those pre-spawned for the next stop.
 for i,q in pairs(passengers) do if q.state=='WAIT' and not q.bay and q.stopNo and q.stopNo<n.number then useSlot(i);clear() end end
 for _,q in pairs(passengers) do if q.locked and q.dest and n.number>=q.dest then if not q.requested then omsi.log('[WC Universal] Rider '..tostring(q.riderId)..' stop request destination='..tostring(q.destName or q.dest)..' approaching='..tostring(n.name or n.number)) end;q.requested=true end end
 stopRequest()
 if dist<=25 and stopped then
  here=n;markDue(n.number,false,n.name);for _,q in pairs(passengers) do if q.due then q.actualStopNo=n.number;q.actualStopName=n.name end end;stopRequest()
  for _,q in pairs(passengers) do if q.state=='WAIT' and not q.bay and q.stopNo==n.number then q.arrived=true end end
 end
 -- Never create a rider within the final approach/arrival zone. Lottery and retries happen beforehand.
 if dist<=NO_NEW_SPAWN_RADIUS then
  if spawnPlans[n.number] and not seen[n.number] then omsi.log('[WC Universal] Final approach: stop spawning at '..tostring(n.name or n.number)) end
  seen[n.number]=true;return
 end
 if not enabled or dist>APPROACH_RADIUS or seen[n.number] or (n.number==1 and not first) or (maximum>0 and count>=maximum) or n.closed or n.passed or n.stops==false or type(n.z)~='number' then return end
 local dest={};for _,t in ipairs(omsi.duty.stops() or {}) do if type(t.number)=='number' and t.number>n.number and t.stops~=false and not t.closed then dest[#dest+1]=t end end
 if #dest==0 then return end
 local plan=spawnPlans[n.number]
 if not plan then
  local cap=waitingCapacity(n.number);if maximum>0 then cap=math.min(cap,maximum-count) end
  if cap<=0 then return end
  plan={remaining=0,spawned=0,nextTry=-math.huge};spawnPlans[n.number]=plan
  for j=1,cap do if math.random()*100<chance then plan.remaining=plan.remaining+1 end end
  omsi.log('[WC Universal] Lottery stop='..tostring(n.number)..' dist='..string.format('%.1f',dist)..' selected='..plan.remaining)
  if plan.remaining==0 then seen[n.number]=true;return end
 end
 local now=omsi.time();if now<plan.nextTry then return end;plan.nextTry=now+1
 local anchor,why,facing=waitingAnchor(n)
 if not anchor then omsi.log('[WC Universal] Anchor pending: '..tostring(why));return end
 while plan.remaining>0 and waitingCapacity(n.number)>0 and (maximum==0 or count<maximum) do
  local targetStop=dest[math.random(#dest)]
  if not spawn(targetStop.number,anchor,n.id,n.number,plan.spawned+1,facing,n.name,targetStop.name) then break end
  count=count+1;plan.spawned=plan.spawned+1;plan.remaining=plan.remaining-1
  omsi.log('[WC Universal] Pre-spawn stop='..tostring(n.number)..' distance='..string.format('%.1f',dist)..' source='..tostring(why))
 end
 if plan.remaining==0 then seen[n.number]=true end
end
local function duty()
 if not active() or not calibrated or not omsi.duty then return end
 local d,n=omsi.duty.get(),omsi.duty.next_stop();if type(d)~='table' or type(n)~='table' or type(n.number)~='number' then return end
 local k=table.concat({tostring(d.line),tostring(d.tour),tostring(d.trip)},'|');if k~=trip then trip=k;seen={};count=0 end
 if p then if p.dest and n.number>=p.dest and math.abs(omsi.speed())<.05 and type(n.x)=='number' and type(n.y)=='number' then local x,y=omsi.position();if (x-n.x)^2+(y-n.y)^2<=25^2 and not p.reminded then p.reminded=true;note('Wheelchair destination reached; driver controls exit') end end;return end
 if not enabled or math.abs(omsi.speed())>.05 or seen[n.number] or (n.number==1 and not first) or (maximum>0 and count>=maximum) or n.closed or n.passed or n.stops==false then return end
 local x,y=omsi.position();if type(n.x)~='number' or type(n.y)~='number' or (x-n.x)^2+(y-n.y)^2>25^2 then return end
 local dest={};for _,t in ipairs(omsi.duty.stops() or {}) do if type(t.number)=='number' and t.number>n.number and t.stops~=false and not t.closed then dest[#dest+1]=t.number end end
 if #dest==0 then return end;seen[n.number]=true;if math.random()*100>=chance then return end
 local anchor,why=waitingAnchor(n);if not anchor then note('No safe native stop anchor: '..tostring(why));return end
 if spawn(dest[math.random(#dest)],anchor,n.id) then count=count+1 end
end
if omsi.plugin and omsi.plugin.settings then local ok,s=pcall(omsi.plugin.settings,{{key='enabled',type='bool',label='Automatic passengers',default=R9},{key='chance',type='number',label='Chance per stop (%)',default=5,min=0,max=100,step=1},{key='maximum',type='number',label='Maximum per trip (0 unlimited)',default=3,min=0,max=50,step=1},{key='first',type='bool',label='Allow first stop',default=false},{key='avoid',type='bool',label='Avoid scenery',default=true},{key='align',type='bool',label='Ground alignment',default=true}});if ok and type(s)=='table' then if s.enabled~=nil then enabled=s.enabled==true or s.enabled==1 end;chance=tonumber(s.chance) or chance;maximum=tonumber(s.maximum) or maximum;first=s.first==true;for k in pairs(settings) do if s[k]~=nil then settings[k]=s[k]==true or s[k]==1 end end end end
omsi.on('setting',function(k,x) if k=='enabled' then enabled=x==true or x==1 elseif k=='chance' then chance=tonumber(x) or chance elseif k=='maximum' then maximum=tonumber(x) or maximum elseif k=='first' then first=x==true or x==1 elseif settings[k]~=nil then settings[k]=x==true or x==1 end end)
omsi.on('vehicle',function()
 p=nil;passengers={};selected=nil;slot=1;calibration=nil;animValues={};animLast=nil;seen={};spawnPlans={};trip=nil;count=0;brakeOwned=false;here=nil;nativeQuietSince=nil;dueText='';ownsRequestVar=false;fault=false
 if active() then if R9 then showAllHidden() else visible(false) end;restoreCandidate() end
end)
if R9 then
 omsi.on('stop',function() if active() then clearAll() end end)
 omsi.on('door',function() nativeQuietSince=nil end)
 omsi.on('passenger_ticket',function() nativeQuietSince=nil end)
 omsi.on('passenger_board',function() nativeQuietSince=nil end)
 omsi.on('passenger_alight',function() nativeQuietSince=nil end)
 omsi.on('trip_done',function() if active() then markDue(here and here.number,true,here and here.name,'forced_terminal') end end)
 omsi.on('duty_end',function() if active() then markDue(here and here.number,true,here and here.name,'forced_duty_end') end end)
 omsi.on('service',function(kind) if active() and (kind=='reset' or kind=='teleport') then clearAll() end end)
end
omsi.input.hotkey(keyFor('calibration_start'),beginCalibration)
omsi.input.hotkey(keyFor('calibration_scan'),scanCalibration)
omsi.input.hotkey(keyFor('calibration_cycle'),cycleCalibration)
omsi.input.hotkey(keyFor('calibration_confirm'),confirmCalibration)
omsi.input.hotkey(keyFor('spawn'),function() spawn(nil) end)
omsi.input.hotkey(keyFor('action'),function() if R9 then commandR9() else confirm() end end)
omsi.input.hotkey(keyFor('reset'),function() if active() and math.abs(omsi.speed())<.05 then if R9 then clearAll();note('Wheelchair operation reset.') else clear() end end end)
omsi.input.hotkey(keyFor('settings'),function() if active() and omsi.plugin and omsi.plugin.show_settings then omsi.plugin.show_settings();omsi.ui.focus(true) end end)
omsi.input.hotkey(keyFor('release_mouse'),function() if active() and omsi.ui then omsi.ui.focus(false) end end)
omsi.every(.02,function() if fault then return end;local ok,e=pcall(R9 and multiTick or tick);if not ok then fault=true;if R9 then pcall(releaseBrake) end;note('WC stopped: '..tostring(e)) end end)
omsi.every(.25,function() if fault then return end;local ok,e=pcall(R9 and dutyR9 or duty);if not ok then fault=true;if R9 then pcall(releaseBrake) end;note('WC duty stopped: '..tostring(e)) end end)
