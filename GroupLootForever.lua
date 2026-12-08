-- Group Loot Forever: counts who picked Need, Greed, Disenchant, Transmog or Pass on each
-- group loot roll, and who has not picked yet. Names show on hover, in class colours,
-- each with its level.
--
-- Where it shows: on the game's own roll frame while it is open, a number in the corner
-- of each button (its tooltip gets the names) and the pending count, in gold, left of the
-- Need and Greed buttons. When the game closes its frame, an optional read-only copy of it
-- (same item, buttons with their counts, and timer) stays in its spot until the roll ends,
-- then shows the result on the timer bar and fades out.
-- "Pending N" beside the frame, outside its right edge, showed on the /glf test copy but
-- not on a real roll (2026-11-23, cause not found), so the count now sits inside the frame.
-- The roll frame on this client, seen with /glf dump on 2026-11-22: GroupLootFrame1..4,
-- 277x67, each with .rollID, .Background, .Border, .IconFrame (.Icon, .Border), .Name,
-- .Timer (StatusBar) and .LootButtonContainer holding NeedButton, GreedButton,
-- PassButton and TransmogButton (atlas lootroll-toast-icon-<need|greed|pass|transmog>-up).
-- Older layouts (frame.NeedButton, GroupLootFrame1NeedButton) are tried too.
-- There is no GroupLootFrameTemplate, so /glf test clones GroupLootFrame1 part by part.
-- GroupLootContainer is hidden with no anchor until a roll shows: a frame anchored to it
-- is not drawn, so the copy uses the spot saved from a real roll frame.
--
-- Where the picks come from:
-- 1. The loot chat lines. Forever's GlobalStrings (build 1.60.1.70959, wago.tools) have
--    "|HlootHistory:%d|h[Loot]|h: %s has selected Need for: %s" and the like; the
--    patterns below are built from those globals, so another locale works too. Who can
--    roll is then the group, online, when the roll starts. Someone out of range gets no
--    roll and stays pending.
-- 2. C_LootHistory, the modern client's loot history (the "Waiting on:" list of the loot
--    rolls window). When it returns players for the drop, that list replaces the group.
-- Not confirmed in game (2026-11-22): what C_LootHistory returns on Forever. GaarLootForever
-- says CANCEL_LOOT_ROLL comes when you pick, so a roll ends only on the "won" or "Everyone
-- passed" line, when the history names a winner, at CANCEL_ALL_LOOT_ROLLS, or when the
-- roll time runs out. A bounded roll log survives reloads; /glf debug adds player details.
--
-- Nothing here is secure code: the counts update in combat. Names and chat
-- text can be secret values on the modern client; those are skipped.
--
-- Text sits only on button font strings (SetText): on Forever a separate font string
-- stayed blank in Rogue Poison (2026-11-19), for a reason never found.

local addon = {}
GroupLootForever = addon

local LOG_MAX = 1000
local TIMEOUT_EXTRA = 5 -- seconds past the roll time before a row is dropped anyway
local TEST_TIME = 30
local RESULT_TIME, RESULT_MIN, RESULT_MAX, FADE_TIME = 4, 3, 30, 0.4
local RESULT_SETTING = "GroupLootForeverShowResults"
local DURATION_SETTING = "GroupLootForeverResultDuration"
local NEED_SETTING = "GroupLootForeverNeedOnly"

local CATS = {
  { key = "pending", label = "Pending", color = "ffd100" },
  { key = "need", label = NEED or "Need", color = "40ff40" },
  { key = "greed", label = GREED or "Greed", color = "40c0ff" },
  { key = "de", label = ROLL_DISENCHANT or "Disenchant", color = "c080ff", optional = true },
  { key = "transmog", label = "Transmog", color = "ff80ff", optional = true },
  { key = "pass", label = PASS or "Pass", color = "b0b0b0" },
}
addon.CATS = CATS
local LABEL = {}
for _, cat in ipairs(CATS) do LABEL[cat.key] = cat end

-- The game's roll frame buttons, by category.
local BUTTONS = { need = "NeedButton", greed = "GreedButton", de = "DisenchantButton",
  transmog = "TransmogButton", pass = "PassButton" }

local function secret(v) return issecretvalue ~= nil and issecretvalue(v) end

local function log(fmt, ...)
  if not (GroupLootForeverDB and GroupLootForeverDB.log) then return end
  local args = { ... }
  for i = 1, select("#", ...) do
    local v = args[i]
    args[i] = secret(v) and "<secret>" or tostring(v):gsub("|", "||")
  end
  local line = format("%s %.2f " .. fmt, date("%H:%M:%S"), GetTime(), unpack(args, 1, select("#", ...)))
  local l = GroupLootForeverDB.log
  tinsert(l, line)
  while #l > LOG_MAX do tremove(l, 1) end
end

-- End lines go first: "Everyone passed on: %s" also matches "%s passed on: %s".
-- Your own lines go before everyone else's, so "You" is not read as a player name.
local LINES = {
  { "LOOT_ROLL_ALL_PASSED", "allPassed" },
  { "LOOT_ROLL_YOU_WON", "done", true },
  { "LOOT_ROLL_WON", "done" },
  { "LOOT_ROLL_YOU_WON_NO_SPAM_NEED", "done", true },
  { "LOOT_ROLL_YOU_WON_NO_SPAM_NEED_OFF_SPEC", "done", true },
  { "LOOT_ROLL_YOU_WON_NO_SPAM_GREED", "done", true },
  { "LOOT_ROLL_YOU_WON_NO_SPAM_DE", "done", true },
  { "LOOT_ROLL_YOU_WON_NO_SPAM_TRANSMOG", "done", true },
  { "LOOT_ROLL_WON_NO_SPAM_NEED", "done" },
  { "LOOT_ROLL_WON_NO_SPAM_NEED_OFF_SPEC", "done" },
  { "LOOT_ROLL_WON_NO_SPAM_GREED", "done" },
  { "LOOT_ROLL_WON_NO_SPAM_DE", "done" },
  { "LOOT_ROLL_WON_NO_SPAM_TRANSMOGRIFICATION", "done" },
  { "LOOT_ROLL_NEED_SELF", "need", true },
  { "LOOT_ROLL_NEED_SELF_OFF_SPEC", "need", true },
  { "LOOT_ROLL_GREED_SELF", "greed", true },
  { "LOOT_ROLL_DISENCHANT_SELF", "de", true },
  { "LOOT_ROLL_PASSED_SELF", "pass", true },
  { "LOOT_ROLL_PASSED_SELF_AUTO", "pass", true },
  { "LOOT_ROLL_NEED", "need" },
  { "LOOT_ROLL_GREED", "greed" },
  { "LOOT_ROLL_DISENCHANT", "de" },
  { "LOOT_ROLL_PASSED", "pass" },
  { "LOOT_ROLL_PASSED_AUTO", "pass" },
  { "LOOT_ROLL_PASSED_AUTO_FEMALE", "pass" },
}

