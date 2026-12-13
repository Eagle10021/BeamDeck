-- Living Traffic: personalities for BeamNG's AI traffic, and police that stop when the driver they chase has
-- pulled over.
--
-- Each traffic driver gets a type (cautious, calm, normal, hasty, speeder), fixed for that vehicle until it
-- respawns. The type sets how hard it drives (the AI's aggression), how long it waits at junctions, how much room
-- it keeps, and how far over the limit it goes: traffic drives in the AI's "legal" mode, which caps it at the
-- road speed limits in that vehicle's own copy of the road graph, so scaling those limits there makes it speed
-- (still slowing for bends and for lower limits ahead). Police and suspects keep the game's own settings.
--
-- Police: the game only switches a chasing car to "pull over" when it is still doing 8 m/s or more as it reaches
-- a stopped target; a slower car stays in chase mode and drives into the stopped car. Here any police car chasing
-- a driver who has stopped close by is told to pull over instead.
local M = {}

local TYPES = {                -- weight, aggression range, speed limit multiplier range, extra km/h, wait at junctions (s), room
  {name = "cautious", w = 0.08, aggr = {0.22, 0.30}, mul = {0.85, 0.95}, add = 0,  wait = {2.5, 3.5}, room = 0.36},
  {name = "calm",     w = 0.24, aggr = {0.28, 0.38}, mul = {0.95, 1.02}, add = 0,  wait = {2.0, 3.0}, room = 0.32},
  {name = "normal",   w = 0.38, aggr = {0.35, 0.50}, mul = {1.00, 1.10}, add = 3,  wait = {1.5, 2.5}, room = 0.27},
  {name = "hasty",    w = 0.20, aggr = {0.55, 0.75}, mul = {1.10, 1.22}, add = 6,  wait = {0.8, 1.5}, room = 0.22},
  {name = "speeder",  w = 0.10, aggr = {0.75, 1.00}, mul = {1.22, 1.40}, add = 10, wait = {0.5, 1.0}, room = 0.18},
}
local KMH = 1 / 3.6
local REAPPLY_S = 6            -- the game resets aggression on some events: it is sent again this often
local POLICE_STOP_MS = 1.2     -- a chased driver slower than this for STOP_HOLD_S has pulled over
local STOP_HOLD_S = 2.5        -- slowing for a bend or a bump is not pulling over

M.enabled = true
local drivers = {}             -- vehicle id -> {type, aggr, mul, add, wait, room, at}
local timer = 0

local function pickType(id)
  local rng = (id * 2654435761) % 4294967296 / 4294967296          -- the same type for the same vehicle id
  local acc = 0
  for _, t in ipairs(TYPES) do
    acc = acc + t.w
    if rng <= acc then return t end
  end
  return TYPES[#TYPES]
end

local function lerp(r, k) return r[1] + (r[2] - r[1]) * k end

local function makeDriver(id)
  local t = pickType(id)
  local k = ((id * 40503) % 1000) / 1000
  return {type = t.name, aggr = lerp(t.aggr, k), mul = lerp(t.mul, 1 - k), add = t.add * KMH,
          wait = lerp(t.wait, k), room = t.room, at = -1}
end

-- vehicle Lua: scale the road speed limits in this vehicle's copy of the map (kept: the original of each edge)
local SCALE = [[
local md = mapmgr and mapmgr.mapData
if md and md.graph then
  local mul, add = %f, %f
  if rrLT_graph ~= md.graph or rrLT_mul ~= mul or rrLT_add ~= add then
    for _, links in pairs(md.graph) do
      for _, e in pairs(links) do
        if type(e) == "table" and e.speedLimit then
          e.rrBase = e.rrBase or e.speedLimit
          e.speedLimit = e.rrBase * mul + add
        end
      end
    end
    rrLT_graph, rrLT_mul, rrLT_add = md.graph, mul, add
  end
end
ai.setAggression(%f)
ai.setParameters({trafficWaitTime = %f, awarenessForceCoef = %f})
]]

local function apply(veh, d)
  local obj = getObjectByID(veh.id)
  if not obj then return end
  obj:queueLuaCommand(string.format(SCALE, d.mul, d.add, d.aggr, d.wait, d.room))
end

local function roleName(veh)
  return veh.role and veh.role.name or "standard"
end

-- ---- police: a proper traffic stop, and tactics when the driver runs ----
local cops = {}               -- police vehicle id -> {phase, at, still, moving, pitAt, boxing}
local STOP_FOLLOW_M = 140     -- a chasing car this close when the driver stops comes in behind them
local RUN_MS = 12             -- faster than this: the driver is running
local PIT_EVERY_S = 9
local BOXING = false

local function vlua(id, cmd)
  local o = getObjectByID(id)
  if o then o:queueLuaCommand(cmd) end
end

local function rel(target, pos)
  -- (metres ahead of the target along its heading, metres to its right) for a point
  local dir = target.driveVec or (target.vel and target.vel:length() > 0.5 and target.vel:normalized()) or vec3(0, 1, 0)
  dir = vec3(dir.x, dir.y, 0):normalized()
  local right = vec3(dir.y, -dir.x, 0)
  local d = pos - target.pos
  return d:dot(dir), d:dot(right)
end

local function arrestTime()
  local ok, v = pcall(function() return gameplay_police.getPursuitVars().arrestTime end)
  return ok and v or 5
end

local function policeTactics(traffic, dt)
  local now = os.clockhp()
  local player = be:getPlayerVehicleID(0)
  local chasing = {}           -- target id -> list of chasing police
  for id, veh in pairs(traffic) do
    local role = veh.role
    if veh.isAi and role and role.name == "police" and role.flags and role.flags.pursuit and role.targetId and traffic[role.targetId]
       and (role.targetId == player or traffic[role.targetId].isPlayerControlled) then
      local c = cops[id] or {phase = "chase", at = now, still = 0, moving = 0, pitAt = 0}
      cops[id] = c
      local target = traffic[role.targetId]
      chasing[role.targetId] = chasing[role.targetId] or {}
      table.insert(chasing[role.targetId], {id = id, veh = veh, c = c})
      local dist = veh.pos:distance(target.pos)
      local ahead, side = rel(target, veh.pos)
      local tspeed = target.speed or 0
      c.still = tspeed <= POLICE_STOP_MS and c.still + dt or 0
      c.moving = tspeed > 6 and c.moving + dt or 0

      if (role.state == "chase" or role.state == "pullOver") and c.phase ~= "stop" and c.phase ~= "hold"
         and c.still > STOP_HOLD_S and dist <= STOP_FOLLOW_M then
        -- the driver has stopped: come in behind them (follow mode stops a car's length back); a car that is
        -- already ahead of them just stops where it is instead of turning round in front of them
        role.state = "rrStop"
        role.actionTimer = 0
        if ahead > 2 then
          vlua(id, 'ai.setMode("stop")')
          c.phase = "hold"
        else
          vlua(id, 'ai.setMode("follow")')
          vlua(id, 'ai.driveInLane("on")')
          c.phase = "stop"
        end
        vlua(id, 'electrics.set_lightbar_signal(1)')      -- lights on, siren off for the stop
        c.at = now
      elseif c.phase == "stop" and (veh.speed or 0) < 0.6 and dist < 25 then
        vlua(id, 'ai.setMode("stop")')                      -- in place behind them: stay there for the stop
        c.phase = "hold"
      elseif (c.phase == "stop" or c.phase == "hold") and c.moving > 1.2 then
        -- they drove off: back to the chase
        c.phase = "chase"
        pcall(function() role:setAction("chaseTarget") end)
      end
      if c.phase == "stop" or c.phase == "hold" then role.state = "rrStop" end

      -- running: ram harder, and try a PIT from the rear quarter
      local running = c.hard and tspeed > RUN_MS - 5 or tspeed > RUN_MS        -- some slack before it calms down again
      if c.phase == "chase" and role.state == "chase" and running then
        if not c.hard then
          vlua(id, 'ai.setAggressionMode("off")')
          vlua(id, 'ai.setAggression(1.15)')
          c.hard = true
        end
        local rs = (veh.speed or 0) - tspeed
        -- the cop's front level with the target's rear wheels: its centre no more than about 2 m behind the
        -- target's centre, alongside it (not behind it), and keeping up rather than dropping back
        if now - c.pitAt > PIT_EVERY_S and ahead > -2.2 and ahead < 0.8 and math.abs(side) > 1.5 and math.abs(side) < 3.0
           and rs > -1.5 and rs < 4 then
          -- alongside the rear corner at a matched speed: a short hard turn into it, then the AI drives again
          c.pitAt = now
          local steer = side < 0 and 0.45 or -0.45          -- the target is to the right of the cop when the cop is on its left
          vlua(id, string.format('ai.setMode("disabled"); input.event("steering", %f, 1); input.event("throttle", 0.7, 1)', steer))
          c.pitEnd = now + 0.7
        end
      elseif c.hard and (not running or c.phase ~= "chase") then
        vlua(id, 'ai.setAggression(0.9)')
        c.hard = false
      end
      if c.pitEnd and now >= c.pitEnd then
        c.pitEnd = nil
        vlua(id, 'input.event("steering", 0, 1); input.event("throttle", 0, 1); ai.setMode("chase")')
      end
    end
  end

  -- boxing: with two or more cars on a running driver, one that is ahead of them gets in front and slows down.
  -- Off: the game's chase AI already slows a car that is ahead of its target (to about the target's speed when
  -- close), so a second slow-down on top of it only made the police brake harder.
  for tid, list in pairs(BOXING and chasing or {}) do
    local target = traffic[tid]
    local running = (target.speed or 0) > RUN_MS
    local blocker
    for _, e in ipairs(list) do
      local ahead, side = rel(target, e.veh.pos)
      -- only a car that is in front, going the same way at about the same speed, and has stayed there a moment:
      -- a car closing in from the front or passing the other way is not boxing anyone
      local same = e.veh.vel and target.vel and e.veh.vel:length() > 5 and target.vel:length() > 5
                   and e.veh.vel:normalized():dot(target.vel:normalized()) > 0.85
      local paced = (e.veh.speed or 0) > (target.speed or 0) * 0.75
      if running and #list >= 2 and e.c.phase == "chase" and ahead > 6 and ahead < 50 and math.abs(side) < 5 and same and paced then
        e.c.frontFor = (e.c.frontFor or 0) + dt
      else
        e.c.frontFor = 0
      end
      if e.c.frontFor > 1.5 or (e.c.boxing and ahead > 3 and same) then
        blocker = blocker or e
      end
    end
    for _, e in ipairs(list) do
      if e == blocker then
        local want = math.max(8, (target.speed or 0) * 0.7)
        vlua(e.id, string.format('ai.setSpeedMode("set"); ai.setSpeed(%f)', want))
        e.c.boxing = true
      elseif e.c.boxing then
        vlua(e.id, 'ai.setSpeedMode("off")')
        e.c.boxing = false
      end
    end
  end

  -- a police car left with the cooldown flag after its cooldown has run out ignores being hit: clear it, as the
  -- game's own refresh would
  for id, veh in pairs(traffic) do
    local role = veh.role
    if role and role.name == "police" and role.flags and role.flags.cooldown and role.cooldownTimer == -1
       and not role.flags.pursuit and role.state ~= "disabled" then
      role.flags.cooldown = nil
    end
  end

  for id, c in pairs(cops) do
    local veh = traffic[id]
    local st = veh and veh.role and veh.role.state
    if not veh or not veh.role or not veh.role.targetId or (st ~= "rrStop" and st ~= "chase" and st ~= "pullOver") then
      if c.pitEnd then vlua(id, 'input.event("steering", 0, 1); input.event("throttle", 0, 1)') end
      if veh and (c.phase == "stop" or c.phase == "hold" or c.hard or c.boxing) then
        if st == "disabled" then
          c.waiting = true                                  -- the stop is over: the game holds it still for a while
        else
          -- back to normal traffic: follow mode, extra aggression or a set speed must not outlive the stop/chase
          pcall(function() veh:setAiMode() end)
          vlua(id, 'ai.setSpeedMode("legal")')
          cops[id] = nil
        end
      else
        cops[id] = nil
      end
    end
  end
end

local function onUpdate(dtReal, dtSim)
  if not M.enabled or not gameplay_traffic or not gameplay_traffic.getTrafficData then return end
  local ok, traffic = pcall(gameplay_traffic.getTrafficData)
  if not ok or type(traffic) ~= "table" then return end
  policeTactics(traffic, dtSim or dtReal)
  timer = timer + dtReal
  if timer < 1 then return end
  timer = 0
  local now = os.clockhp()
  for id, veh in pairs(traffic) do
    local rn = roleName(veh)
    if veh.isAi and rn ~= "police" and rn ~= "suspect" and not (veh.pursuit and veh.pursuit.mode and veh.pursuit.mode > 0) then
      local d = drivers[id]
      if not d then d = makeDriver(id); drivers[id] = d end
      if now - d.at >= REAPPLY_S then
        d.at = now
        apply(veh, d)
      end
    end
  end
  for id in pairs(drivers) do
    if not traffic[id] then drivers[id] = nil end
  end
end

local function onVehicleResetted(id) if drivers[id] then drivers[id].at = -1 end end
local function onVehicleDestroyed(id) drivers[id] = nil end

-- for the console and the tablet: who is driving what
M.getDrivers = function()
  local out = {}
  for id, d in pairs(drivers) do out[#out + 1] = {id = id, type = d.type, aggr = d.aggr, mul = d.mul} end
  return out
end
M.getCops = function() return cops end
M.setEnabled = function(on) M.enabled = on and true or false; for _, d in pairs(drivers) do d.at = -1 end end

M.onUpdate = onUpdate
M.onVehicleResetted = onVehicleResetted
M.onVehicleDestroyed = onVehicleDestroyed
return M