-- "%s" and "%d" become captures; the player is the first "%s" (unless the line is your
-- own) and the item link is the last one.
local patterns
local function compile()
  patterns = {}
  for _, l in ipairs(LINES) do
    local fmt = _G[l[1]]
    if type(fmt) == "string" then
      local order = {}
      local p = fmt:gsub("%%([sd])", function(t) order[#order + 1] = t; return "\1" end)
      p = p:gsub("[%^%$%(%)%%%.%[%]%*%+%-%?]", "%%%0"):gsub("\1", "(.-)")
      local nameAt, linkAt
      for i, t in ipairs(order) do
        if t == "s" then nameAt = nameAt or i; linkAt = i end
      end
      tinsert(patterns, { pat = "^" .. p .. "$", cat = l[2], mine = l[3], nameAt = nameAt, linkAt = linkAt })
    end
  end
end

local function itemKey(link)
  return type(link) == "string" and not secret(link) and link:match("item:(%d+)") or nil
end

local function short(name)
  if type(name) ~= "string" or secret(name) then return nil end
  return Ambiguate and Ambiguate(name, "short") or name:match("^[^-]+")
end

-- Group member name -> unit.
local function units()
  local map, list = {}, {}
  if IsInRaid() then
    for i = 1, GetNumGroupMembers() do list[#list + 1] = "raid" .. i end
  else
    list[1] = "player"
    for i = 1, GetNumSubgroupMembers() do list[#list + 1] = "party" .. i end
  end
  for _, unit in ipairs(list) do
    local name = UnitName(unit)
    if name and not secret(name) then map[name] = unit end
  end
  return map
end

local rolls = {} -- active rolls, oldest first
addon.rolls = rolls
local finishedDrops = {}
local refresh, showResult, cloneFrame

local function finish(r, why, result)
  for i, x in ipairs(rolls) do
    if x == r then
      tremove(rolls, i)
      log("finish roll %s (%s)", r.id, why)
      if r.drop then
        finishedDrops[r.drop] = true
        C_Timer.After(60, function() finishedDrops[r.drop] = nil end)
      end
      if result then showResult(r, result) end
      refresh()
      return
    end
  end
end

-- Names in one category of a roll, sorted.
function addon.names(r, key)
  local list = {}
  for name in pairs(r.who) do
    if (r.choice[name] or "pending") == key then list[#list + 1] = name end
  end
  table.sort(list)
  return list
end

-- "Name (32)" with the name in its class colour.
function addon.describe(name, class, level)
  local color = class and RAID_CLASS_COLORS and RAID_CLASS_COLORS[class]
  local text = color and color.colorStr and ("|c" .. color.colorStr .. name .. "|r") or name
  return format("%s (%s)", text, (level and level > 0) and level or "??")
end

-- "Winner: Name (32)", the name in its class colour, from the group now or the roll start.
function addon.winner(r, name)
  local unit = units()[name]
  local class = r.class[name] or (unit and select(2, UnitClass(unit)))
  local level = unit and UnitLevel(unit) or r.level[name]
  return "Winner: " .. addon.describe(name, class, level)
end

local function startRoll(id, rollTime)
  for _, r in ipairs(rolls) do
    if r.id == id then return r end
  end
  local link = GetLootRollItemLink(id)
  local texture, name, _, quality = GetLootRollItemInfo(id)
  local r = { id = id, link = link, key = itemKey(link), texture = texture, name = name,
    quality = quality, who = {}, choice = {}, class = {}, level = {} }
  for n, unit in pairs(units()) do
    if UnitIsConnected(unit) then
      r.who[n] = true
      r.class[n] = select(2, UnitClass(unit))
      r.level[n] = UnitLevel(unit)
    end
  end
  tinsert(rolls, r)
  log("start roll %s item %s time %s", id, r.key, rollTime)
  rollTime = rollTime or (GetLootRollTimeLeft and GetLootRollTimeLeft(id))
  if type(rollTime) == "number" and not secret(rollTime) and rollTime > 0 then
    r.total = rollTime / 1000
    r.ends = GetTime() + r.total
    C_Timer.After(rollTime / 1000 + TIMEOUT_EXTRA, function() finish(r, "timeout") end)
  end
  refresh()
  return r
end
addon.startRoll = startRoll

local function onChat(msg)
  if type(msg) ~= "string" or secret(msg) then return end
  if not patterns then compile() end
  for _, p in ipairs(patterns) do
    local caps = { msg:match(p.pat) }
    if caps[1] then
      local key = itemKey(caps[p.linkAt])
      local who = p.mine and UnitName("player") or short(caps[p.nameAt])
      if secret(who) then who = nil end
      if GroupLootForeverDB.debug then
        log("chat %s item %s player %s", p.cat, key, who)
      else
        log("chat %s item %s", p.cat, key)
      end
      for _, r in ipairs(rolls) do
        if key and r.key == key then
          if p.cat == "allPassed" then finish(r, "chat", "Everyone passed"); return end
          if p.cat == "done" then
            finish(r, "chat", who and addon.winner(r, who) or "Roll complete")
            return
          end
          -- Two rolls for the same item: the pick goes to the oldest one still open for
          -- this player.
          if who and not r.choice[who] then
            r.who[who], r.choice[who] = true, p.cat
            refresh()
            return
          end
        end
      end
      return
    end
  end
end
addon.onChat = onChat

-- Enum.EncounterLootDropRollState on the modern client: NeedMainSpec 0, NeedOffSpec 1,
-- Transmog 2, Greed 3, NoRoll 4 (not picked yet), Pass 5.
local STATES
local function states()
  local E = Enum and Enum.EncounterLootDropRollState or {}
  return { [E.NeedMainSpec or 0] = "need", [E.NeedOffSpec or 1] = "need",
    [E.Transmog or 2] = "transmog", [E.Greed or 3] = "greed", [E.Pass or 5] = "pass" }
end

local function onHistory(encounterID, lootListID)
  local H = C_LootHistory
  if not (H and H.GetSortedInfoForDrop) then return end
  local tag = tostring(encounterID) .. ":" .. tostring(lootListID)
  if finishedDrops[tag] then return end
  local drop = H.GetSortedInfoForDrop(encounterID, lootListID)
  if type(drop) ~= "table" then log("history %s %s: no drop", encounterID, lootListID) return end
  local infos = type(drop.rollInfos) == "table" and drop.rollInfos or {}
  log("history %s item %s hasWinner %s allPassed %s players %d", tag, itemKey(drop.itemHyperlink),
    drop.winner ~= nil, drop.allPassed, #infos)
  if GroupLootForeverDB.debug then
    if drop.winner then log("  winner %s", drop.winner.playerName) end
    for _, info in ipairs(infos) do
      log("  %s %s state %s roll %s", info.playerName, info.playerClass, info.state, info.roll)
    end
  end
  local r
  for _, x in ipairs(rolls) do
    if x.drop == tag then r = x break end
  end
  if not r then
    local key = itemKey(drop.itemHyperlink)
    if not key then return end
    for _, x in ipairs(rolls) do
      if not x.drop and x.key == key then r = x break end
    end
  end
  if not r then return end
  r.drop = tag
  if #infos > 0 then
    STATES = STATES or states()
    local who, choice = {}, {}
    for _, info in ipairs(infos) do
      local name = short(info.playerName)
      if name then
        who[name] = true
        if type(info.playerClass) == "string" then r.class[name] = info.playerClass end
        -- The chat line can arrive before the history catches up: keep that pick.
        choice[name] = STATES[info.state] or r.choice[name]
      end
    end
    r.who, r.choice = who, choice
  end
  if drop.winner then
    local name = short(drop.winner.playerName)
    if name and type(drop.winner.playerClass) == "string" then r.class[name] = drop.winner.playerClass end
    finish(r, "history", name and addon.winner(r, name) or "Roll complete")
  elseif drop.allPassed then
    finish(r, "history", "Everyone passed")
  else
    refresh()
  end
end
addon.onHistory = onHistory

-- Tooltips --------------------------------------------------------------------------

-- Where the game opens its roll frames. GroupLootContainer has no anchor until a roll
-- shows (Forever 2026-11-22: "Button 256x1 hidden", no points), and a frame anchored to
-- it is not drawn. So: the container once it has an anchor, else where a real roll frame
-- was last seen (saved), else the bottom centre of the screen, a guess.
local function atRollFrames(f)
  f:ClearAllPoints()
  local c, at = GroupLootContainer, GroupLootForeverDB.rollAt
  if type(c) == "table" and c:GetNumPoints() > 0 then
    f:SetPoint("BOTTOM", c, "BOTTOM")
  elseif at then
    f:SetPoint("BOTTOM", UIParent, "BOTTOMLEFT", at[1], at[2])
  else
    f:SetPoint("BOTTOM", UIParent, "BOTTOM", 0, 200)
  end
end

-- Use screen coordinates: the native container can move or be hidden after a roll.
local function rollRect(frame)
  local x, y, w, h = frame:GetCenter(), frame:GetBottom(), frame:GetSize()
  if not (x and y and w and h and w > 0 and h > 0) then return end
  local s = frame:GetEffectiveScale() / UIParent:GetEffectiveScale()
  return { x = x * s, y = y * s, w = w * s, h = h * s, scale = s }
end

local function hideTooltip() GameTooltip:Hide() end

-- The names of one category on the tooltip. With a title, the tooltip is ours: it is
-- cleared and titled. Without, the lines go under what the game already put there.
local function nameLines(owner, r, key, title)
  local names = r and addon.names(r, key) or {}
  if #names == 0 then return end
  if title then
    GameTooltip:SetOwner(owner, "ANCHOR_TOP")
    GameTooltip:AddLine(title)
  end
  local map = units()
  for _, name in ipairs(names) do
    local unit = map[name]
    local level = unit and UnitLevel(unit) or r.level[name]
    local class = r.class[name] or (unit and select(2, UnitClass(unit)))
    GameTooltip:AddLine(addon.describe(name, class, level))
  end
  GameTooltip:Show()
end

local function showNames(self)
  nameLines(self, self.roll, self.cat.key, self.cat.label)
end

local function findButton(frame, key)
  local box = frame.LootButtonContainer
  if type(box) == "table" and type(box[key]) == "table" then return box[key] end
  if type(frame[key]) == "table" then return frame[key] end
  local name = frame.GetName and frame:GetName()
  return name and type(_G[name .. key]) == "table" and _G[name .. key] or nil
end

-- Your own name in a roll; "You" when the client has none (the /glf test without a group).
local function myName()
  local name = UnitName("player")
  return name and not secret(name) and name or "You"
end

-- Whether a roll keeps its card after your pick: results on, and with "Only my Need rolls",
-- once your Need is known (your own chat line comes after the game closes its frame).
local function keeps(r)
  local db = GroupLootForeverDB
  return db.showResults and (not db.needOnly or r.choice[myName()] == "need")
end

-- The buttons a roll frame shows, in CATS order: copies are reused only for the same set.
local function buttonLayout(frame)
  local keys = {}
  for _, cat in ipairs(CATS) do
    local b = BUTTONS[cat.key] and findButton(frame, BUTTONS[cat.key])
    if b and b:IsShown() then keys[#keys + 1] = cat.key end
  end
  return table.concat(keys, ",")
end

-- A texture of the copy takes the look of the same part of the roll it now shows (the
-- icon border follows the item quality).
local function syncTexture(to, from)
  if type(to) ~= "table" or type(from) ~= "table" then return end
  pcall(function()
    local atlas = from:GetAtlas()
    if atlas then to:SetAtlas(atlas) end
    to:SetVertexColor(from:GetVertexColor())
  end)
end

local function copyTexture(c, r)
  local atlas = r:GetAtlas()
  if atlas then
    c:SetAtlas(atlas)
  else
    c:SetTexture(r:GetTexture())
    c:SetTexCoord(r:GetTexCoord())
  end
  c:SetVertexColor(r:GetVertexColor())
  c:SetBlendMode(r:GetBlendMode())
end

-- Read-only copies of the game's roll frame, cloned like the /glf test one and kept outside
-- the game's frame pool: the same item, buttons and timer, the count on each button (names
-- on hover), the buttons you did not pick dimmed, and the state on the timer bar. Reused
-- after they close. If a copy cannot be made, no card shows.
local cards = {}
local copyFailed
local function newCard(source, layout)
  if copyFailed then return end
  local ok, card = pcall(cloneFrame, source)
  if not ok or type(card) ~= "table" then
    log("card copy failed: %s", card)
    copyFailed = true
    return
  end
  card:Hide()
  card:SetFrameStrata("DIALOG")
  card:EnableMouse(false)
  card.layout = layout
  card.picks = {}
  for key, name in pairs(BUTTONS) do
    local b = findButton(card, name)
    if b then
      b.cat = LABEL[key]
      b:EnableMouse(true)
      b:SetScript("OnEnter", showNames)
      b:SetScript("OnLeave", hideTooltip)
      local badge = CreateFrame("Button", nil, b)
      badge:EnableMouse(false)
      badge:SetSize(16, 12)
      badge:SetPoint("BOTTOMRIGHT", b, "BOTTOMRIGHT", 3, -2)
      badge:SetFrameLevel(b:GetFrameLevel() + 2)
      badge:SetNormalFontObject("NumberFontNormal")
      badge:Hide()
      b.badge = badge
      card.picks[key] = b
    end
  end
  local bar = type(card.Timer) == "table" and card.Timer or nil
  card.status = CreateFrame("Button", nil, card)
  card.status:SetNormalFontObject("GameFontHighlightSmall")
  card.status.cat = LABEL.pending
  card.status:SetScript("OnEnter", showNames)
  card.status:SetScript("OnLeave", hideTooltip)
  if bar then
    card.status:SetAllPoints(bar)
    card.status:SetFrameLevel(bar:GetFrameLevel() + 2)
    if bar.SetValue then
      bar:SetScript("OnUpdate", function(self)
        local r = card.roll
        if r and r.ends and not card.result then
          self:SetValue(math.max(0, (r.ends - GetTime()) / r.total))
        end
      end)
    end
  else
    card.status:SetPoint("BOTTOMLEFT", card, "BOTTOMLEFT", 10, 4)
    card.status:SetPoint("BOTTOMRIGHT", card, "BOTTOMRIGHT", -10, 4)
    card.status:SetHeight(14)
  end
  card.bar = bar
  -- The frame's background art (file 609618) has a hole, with an outline, where the timer
  -- bar sits; the bar's own background fills it, a colour the copy loses. With the bar
  -- hidden the result sat on nothing (2026-12-06), so a fill over the bar shows a band of
  -- the background cut from just above the hole (see fitFill).
  local bg = type(card.Background) == "table" and card.Background or nil
  if bar and bg then
    local ok, err = pcall(function()
      local layer, sub = bg:GetDrawLayer()
      local fill = card:CreateTexture(nil, layer or "BACKGROUND", nil, math.min((sub or 0) + 1, 7))
      copyTexture(fill, bg)
      fill:SetAllPoints(bar)
      fill:Hide()
      card.fill = fill
    end)
    if not ok then log("card background copy failed: %s", err) end
  end
  return card
end

-- Points the fill at the background 2 to 6 px above the bar's top: below the item name's
-- box and above the hole's outline, plain in the art. Needs the card placed on screen;
-- until then the fill stays hidden.
local function fitFill(card)
  local fill, bg, bar = card.fill, card.Background, card.bar
  if not fill then return end
  local ok, fit = pcall(function()
    local L, T, R, B = bg:GetLeft(), bg:GetTop(), bg:GetRight(), bg:GetBottom()
    local l, t, r = bar:GetLeft(), bar:GetTop(), bar:GetRight()
    if not (L and T and R and B and l and t and r) or R <= L or T <= B then return false end
    local ulx, uly, _, _, _, _, lrx, lry = bg:GetTexCoord()
    local function u(x) return ulx + (lrx - ulx) * (x - L) / (R - L) end
    local function v(y) return uly + (lry - uly) * (T - y) / (T - B) end
    fill:SetTexCoord(u(l), u(r), v(t + 6), v(t + 2))
    return true
  end)
  if ok and fit then fill:Show() else fill:Hide() end
end

local function holdCard(r)
  if not keeps(r) or not r.rect or type(r.source) ~= "table" then return end
  for _, card in ipairs(cards) do
    if card.roll == r then return card end
  end
  local layout = buttonLayout(r.source)
  local card
  for _, f in ipairs(cards) do
    if not f.roll and f.layout == layout then card = f break end
  end
  if not card then
    card = newCard(r.source, layout)
    if not card then return end
    cards[#cards + 1] = card
  end
  local quality = ITEM_QUALITY_COLORS and ITEM_QUALITY_COLORS[r.quality]
  local name = not secret(r.name) and r.name or "Group Loot"
  if type(card.Name) == "table" then
    card.Name:SetText(quality and quality.hex and (quality.hex .. name .. "|r") or name)
  end
  local icon = type(card.IconFrame) == "table" and card.IconFrame.Icon
  if type(icon) == "table" then icon:SetTexture(r.texture) end
  syncTexture(type(card.IconFrame) == "table" and card.IconFrame.Border or nil,
    type(r.source.IconFrame) == "table" and r.source.IconFrame.Border or nil)
  if card.bar and card.bar.SetValue then
    card.bar:SetValue(r.ends and math.max(0, (r.ends - GetTime()) / r.total) or 1)
  end
  if card.bar and not card.result then card.bar:Show() end
  if card.fill and not card.result then card.fill:Hide() end
  card.roll, card.status.roll = r, r
  card:SetAlpha(1)
  return card
end

local function closeCard(card)
  if GameTooltip:IsOwned(card.status) then hideTooltip() end
  for _, pick in pairs(card.picks) do
    if GameTooltip:IsOwned(pick) then hideTooltip() end
    pick.roll = nil
  end
  card:Hide()
  card:SetScript("OnUpdate", nil)
  card.roll, card.status.roll, card.result = nil, nil, nil
end

function showResult(r, result)
  local card = holdCard(r)
  if not card then return end
  if GameTooltip:IsOwned(card.status) then hideTooltip() end
  card.result = result
  card.status:SetText(result)
  card.status:EnableMouse(false)
  -- The result sits on the roll frame's own background: the empty timer bar goes away.
  if card.bar then card.bar:Hide() end
  fitFill(card)
  C_Timer.After(GroupLootForeverDB.resultDuration, function()
    if card.roll ~= r then return end
    local elapsed = 0
    card:SetScript("OnUpdate", function(self, dt)
      elapsed = elapsed + dt
      if elapsed >= FADE_TIME then
        closeCard(self)
        refresh()
      else
        self:SetAlpha(1 - elapsed / FADE_TIME)
      end
    end)
  end)
end

local function showCardPicks(card)
  local r = card.roll
  local mine = r.choice[myName()]
  for key, pick in pairs(card.picks) do
    local n = #addon.names(r, key)
    pick.roll = r
    if n > 0 then
      pick.badge:SetText(n)
      pick.badge:Show()
    else
      pick.badge:Hide()
    end
    pick:SetAlpha((mine and mine ~= key) and 0.4 or 1)
    if GameTooltip:IsOwned(pick) then
      if n > 0 then showNames(pick) else hideTooltip() end
    end
  end
end

local function placeCard(card, occupied)
  local r, rect = card.roll, card.roll.rect
  local y = rect.y
  -- A newly opened native roll can reuse this slot. Keep it clickable by moving the card up.
  local moved
  repeat
    moved = false
    for _, o in ipairs(occupied) do
      if o.id ~= r.id and math.abs(rect.x - o.x) < (rect.w + o.w) / 2
        and y < o.y + o.h + 6 and y + rect.h + 6 > o.y then
        y = o.y + o.h + 6
        moved = true
      end
    end
  until not moved
  occupied[#occupied + 1] = { x = rect.x, y = y, w = rect.w, h = rect.h, id = r.id }
  card:SetScale(rect.scale)
  card:SetSize(rect.w / rect.scale, rect.h / rect.scale)
  card:ClearAllPoints()
  card:SetPoint("BOTTOM", UIParent, "BOTTOMLEFT", rect.x / rect.scale, y / rect.scale)
  card:Show()
  if card.result then fitFill(card) end
end

-- The game's roll frame ---------------------------------------------------------------

local function rollFrames()
  local list, seen = {}, {}
  local function add(f)
    if type(f) == "table" and not seen[f] then seen[f] = true; list[#list + 1] = f end
  end
  for i = 1, 4 do add(_G["GroupLootFrame" .. i]) end
  add(GroupLootForeverTestFrame)
  local c = GroupLootContainer
  if type(c) == "table" and type(c.rollFrames) == "table" then
    for _, f in pairs(c.rollFrames) do add(f) end
  end
  return list
end

local function frameRoll(frame)
  local id = frame.rollID
  if id == nil or secret(id) or not frame:IsShown() then return nil end
  for _, r in ipairs(rolls) do
    if r.id == id then return r end
  end
end

-- What this addon adds to one roll frame, made once per frame (the game reuses them).
local decorated = {}
local function decorate(frame)
  local d = decorated[frame]
  if d then return d end
  d = { badges = {} }
  for key, name in pairs(BUTTONS) do
    local b = findButton(frame, name)
    if b then
      -- The number, on a frame of ours with the mouse off, so clicks reach the button.
      local badge = CreateFrame("Button", nil, b)
      badge.glfOwn = true
      badge:EnableMouse(false)
      badge:SetSize(16, 12)
      badge:SetPoint("BOTTOMRIGHT", b, "BOTTOMRIGHT", 3, -2)
      badge:SetFrameLevel(b:GetFrameLevel() + 2)
      badge:SetNormalFontObject("NumberFontNormal")
      badge:Hide()
      d.badges[key] = badge
      -- Runs after the game's own OnEnter, so the names go under its tooltip.
      b:HookScript("OnEnter", function(self)
        local r = frameRoll(frame)
        nameLines(self, r, key, not GameTooltip:IsOwned(self) and LABEL[key].label or nil)
      end)
    end
  end
  -- The pending count, left of the Need button's bottom corner: between Need and Greed.
  local need = findButton(frame, BUTTONS.need)
  if need then
    d.pending = CreateFrame("Button", nil, frame)
    d.pending.glfOwn = true
    d.pending:SetSize(20, 14)
    d.pending:SetPoint("RIGHT", need, "BOTTOMLEFT", -2, 0)
    d.pending:SetFrameLevel(need:GetFrameLevel() + 2)
    d.pending:SetNormalFontObject("NumberFontNormal")
    d.pending.cat = LABEL.pending
    d.pending:SetScript("OnEnter", showNames)
    d.pending:SetScript("OnLeave", hideTooltip)
    d.pending:Hide()
  end
  frame:HookScript("OnShow", function() refresh() end)
  frame:HookScript("OnHide", function()
    local r = d.roll
    if r then r.dismissed = true end
    refresh()
    -- The native container can move the remaining frames after OnHide returns.
    if GroupLootForeverDB.showResults then C_Timer.After(0, refresh) end
  end)
  decorated[frame] = d
  return d
end

function refresh()
  local occupied, active = {}, {}
  for _, frame in ipairs(rollFrames()) do
    local d = decorate(frame)
    local r = frameRoll(frame)
    d.roll = r
    if frame:IsShown() then
      local rect = rollRect(frame)
      if rect then
        rect.id = frame.rollID
        occupied[#occupied + 1] = rect
        if r then
          r.rect, r.source, r.dismissed = rect, frame, false
          if frame ~= GroupLootForeverTestFrame then GroupLootForeverDB.rollAt = { rect.x, rect.y } end
        end
      end
    end
    if r then active[r] = true end
    for key, badge in pairs(d.badges) do
      local n = r and #addon.names(r, key) or 0
      if n > 0 then
        badge:SetText(n)
        badge:Show()
      else
        badge:Hide()
      end
    end
    if d.pending then
      local n = r and #addon.names(r, "pending") or 0
      d.pending.roll = r
      if n > 0 then
        d.pending:SetText(format("|cff%s%d|r", LABEL.pending.color, n))
        d.pending:Show()
      else
        d.pending:Hide()
      end
    end
  end
  for _, r in ipairs(rolls) do
    if r.dismissed then
      active[r] = true
      holdCard(r)
    end
  end
  -- Placed from the lowest slot up, so cards pushed up by the game's frames keep the order
  -- their rolls had in the game's stack (ties: the older card first).
  local order, index = {}, {}
  for i, card in ipairs(cards) do
    order[i], index[card] = card, i
  end
  table.sort(order, function(a, b)
    local ya, yb = a.roll and a.roll.rect and a.roll.rect.y or 0, b.roll and b.roll.rect and b.roll.rect.y or 0
    if ya ~= yb then return ya < yb end
    return index[a] < index[b]
  end)
  for _, card in ipairs(order) do
    if card.roll then
      if not keeps(card.roll) or (not active[card.roll] and not card.result) then
        closeCard(card)
      else
        if not card.result then
          local n = #addon.names(card.roll, "pending")
          card.status:SetText(n > 0 and format("Waiting for rolls (%d)", n) or "Waiting for result")
          card.status:EnableMouse(n > 0)
          if GameTooltip:IsOwned(card.status) then
            if n > 0 then showNames(card.status) else hideTooltip() end
          end
        end
        showCardPicks(card)
        placeCard(card, occupied)
      end
    end
  end
end

-- /glf test: a made-up roll, on a copy of the game's roll frame, so it looks like the real
-- one. Forever has no GroupLootFrameTemplate to build one from (2026-11-22: "Couldn't find
-- inherited node"), so the copy is cloned from GroupLootFrame1, part by part: every shown
-- texture (same atlas, or file and tex coords, same draw layer), font string and child
-- frame, with the same sizes and anchors, and the same keys (.Name, .IconFrame.Icon,
-- .LootButtonContainer.NeedButton...). Nothing of the game's runs on it. A click simulates
-- a pick followed by a result. Without GroupLootFrame1 there is nothing to show it on.
local testFrame -- nil: not built yet; false: nothing to copy
local TEST_ICON = "Interface\\Icons\\INV_Sword_04"
local TEST_ITEM = "Electrocutioner Leg"
local FRAME_TYPES = { Button = "Button", StatusBar = "StatusBar" }

-- A hidden frame reports 0x0 for parts sized by two anchors; those keep the anchors only.
local function copySize(c, o)
  local w, h = o:GetSize()
  if w and h and w > 0 and h > 0 then c:SetSize(w, h) end
end

function cloneFrame(src, name)
  local map, made = {}, {}
  local function region(r, parent)
    if not r:IsShown() then return end
    local t, c = r:GetObjectType()
    if t == "Texture" then
      local layer, sub = r:GetDrawLayer()
      c = parent:CreateTexture(nil, layer, nil, sub)
      copyTexture(c, r)
    elseif t == "FontString" then
      c = parent:CreateFontString(nil, (r:GetDrawLayer()))
      c:SetFontObject(r:GetFontObject() or GameFontNormal)
      c:SetJustifyH(r:GetJustifyH())
      c:SetJustifyV(r:GetJustifyV())
    else
      return
    end
    copySize(c, r)
    c:SetAlpha(r:GetAlpha())
    map[r] = c
    made[#made + 1] = r
  end
  local function frame(f, parent)
    local c = CreateFrame(FRAME_TYPES[f:GetObjectType()] or "Frame", parent == UIParent and name or nil, parent)
    copySize(c, f)
    map[f] = c
    made[#made + 1] = f
    local bar = f.GetStatusBarTexture and f:GetStatusBarTexture()
    if bar then
      c:SetStatusBarTexture(bar:GetTexture())
      c:SetStatusBarColor(f:GetStatusBarColor())
      c:SetMinMaxValues(0, 1)
      c:SetValue(1)
    end
    for _, r in ipairs({ f:GetRegions() }) do
      if r ~= bar then region(r, c) end
    end
    for _, child in ipairs({ f:GetChildren() }) do
      -- Not this addon's own number and "Pending" hung on the real frame.
      if child:IsShown() and child.glfOwn ~= true then frame(child, c) end
    end
  end
  frame(src, UIParent)
  -- Anchors and keys once everything exists: a part may hang on a later one (the
  -- Transmog button sits on the Greed button).
  for _, s in ipairs(made) do
    local c = map[s]
    if s ~= src then
      c:ClearAllPoints()
      for i = 1, s:GetNumPoints() do
        local p, rel, rp, x, y = s:GetPoint(i)
        local to = map[rel]
        if to then c:SetPoint(p, to, rp, x, y) end
      end
    end
    for k, v in pairs(s) do
      if type(k) == "string" and map[v] then c[k] = map[v] end
    end
  end
  return map[src]
end

local function makeTestFrame()
  if testFrame ~= nil then return testFrame end
  if type(GroupLootFrame1) ~= "table" then
    testFrame = false
    return false
  end
  local ok, f = pcall(cloneFrame, GroupLootFrame1, "GroupLootForeverTestFrame")
  if not ok then
    log("test frame copy failed: %s", f)
    testFrame = false
    return false
  end
  f:Hide()
  f:SetFrameStrata("DIALOG")
  -- Set before decorate() hooks OnEnter: SetScript would drop that hook.
  for key, name in pairs(BUTTONS) do
    local b = findButton(f, name)
    if b then
      b:SetScript("OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:AddLine(LABEL[key].label)
        GameTooltip:Show()
      end)
      b:SetScript("OnLeave", hideTooltip)
    end
  end
  -- The game shows Transmog or Greed in the same spot; the copy keeps Greed.
  local transmog = findButton(f, "TransmogButton")
  if transmog then transmog:Hide() end
  local icon = type(f.IconFrame) == "table" and f.IconFrame.Icon
  if type(icon) == "table" then icon:SetTexture(TEST_ICON) end
  if type(f.Name) == "table" then f.Name:SetText("|cff0070dd" .. TEST_ITEM .. "|r") end
  testFrame = f
  return f
end
-- Debug log: a frame's named parts (keys and child frames), each with its type, size,
-- anchor, and for textures the atlas or file. Up to `depth` levels down.
local DUMP_MAX = 300
function addon.dump(obj, path, depth)
  local lines = 0
  local seen = {}
  local function describe(o)
    local t = o:GetObjectType()
    local s = t
    if o.GetSize then s = s .. format(" %dx%d", o:GetSize()) end
    if o.GetNumPoints and o:GetNumPoints() > 0 then
      local p, rel, rp, x, y = o:GetPoint(1)
      s = s .. format(" %s>%s.%s %d,%d", tostring(p), rel and (rel.GetDebugName and rel:GetDebugName() or "?") or "nil",
        tostring(rp), x or 0, y or 0)
    end
    if t == "Texture" then
      s = s .. " atlas=" .. tostring(o:GetAtlas()) .. " file=" .. tostring(o:GetTexture())
      local layer, sub = o:GetDrawLayer()
      s = s .. format(" layer=%s/%s", tostring(layer), tostring(sub))
    elseif t == "FontString" then
      s = s .. " font=" .. tostring(o:GetFontObject() and o:GetFontObject():GetName())
    end
    if o.IsShown then s = s .. (o:IsShown() and " shown" or " hidden") end
    return s
  end
  local function walk(o, p, d)
    if seen[o] or lines >= DUMP_MAX then return end
    seen[o] = true
    lines = lines + 1
    local ok, s = pcall(describe, o)
    log("dump %s %s", p, ok and s or ("error " .. tostring(s)))
    if d <= 0 then return end
    for k, v in pairs(o) do
      if type(k) == "string" and type(v) == "table" and type(v.GetObjectType) == "function" then
        walk(v, p .. "." .. k, d - 1)
      end
    end
    -- Unnamed parts: regions (textures, font strings) and child frames.
    if o.GetRegions then
      for i, r in ipairs({ o:GetRegions() }) do walk(r, p .. ":region" .. i, 0) end
    end
    if o.GetChildren then
      for i, c in ipairs({ o:GetChildren() }) do walk(c, p .. ":child" .. i, d - 1) end
    end
  end
  if type(obj) ~= "table" then log("dump %s: missing", path) return end
  walk(obj, path, depth)
end

local TEST = {
  { "Thrall", "SHAMAN", 34, "need" }, { "Jaina", "MAGE", 33, "greed" },
  { "Uther", "PALADIN", 35, "pass" }, { "Valeera", "ROGUE", 32 }, { "Rexxar", "HUNTER", 31 },
}
local function testRoll()
  local r = { id = "test", name = TEST_ITEM, quality = 3,
    texture = TEST_ICON, who = {}, choice = {}, class = {}, level = {},
    total = TEST_TIME, ends = GetTime() + TEST_TIME }
  for _, t in ipairs(TEST) do
    r.who[t[1]], r.class[t[1]], r.level[t[1]], r.choice[t[1]] = true, t[2], t[3], t[4]
  end
  for _, x in ipairs(rolls) do
    if x.id == "test" then finish(x, "test again") break end
  end
  local f = makeTestFrame()
  if f then f:Hide() end
  for _, card in ipairs(cards) do
    if card.roll and card.roll.id == "test" then closeCard(card) end
  end
  tinsert(rolls, r)
  C_Timer.After(TEST_TIME, function()
    for _, active in ipairs(rolls) do
      if active == r then
        finish(r, "test over")
        if f then f:Hide() end
        break
      end
    end
  end)
  if f then
    atRollFrames(f)
    f.rollID = "test"
    for key, name in pairs(BUTTONS) do
      local button = findButton(f, name)
      if button then
        button:SetScript("OnClick", function()
          local me = myName()
          r.who[me], r.choice[me] = true, key
          r.class[me], r.level[me] = select(2, UnitClass("player")), UnitLevel("player")
          f:Hide()
          if GroupLootForeverDB.showResults then
            C_Timer.After(2, function() finish(r, "test", addon.winner(r, "Thrall")) end)
          end
        end)
      end
    end
    f:Show()
  end
  refresh()
end
addon.testRoll = testRoll

local function setShowResults(value)
  GroupLootForeverDB.showResults = value
  refresh()
end

local function setNeedOnly(value)
  GroupLootForeverDB.needOnly = value
  refresh()
end

local function setResultDuration(value)
  if type(value) ~= "number" or value ~= value then value = RESULT_TIME end
  GroupLootForeverDB.resultDuration = math.max(RESULT_MIN, math.min(RESULT_MAX, math.floor(value + 0.5)))
end

local function registerSettings()
  if not (Settings and Settings.RegisterVerticalLayoutCategory and Settings.RegisterProxySetting
    and Settings.CreateCheckbox and Settings.RegisterAddOnCategory) then return end
  local category = Settings.RegisterVerticalLayoutCategory("Group Loot Forever")
  local setting = Settings.RegisterProxySetting(category, RESULT_SETTING, "boolean",
    "Show roll results", true, function() return GroupLootForeverDB.showResults end, setShowResults)
  Settings.CreateCheckbox(category, setting, "Keep the loot roll visible after your pick and show who won.")
  local needOnly = Settings.RegisterProxySetting(category, NEED_SETTING, "boolean",
    "Only my Need rolls", false, function() return GroupLootForeverDB.needOnly end, setNeedOnly)
  Settings.CreateCheckbox(category, needOnly, "Keep the roll and show who won only for items you picked Need on.")
  if Settings.CreateSliderOptions and Settings.CreateSlider then
    local duration = Settings.RegisterProxySetting(category, DURATION_SETTING, "number",
      "Result duration (seconds)", RESULT_TIME, function() return GroupLootForeverDB.resultDuration end, setResultDuration)
    local options = Settings.CreateSliderOptions(RESULT_MIN, RESULT_MAX, 1)
    if MinimalSliderWithSteppersMixin then options:SetLabelFormatter(MinimalSliderWithSteppersMixin.Label.Right) end
    Settings.CreateSlider(category, duration, options, "How long the winner stays visible before the roll fades out.")
  end
  Settings.RegisterAddOnCategory(category)
end

-- Events ----------------------------------------------------------------------------

local events = CreateFrame("Frame")
events:RegisterEvent("ADDON_LOADED")
events:SetScript("OnEvent", function(_, event, ...)
  if event == "ADDON_LOADED" then
    if ... ~= "GroupLootForever" then return end
    GroupLootForeverDB = GroupLootForeverDB or {}
    if type(GroupLootForeverDB.log) ~= "table" then GroupLootForeverDB.log = {} end
    if GroupLootForeverDB.showResults == nil then GroupLootForeverDB.showResults = true end
    GroupLootForeverDB.needOnly = GroupLootForeverDB.needOnly == true
    setResultDuration(GroupLootForeverDB.resultDuration)
    local version = C_AddOns.GetAddOnMetadata("GroupLootForever", "Version")
    local _, build = GetBuildInfo()
    log("loaded addon %s client build %s", version, build)
    GroupLootForeverDB.point = nil -- the removed panel's position
    for _, e in ipairs({ "START_LOOT_ROLL", "CANCEL_LOOT_ROLL", "CANCEL_ALL_LOOT_ROLLS",
      "CHAT_MSG_LOOT", "LOOT_HISTORY_UPDATE_DROP", "GROUP_ROSTER_UPDATE" }) do
      -- An event the client lacks would raise an error when registered.
      if not pcall(events.RegisterEvent, events, e) then log("no event %s", e) end
    end
    -- After a /reload in the middle of a roll.
    if GetActiveLootRollIDs then
      for _, id in ipairs(GetActiveLootRollIDs() or {}) do startRoll(id) end
    end
    local ok, err = pcall(registerSettings)
    if not ok then log("settings error %s", err) end
  elseif event == "START_LOOT_ROLL" then
    startRoll(...)
    -- The game may open its frame for this roll after this handler: look again.
    C_Timer.After(0, refresh)
  elseif event == "CANCEL_LOOT_ROLL" then
    log("cancel roll %s", ...)
    refresh()
  elseif event == "CANCEL_ALL_LOOT_ROLLS" then
    for i = #rolls, 1, -1 do
      if rolls[i].id ~= "test" then finish(rolls[i], "cancel all") end
    end
    for _, card in ipairs(cards) do
      if card.roll and card.roll.id ~= "test" then closeCard(card) end
    end
  elseif event == "CHAT_MSG_LOOT" then
    onChat(...)
  elseif event == "LOOT_HISTORY_UPDATE_DROP" then
    local ok, err = pcall(onHistory, ...)
    if not ok then log("history error %s", err) end
  elseif event == "GROUP_ROSTER_UPDATE" then
    if not IsInGroup() then
      for i = #rolls, 1, -1 do
        if rolls[i].id ~= "test" then tremove(rolls, i) end
      end
      for _, card in ipairs(cards) do
        if card.roll and card.roll.id ~= "test" then closeCard(card) end
      end
    end
    refresh()
  end
end)

SLASH_GROUPLOOTFOREVER1 = "/glf"
SlashCmdList.GROUPLOOTFOREVER = function(msg)
  msg = strtrim(strlower(msg or ""))
  local say = function(t) DEFAULT_CHAT_FRAME:AddMessage("|cff40c0ffGroup Loot Forever:|r " .. t) end
  if msg == "test" then
    testRoll()
    say(testFrame and format("a test roll for %d seconds.", TEST_TIME)
      or "no roll frame of the game's to copy: roll for something once, then try again.")
  elseif msg == "dump" then
    if not GroupLootForeverDB.debug then
      say("turn on /glf debug first.")
      return
    end
    -- The real roll frame and the test copy, part by part, into the debug log.
    addon.dump(GroupLootFrame1, "GroupLootFrame1", 3)
    addon.dump(GroupLootForeverTestFrame, "GroupLootForeverTestFrame", 3)
    for i, card in ipairs(cards) do addon.dump(card, "card" .. i, 3) end
    addon.dump(GroupLootContainer, "GroupLootContainer", 0)
    say("roll frames written to the debug log: /reload saves it.")
  elseif msg == "debug" then
    GroupLootForeverDB.debug = not GroupLootForeverDB.debug
    say("detailed logging " .. (GroupLootForeverDB.debug and "on." or "off.")
      .. " /reload saves the roll log.")
  elseif msg == "results on" or msg == "results need" or msg == "results off" then
    if msg ~= "results off" then setNeedOnly(msg == "results need") end
    setShowResults(msg ~= "results off")
    if Settings and Settings.NotifyUpdate then
      Settings.NotifyUpdate(RESULT_SETTING)
      Settings.NotifyUpdate(NEED_SETTING)
    end
    say("roll results " .. (not GroupLootForeverDB.showResults and "off."
      or GroupLootForeverDB.needOnly and "on, only for your Need rolls." or "on."))
  elseif msg == "duration" or msg:match("^duration%s") then
    local n = tonumber(msg:match("^duration%s+(%S+)$"))
    if n then
      setResultDuration(n)
      if Settings and Settings.NotifyUpdate then Settings.NotifyUpdate(DURATION_SETTING) end
    end
    say(format("results stay %d seconds; /glf duration <%d-%d> changes it.",
      GroupLootForeverDB.resultDuration, RESULT_MIN, RESULT_MAX))
  else
    say("/glf test (show a test roll), /glf results on|need|off, /glf duration <seconds>, /glf debug (toggle detailed logging), /glf dump (log roll frames).")
  end
end
