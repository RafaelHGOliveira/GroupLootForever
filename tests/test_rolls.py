# /// script
# requires-python = ">=3.10"
# dependencies = ["lupa"]
# ///
"""Loads GroupLootForever.lua against a stubbed WoW API, plays loot roll events and chat
lines, and checks the counts on the game's roll frame and the names in the tooltips.
Run: uv run tests/test_rolls.py [-v]

The chat strings are Forever's own (GlobalStrings, build 1.60.1.70959, wago.tools). The shape of
C_LootHistory is the retail one, which a debug log from Forever showed too (December 2026).
"""
import pathlib
import sys

try:
    from lupa import lua51 as L
except ImportError:
    import lupa as L

ADDON = pathlib.Path(__file__).resolve().parent.parent / "GroupLootForever.lua"
VERBOSE = "-v" in sys.argv

STUBS = r"""
format, tinsert, tremove, strlower = string.format, table.insert, table.remove, string.lower
unpack = unpack or table.unpack
function strtrim(s) return (s:gsub("^%s+", ""):gsub("%s+$", "")) end
date = os.date
function GetTime() return 0 end
function GetBuildInfo() return "1.60.1", "71139", "", INTERFACE or 16001 end
C_AddOns = { GetAddOnMetadata = function() return "test-version" end }

LOOT_ROLL_PASSED = "|HlootHistory:%d|h[Loot]|h: %s passed on: %s"
LOOT_ROLL_ALL_PASSED = "|HlootHistory:%d|h[Loot]|h: Everyone passed on: %s"
LOOT_ROLL_WON = "|HlootHistory:%d|h[Loot]|h: %s won: %s"
LOOT_ROLL_YOU_WON = "|HlootHistory:%d|h[Loot]|h: You won: %s"
LOOT_ROLL_PASSED_SELF = "|HlootHistory:%d|h[Loot]|h: You passed on: %s"
LOOT_ROLL_GREED_SELF = "|HlootHistory:%d|h[Loot]|h: You have selected Greed for: %s"
LOOT_ROLL_NEED_SELF = "|HlootHistory:%d|h[Loot]|h: You have selected Need for: %s"
LOOT_ROLL_GREED = "|HlootHistory:%d|h[Loot]|h: %s has selected Greed for: %s"
LOOT_ROLL_NEED = "|HlootHistory:%d|h[Loot]|h: %s has selected Need for: %s"
LOOT_ROLL_YOU_WON_NO_SPAM_NEED = "|HlootHistory:%d|h[Loot]|h: You (Need - %d, Main-Spec) Won: %s"
LOOT_ROLL_YOU_WON_NO_SPAM_GREED = "|HlootHistory:%d|h[Loot]|h: You (Greed - %d) Won: %s"
LOOT_ROLL_WON_NO_SPAM_NEED = "|HlootHistory:%d|h[Loot]|h: %s (Need - %d, Main-Spec) Won: %s"
LOOT_ROLL_WON_NO_SPAM_GREED = "|HlootHistory:%d|h[Loot]|h: %s (Greed - %d) Won: %s"
LOOT_ROLL_PASSED_SELF_AUTO = "|HlootHistory:%d|h[Loot]|h: You automatically passed on: %s because you cannot loot that item."
LOOT_ROLL_PASSED_AUTO = "%s automatically passed on: %s because he cannot loot that item."
LOOT_ROLL_PASSED_AUTO_FEMALE = "%s automatically passed on: %s because she cannot loot that item."
LOOT_ROLL_DISENCHANT_SELF = "|HlootHistory:%d|h[Loot]|h: You have selected Disenchant for: %s"
LOOT_ROLL_DISENCHANT = "%s has selected Disenchant for: %s"
LOOT_ROLL_NEED_SELF_OFF_SPEC = "|HlootHistory:%d|h[Loot]|h: You have selected Need for: %s"
NEED, GREED, PASS, ROLL_DISENCHANT = "Need", "Greed", "Pass", "Disenchant"

RAID_CLASS_COLORS = {
  ROGUE = { colorStr = "fffff468" }, SHAMAN = { colorStr = "ff0070dd" },
  MAGE = { colorStr = "ff3fc7eb" }, PALADIN = { colorStr = "fff48cba" },
  HUNTER = { colorStr = "ffaad372" },
}
ITEM_QUALITY_COLORS = { [2] = { hex = "|cff1eff00" }, [3] = { hex = "|cff0070dd" } }

-- The group: unit -> { name, class, level, online, surname (a realm off Forever) }.
group = {}
raid = false
function IsInRaid() return raid end
function IsInGroup() return next(group) ~= nil end
function GetNumGroupMembers() local n = 0 for k in pairs(group) do n = n + 1 end return n end
function GetNumSubgroupMembers()
  local n = 0 for k in pairs(group) do if k:match("^party") then n = n + 1 end end return n
end
function UnitName(u) if group[u] then return group[u][1], group[u][5] end end
function UnitClass(u) return group[u] and group[u][2], group[u] and group[u][2] end
function UnitLevel(u) return group[u] and group[u][3] or 0 end
function UnitIsConnected(u) return group[u] and group[u][4] end
function Ambiguate(name) return (name:gsub("%-.*$", "")) end

items = {}
function link(id) return "|cff1eff00|Hitem:" .. id .. "::::::::32:::::|h[item" .. id .. "]|h|r" end
function GetLootRollItemLink(id) return items[id] and link(items[id]) end
function GetLootRollItemInfo(id) return "icon", items[id] and ("item" .. items[id]), 1, 2 end

timers = {}
C_Timer = { After = function(t, fn) tinsert(timers, { t = t, fn = fn }) end }
chat = {}
DEFAULT_CHAT_FRAME = { AddMessage = function(_, m) tinsert(chat, m) end }
SlashCmdList = {}

frames = {}
local M = {}
local function noop() end
-- A widget method (CamelCase) the stub lacks is a no-op; a missing data field is nil, as in
-- the game, so `frame.someField` checks in the addon see the truth.
local meta = { __index = function(_, k)
  if M[k] ~= nil then return M[k] end
  if type(k) == "string" and k:match("^%u") then return noop end
end }
local function newFrame(parent)
  local f = setmetatable({ scripts = {}, shown = true, parent = parent, width = 0 }, meta)
  tinsert(frames, f)
  return f
end
-- Show and Hide run OnShow / OnHide (the script, then a hook) when the state changes.
local function run(self, what)
  local sc = rawget(self, "scripts"); if sc and sc[what] then sc[what](self) end
  local h = rawget(self, "hooks"); if h and h[what] then h[what](self) end
end
function M:Show() if not rawget(self, "shown") then self.shown = true; run(self, "OnShow") end end
function M:Hide() if rawget(self, "shown") then self.shown = false; run(self, "OnHide") end end
function M:IsShown() return self.shown end
function M:SetScript(what, fn) self.scripts[what] = fn end
-- A texture is a region of its frame, as in the game: GetRegions lists it, GetChildren not.
function M:CreateTexture() local t = newFrame(self); t.texture = true; return t end
function M:GetRegions()
  local out = {}
  for _, f in ipairs(frames) do if rawget(f, "parent") == self and rawget(f, "texture") then tinsert(out, f) end end
  return unpack(out)
end
-- SetBackdrop exists only on a frame made with BackdropTemplate.
function M:SetBackdrop(b)
  if not rawget(self, "backdropTemplate") then error("SetBackdrop on a frame without BackdropTemplate") end
  self.backdrop = b
end
function M:GetBackdrop() return rawget(self, "backdrop") end
function M:SetText(t) self.text = t; self.fs = rawget(self, "fs") or newFrame(self); self.fs.text = t end
function M:GetText() return rawget(self, "text") end
function M:GetFontString() return rawget(self, "fs") end
function M:GetStringWidth()
  return #((rawget(self, "text") or ""):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) * 5
end
function M:SetWidth(w) self.width = w end
function M:GetWidth() return self.width end
function M:SetSize(w, h) self.width, self.height = w, h end
function M:GetSize() return self.width, self.height or 0 end
function M:GetHeight() return self.height or 0 end
function M:SetTexCoord(...) self.tc = { ... } end
function M:SetAlpha(a) self.alpha = a end
function M:GetAlpha() return self.alpha or 1 end
function M:EnableMouse(enabled) self.mouse = enabled end
function M:GetPoint()
  local p = rawget(self, "point")
  if p then return p[1], p[2], p[3], p[4], p[5] end
  return "TOP", UIParent, "TOP", 10, -20
end
UIParent = newFrame()
UIParent:SetSize(1280, 720)
-- The game's templates this client has; CreateFrame with another one raises an error.
-- Forever has no GroupLootFrameTemplate (seen in game, 2026-11-22); WeaponSwap's window
-- uses the three above in game.
templates = { BasicFrameTemplateWithInset = true, UICheckButtonTemplate = true, UIPanelButtonTemplate = true,
  BackdropTemplate = true }
function rollFrame(f)
  f.LootButtonContainer = newFrame(f)
  f.IconFrame = newFrame(f)
  f.Background = newFrame(f)
  f.Timer = newFrame(f)
  for _, k in ipairs(KEYS) do
    local b = newFrame(f.LootButtonContainer)
    b.key = k
    b.scripts.OnEnter = function(self) GameTooltip:SetOwner(self); GameTooltip:AddLine(k) end
    b.scripts.OnClick = function() error("the game's own click on a made-up roll") end
    f.LootButtonContainer[k] = b
  end
  f.scripts.OnShow = function() error("the game's own OnShow on a made-up roll") end
  return f
end
KEYS = { "NeedButton", "GreedButton", "PassButton", "TransmogButton" }
function CreateFrame(_, name, parent, template)
  if template and not templates[template] then error("no template " .. template) end
  local f = newFrame(parent)
  if template == "BackdropTemplate" then f.backdropTemplate = true end
  if name then _G[name] = f end
  if name == nil and parent == nil then events = f end
  return f
end
function M:HasScript() return true end
function M:GetChildren()
  local out = {}
  for _, f in ipairs(frames) do
    if rawget(f, "parent") == self and not rawget(f, "texture") then tinsert(out, f) end
  end
  return unpack(out)
end
function M:RegisterEvent(e) local r = rawget(self, "registered") or {}; r[e] = true; self.registered = r end
function M:HookScript(what, fn) local h = rawget(self, "hooks") or {}; h[what] = fn; self.hooks = h end
function M:GetFrameLevel() return 1 end
function M:CreateFontString() return newFrame(self) end
function M:SetChecked(v) self.checked = v end
function M:GetChecked() return rawget(self, "checked") end
UISpecialFrames = {}
function M:GetObjectType() return rawget(self, "texture") and "Texture" or "Frame" end
function M:GetNumPoints() return rawget(self, "point") and 1 or 0 end
function M:SetPoint(p, rel, rp, x, y) self.point = { p, rel, rp, x, y } end
function M:ClearAllPoints() self.point = nil end
function M:SetParent(p) self.parent = p end
function M:GetParent() return rawget(self, "parent") end

GameTooltip = setmetatable({ lines = {} }, meta)
function GameTooltip:SetOwner(owner) self.owner = owner; self.lines = {} end
function GameTooltip:IsOwned(owner) return rawget(self, "owner") == owner end
function GameTooltip:AddLine(t) tinsert(self.lines, t) end
function GameTooltip:Hide() self.owner = nil end
function GameTooltip:SetHyperlink(l) tinsert(self.lines, l) end
linked = {}
function HandleModifiedItemClick(l) tinsert(linked, l) end

-- The game's roll frame, Mainline layout: hidden until a roll opens it. Each button's own
-- OnEnter shows a tooltip with the button's name, as the game does.
rollFrame(CreateFrame("Frame", "GroupLootFrame1", UIParent)).shown = false
GroupLootFrame1.scripts.OnShow = nil
GroupLootFrame1:SetSize(277, 67)
function GroupLootFrame1:GetCenter() return 640, 213 end
function GroupLootFrame1:GetBottom() return 180 end
function M:GetCenter() return 640, self:GetBottom() + (self.height or 0) / 2 end
function M:GetBottom() return rawget(self, "point") and self.point[5] or 0 end
function M:GetEffectiveScale() return 1 end
function openFrame(id) GroupLootFrame1.rollID = id; GroupLootFrame1:Show() end
function closeFrame() GroupLootFrame1:Hide() end
-- The roll frame the helpers below look at.
function rf() return rollFrameUnderTest or GroupLootFrame1 end
-- The number on a button of the game's frame, or nil when hidden.
function badge(k)
  local b = rf().LootButtonContainer[k]
  for _, f in ipairs(frames) do
    if rawget(f, "parent") == b and f ~= rawget(b, "fs") and visible(f) then return f.text end
  end
end
-- The pending count on the game's frame, or nil when hidden.
function pendingLabel()
  for _, f in ipairs(frames) do
    if rawget(f, "parent") == rf() and rawget(f, "cat") and visible(f) then
      return (f.text:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""))
    end
  end
end
-- What the pending count hangs on: inside the frame, never outside its edge.
function pendingAnchor()
  for _, f in ipairs(frames) do
    if rawget(f, "parent") == rf() and rawget(f, "cat") then return f.point[2] end
  end
end
-- Hover a button of the game's frame: its own OnEnter, then the hooked one.
function enter(k)
  local b = rf().LootButtonContainer[k]
  GameTooltip.lines, GameTooltip.owner = {}, nil
  b.scripts.OnEnter(b)
  local h = rawget(b, "hooks"); if h and h.OnEnter then h.OnEnter(b) end
  return GameTooltip.lines
end

-- Your click on a button of the game's frame: the game's own click hides the frame (its
-- OnClick here is a guard, so the hide stands in for it), then the addon's hook runs.
function click(k)
  local b = rf().LootButtonContainer[k]
  rf():Hide()
  b.hooks.OnClick(b)
end

-- The minimap, 140 across, centred at 1200,700; the cursor for a drag.
Minimap = CreateFrame("Frame", "Minimap", UIParent)
Minimap:SetSize(140, 140)
function Minimap:GetCenter() return 1200, 700 end
cursor = { 0, 0 }
function GetCursorPosition() return cursor[1], cursor[2] end
mouseDown = false
function IsMouseButtonDown() return mouseDown end

-- History: [encounter:list] -> drop table.
history = {}
C_LootHistory = { GetSortedInfoForDrop = function(e, l) return history[e .. ":" .. l] end }

function fire(event, ...) events.scripts.OnEvent(events, event, ...) end

function visible(f)
  while f do
    if not rawget(f, "shown") then return false end
    f = rawget(f, "parent")
  end
  return true
end

-- Shown and with a place on screen: in the game a frame anchored to a frame with no points
-- (GroupLootContainer before any roll) has no rect and is not drawn.
function drawn(f)
  if not visible(f) then return false end
  local p = rawget(f, "point")
  while p and type(p[2]) == "table" and p[2] ~= UIParent do
    if p[2]:GetNumPoints() == 0 then return false end
    p = rawget(p[2], "point")
  end
  return true
end

function heldCard(id)
  for _, f in ipairs(frames) do
    if rawget(f, "status") and f.roll and f.roll.id == id and drawn(f) then return f end
  end
end

function runTimer(delay)
  for i, timer in ipairs(timers) do
    if timer.t == delay then table.remove(timers, i); timer.fn(); return end
  end
  error("no timer for " .. delay)
end

-- Each active roll as { item name, { "Need 1", ... } }: the counts the roll frame shows,
-- with Disenchant and Transmog only once someone picks them.
function shownRows()
  local out = {}
  for _, r in ipairs(GroupLootForever.rolls) do
    local counts = {}
    for _, cat in ipairs(GroupLootForever.CATS) do
      local n = #GroupLootForever.names(r, cat.key)
      if not cat.optional or n > 0 then tinsert(counts, cat.label .. " " .. n) end
    end
    tinsert(out, { r.name, counts })
  end
  return out
end

-- Tooltip lines when hovering the pending count on the game's frame.
function hoverPending()
  for _, f in ipairs(frames) do
    if rawget(f, "parent") == rf() and rawget(f, "cat") then
      GameTooltip.lines = {}
      f.scripts.OnEnter(f)
      return GameTooltip.lines
    end
  end
end
"""

PARTY = r"""
group = {
  player = { "Eraluna", "ROGUE", 32, true },
  party1 = { "Thrall", "SHAMAN", 34, true },
  party2 = { "Jaina", "MAGE", 33, true },
  party3 = { "Uther", "PALADIN", 35, true },
  party4 = { "Rexxar", "HUNTER", 31, false },
}
"""


def run(script, setup=PARTY, before=""):
    lua = L.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(before)
    lua.execute(STUBS)
    lua.execute(setup)
    lua.execute("GroupLootForeverDB = GroupLootForeverDB_seed")  # saved variables: nil unless a case seeds them
    lua.execute(ADDON.read_text(encoding="utf-8"))
    lua.execute('fire("ADDON_LOADED", "GroupLootForever")')
    return lua.execute(script)


def table(v):
    """Lua table (possibly nested) to Python lists."""
    if hasattr(v, "values"):
        return [table(x) for x in v.values()]
    return v


CASES = []


def case(name):
    def deco(fn):
        CASES.append((name, fn))
        return fn
    return deco


@case("a new roll: everyone online in the group is pending, the offline one is not")
def _():
    rows = table(run('items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); return shownRows()'))
    assert rows == [["item100", ["Pending 4", "Need 0", "Greed 0", "Pass 0"]]], rows


@case("picks from chat: someone's Need, your Greed, an automatic pass")
def _():
    rows = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED, 7, "Thrall", link(100)))
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_GREED_SELF, 7, link(100)))
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_PASSED_AUTO_FEMALE, "Jaina", link(100)))
      return shownRows()'''))
    assert rows[0][1] == ["Pending 1", "Need 1", "Greed 1", "Pass 1"], rows


@case("hover a count: class-coloured names with the level in brackets, sorted")
def _():
    lines = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED, 7, "Uther", link(100)))
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED, 7, "Thrall-Stormrage", link(100)))
      return { enter("NeedButton"), hoverPending(), enter("PassButton") }'''))
    need, pending, passed = lines
    assert need == ["NeedButton", "|cff0070ddThrall|r (34)", "|cfff48cbaUther|r (35)"], need
    assert pending == ["Pending", "|cfffff468Eraluna|r (32)", "|cff3fc7ebJaina|r (33)"], pending
    assert passed == ["PassButton"], passed  # nobody passed: only the game's own line


@case("Disenchant shows up only once someone picks it")
def _():
    rows = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_DISENCHANT, "Jaina", link(100)))
      return shownRows()'''))
    assert rows[0][1] == ["Pending 3", "Need 0", "Greed 0", "Disenchant 1", "Pass 0"], rows


@case("'Everyone passed' ends the roll and is not read as a player named Everyone")
def _():
    rows = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_ALL_PASSED, 7, link(100)))
      return shownRows()'''))
    assert rows == [], rows


@case("'You passed on' counts as your pass, not a player named You")
def _():
    lines = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_PASSED_SELF, 7, link(100)))
      return enter("PassButton")'''))
    assert lines == ["PassButton", "|cfffff468Eraluna|r (32)"], lines


@case("two rolls for the same item: a second pick by the same player goes to the second")
def _():
    rows = table(run(r'''
      items[1], items[2] = 100, 100
      fire("START_LOOT_ROLL", 1, 60000); fire("START_LOOT_ROLL", 2, 60000)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED, 7, "Thrall", link(100)))
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_GREED, 8, "Thrall", link(100)))
      return shownRows()'''))
    assert [r[1][1:3] for r in rows] == [["Need 1", "Greed 0"], ["Need 0", "Greed 1"]], rows


@case("a 'won' line ends the oldest roll for that item; other rolls stay")
def _():
    rows = table(run(r'''
      items[1], items[2] = 100, 200
      fire("START_LOOT_ROLL", 1, 60000); fire("START_LOOT_ROLL", 2, 60000)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_WON_NO_SPAM_NEED, 7, "Thrall", 87, link(100)))
      return shownRows()'''))
    assert [r[0] for r in rows] == ["item200"], rows


# ruRU strings (GlobalStrings on wago.tools, 2026-12-15): Forever's Need and Greed name the
# item first, without positions; Retail's and every client's Disenchant use "%2$s. %1$s".
# The game passes the player before the item. Lua 5.1's format has no "%2$s", so those
# lines are written out as the game prints them.
RU = PARTY + r'''
LOOT_ROLL_NEED = '"|HlootHistory:%d|h[Разыгрывается]|h: %s. %s: "Мне это нужно"."'
LOOT_ROLL_GREED = 'Разыгрывается: %2$s. %1$s: "Не откажусь".'
LOOT_ROLL_DISENCHANT = 'Разыгрывается: %2$s. %1$s: "Распылить".'
LOOT_ROLL_PASSED = '|HlootHistory:%d|h[Добыча]|h: %s отказывается от предмета "%s".'
LOOT_ROLL_WON_NO_SPAM_NEED = '|HlootHistory:%1$d|h[Добыча]|h: %2$s выигрывает предмет %4$s ("Нужно" – %3$d, основная специализация)'
'''


@case("ruRU: Need with the item first, Greed and Disenchant with positions, names with levels")
def _():
    out = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED, 7, link(100), "Thrall"))
      fire("CHAT_MSG_LOOT", "Разыгрывается: " .. link(100) .. '. Uther: "Не откажусь".')
      fire("CHAT_MSG_LOOT", "Разыгрывается: " .. link(100) .. '. Jaina: "Распылить".')
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_PASSED, 7, "Eraluna", link(100)))
      return { shownRows(), enter("NeedButton"), enter("GreedButton") }''', setup=RU))
    rows, need, greed = out
    assert rows[0][1] == ["Pending 0", "Need 1", "Greed 1", "Disenchant 1", "Pass 1"], rows
    assert need == ["NeedButton", "|cff0070ddThrall|r (34)"], need
    assert greed == ["GreedButton", "|cfff48cbaUther|r (35)"], greed


@case("ruRU: a positional 'won' line ends the roll")
def _():
    out = run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000)
      fire("CHAT_MSG_LOOT", "|HlootHistory:7|h[Добыча]|h: Thrall выигрывает предмет " .. link(100)
        .. ' ("Нужно" – 87, основная специализация)')
      return #shownRows()''', setup=RU)
    assert out == 0, out


@case("CANCEL_LOOT_ROLL keeps the roll: it may only mean you picked")
def _():
    rows = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); fire("CANCEL_LOOT_ROLL", 1)
      return shownRows()'''))
    assert len(rows) == 1, rows


@case("the roll time runs out: the roll goes away")
def _():
    out = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000)
      for _, t in ipairs(timers) do
        if t.t > 0 then t.fn(); return { t.t, #shownRows() } end
      end'''))
    assert out == [65, 0], out


@case("the game's frame open: numbers on its buttons, pending left of Need")
def _():
    out = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED, 7, "Thrall", link(100)))
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED, 7, "Uther", link(100)))
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_PASSED, 7, "Jaina", link(100)))
      return { badge("NeedButton") or "-", badge("GreedButton") or "-", badge("PassButton") or "-",
        badge("TransmogButton") or "-", pendingLabel() or "-",
        pendingAnchor() == GroupLootFrame1.LootButtonContainer.NeedButton }'''))
    assert out == [2, "-", 1, "-", "1", True], out


@case("hovering the game's Need button adds the names under its own tooltip")
def _():
    lines = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED, 7, "Thrall", link(100)))
      return { enter("NeedButton"), enter("GreedButton") }'''))
    assert lines == [["NeedButton", "|cff0070ddThrall|r (34)"], ["GreedButton"]], lines


@case("the native frame closes, but the roll waits in the same spot by default")
def _():
    out = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_GREED_SELF, 7, link(100)))
      closeFrame()
      local card = heldCard(1)
      return { shownRows(), badge("GreedButton") or "-", card.status.text, card.point[4], card.point[5] }'''))
    rows, greed, pending, x, y = out
    assert rows[0][1] == ["Pending 3", "Need 0", "Greed 1", "Pass 0"], rows
    assert (greed, pending, x, y) == ("-", "Waiting for rolls (3)", 640, 180), out


@case("the waiting card is a copy of the roll frame: counts on its buttons, your pick lit, names on hover")
def _():
    out = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_GREED_SELF, 7, link(100)))
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED, 7, "Thrall", link(100)))
      closeFrame()
      local card = heldCard(1)
      local box = card.LootButtonContainer
      local need, greed, pass = box.NeedButton, box.GreedButton, box.PassButton
      local copy = card ~= GroupLootFrame1 and box ~= GroupLootFrame1.LootButtonContainer
        and card.picks.need == need and not need.scripts.OnClick
      local waiting = card.status.text
      local counts = { need.badge.text, greed.badge.text, visible(pass.badge) }
      local lit = { need:GetAlpha(), greed:GetAlpha(), pass:GetAlpha() }
      need.scripts.OnEnter(need)
      local before = GameTooltip.lines
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED, 7, "Jaina", link(100)))
      local after = GameTooltip.lines
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_PASSED, 7, "Uther", link(100)))
      local waitingResult = card.status.text
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_WON, 7, "Thrall", link(100)))
      return { copy, waiting, counts, lit, before, after, waitingResult, card.status.text,
        need.badge.text, visible(pass.badge) and pass.badge.text }'''))
    assert out == [True, "Waiting for rolls (2)", [1, 1, False], [0.4, 1, 0.4],
                   ["Need", "|cff0070ddThrall|r (34)"],
                   ["Need", "|cff3fc7ebJaina|r (33)", "|cff0070ddThrall|r (34)"],
                   "Waiting for result", "Winner: |cff0070ddThrall|r (34)", 2, 1], out


@case("chat names the winner, class-coloured with the level, on the frame's background in the same card, holds for four seconds, then fades")
def _():
    out = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1); closeFrame()
      local card = heldCard(1)
      -- The game's geometry: the background 277x67 on its file's coords 0.25..0.5 x 0.5..1,
      -- the timer bar 190x7 at 3,2 from its bottom left.
      local bg, bar = card.Background, card.bar
      function bg:GetLeft() return 100 end; function bg:GetRight() return 377 end
      function bg:GetTop() return 267 end; function bg:GetBottom() return 200 end
      function bg:GetTexCoord() return 0.25, 0.5, 0.25, 1, 0.5, 0.5, 0.5, 1 end
      function bar:GetLeft() return 103 end; function bar:GetRight() return 293 end
      function bar:GetTop() return 209 end
      local hiddenBefore = not visible(card.fill)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_WON_NO_SPAM_NEED, 7, "Thrall", 87, link(100)))
      local same = heldCard(1) == card and not card.status.mouse and not visible(card.bar)
      local tc = card.fill.tc
      local filled = hiddenBefore and visible(card.fill) and visible(card.Background)
      local cut = { math.floor(tc[1] * 1108 + 0.5), math.floor(tc[2] * 1108 + 0.5),
        math.floor(tc[3] * 134 + 0.5), math.floor(tc[4] * 134 + 0.5) }
      local text, before = card.status.text, card:GetAlpha()
      runTimer(4)
      card.scripts.OnUpdate(card, 0.2)
      local fading = card:GetAlpha()
      card.scripts.OnUpdate(card, 0.25)
      local gone = heldCard(1) == nil
      fire("START_LOOT_ROLL", 2, 60000); openFrame(2); closeFrame()
      local reused = heldCard(2) == card and not visible(card.fill)
      return { same, filled, cut, text, before, fading, gone, reused }'''))
    assert out == [True, True, [280, 470, 119, 123], "Winner: |cff0070ddThrall|r (34)", 1, 0.5,
                   True, True], out


@case("the held roll's icon shows the item tooltip and Shift-click links it, before and after the result")
def _():
    out = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1); closeFrame()
      local icon = heldCard(1).IconFrame
      local function hover()
        GameTooltip.lines, GameTooltip.owner = {}, nil
        icon.scripts.OnEnter(icon)
        return GameTooltip:IsOwned(icon) and GameTooltip.lines[1]
      end
      local waiting = hover()
      icon.scripts.OnMouseUp(icon)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_WON_NO_SPAM_NEED, 7, "Thrall", 87, link(100)))
      local result = hover()
      runTimer(4); local card = heldCard(1)
      card.scripts.OnUpdate(card, 1)
      return { icon.mouse, waiting, linked[1], result, GameTooltip.owner == nil }'''))
    assert out == [True, "|cff1eff00|Hitem:100::::::::32:::::|h[item100]|h|r",
                   "|cff1eff00|Hitem:100::::::::32:::::|h[item100]|h|r",
                   "|cff1eff00|Hitem:100::::::::32:::::|h[item100]|h|r", True], out


@case("the winner can arrive while the native frame is still visible; all-pass can arrive after it closes")
def _():
    out = table(run(r'''
      items[1], items[2] = 100, 200
      fire("START_LOOT_ROLL", 1, 60000); openFrame(1)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_YOU_WON, 7, link(100)))
      local result = heldCard(1).status.text
      closeFrame()
      fire("START_LOOT_ROLL", 2, 60000); openFrame(2); closeFrame()
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_ALL_PASSED, 8, link(200)))
      return { result, heldCard(2).status.text }'''))
    assert out == ["Winner: |cfffff468Eraluna|r (32)", "Everyone passed"], out


@case("the waiting card moves aside when a new native roll reuses its slot")
def _():
    out = table(run(r'''
      items[1], items[2] = 100, 200
      fire("START_LOOT_ROLL", 1, 60000); openFrame(1); closeFrame()
      fire("START_LOOT_ROLL", 2, 60000); openFrame(2)
      local shifted = heldCard(1).point[5]
      closeFrame()
      local first, second = heldCard(1).point[5], heldCard(2).point[5]
      fire("CANCEL_ALL_LOOT_ROLLS")
      return { shifted, first, second, heldCard(1) == nil, heldCard(2) == nil }'''))
    assert out == [253, 180, 253, True, True], out


@case("three rolls at once: as you pick, the game closes frames and slides the rest down; "
      "no card covers a game frame or another card, and each result lands on its own card")
def _():
    out = table(run(r'''
      items[1], items[2], items[3] = 100, 200, 300
      -- The game stacks its frames 73 apart from 180 and slides them down when one closes.
      local f = { GroupLootFrame1 }
      for i = 2, 3 do
        f[i] = rollFrame(CreateFrame("Frame", "GroupLootFrame" .. i, UIParent))
        f[i].scripts.OnShow = nil
        f[i].shown = false
        f[i]:SetSize(277, 67)
      end
      function GroupLootFrame1:GetBottom() return rawget(self, "point") and self.point[5] or 180 end
      local function slot(frame, n) frame:SetPoint("BOTTOM", UIParent, "BOTTOM", 0, 180 + 73 * (n - 1)) end
      local function open(frame, id, n) frame.rollID = id; slot(frame, n); frame:Show() end
      for i = 1, 3 do fire("START_LOOT_ROLL", i, 60000); open(f[i], i, i) end
      -- Whether any two shown are closer than 73, then the bottoms of game frame 1, card 1,
      -- frame 2, card 2, frame 3, card 3 (false when not shown).
      local function layout()
        local ys, out = {}, { false }
        for i = 1, 3 do
          local c = heldCard(i)
          local fy, cy = visible(f[i]) and f[i].point[5], c and c.point[5]
          tinsert(out, fy or false); tinsert(out, cy or false)
          if fy then tinsert(ys, fy) end
          if cy then tinsert(ys, cy) end
        end
        table.sort(ys)
        for k = 2, #ys do if ys[k] - ys[k - 1] < 73 then out[1] = true end end
        return out
      end
      -- The addon looks again on the next frame (its zero-second timer), after the slide.
      local function nextFrame()
        for i = #timers, 1, -1 do
          if timers[i].t == 0 then table.remove(timers, i).fn() end
        end
      end
      -- You pick on the middle roll: its frame closes, the top one slides into its slot.
      f[2]:Hide(); slot(f[3], 2); nextFrame()
      local a = layout()
      -- Then on the bottom one: frame 3 slides to the bottom slot.
      f[1]:Hide(); slot(f[3], 1); nextFrame()
      local b2 = layout()
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_WON, 7, "Thrall", link(200)))
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_ALL_PASSED, 8, link(100)))
      local results = { heldCard(1).status.text, heldCard(2).status.text, visible(f[3]) and f[3].rollID }
      return { a, b2, results }'''))
    # Middle pick: frame 3 in slot 2, card 2 up in slot 3. Bottom pick: frame 3 in slot 1,
    # cards above it in their rolls' order: card 1 in slot 2, card 2 in slot 3.
    assert out[0] == [False, 180, False, False, 326, 253, False], out
    assert out[1] == [False, False, 253, False, 326, 180, False], out
    assert out[2] == ["Everyone passed", "Winner: |cff0070ddThrall|r (34)", 3], out


SETTINGS_STUB = r"""
  settings = {}
  Settings = {
    RegisterVerticalLayoutCategory = function(name) return name end,
    RegisterProxySetting = function(_, variable, _, _, default, get, set)
      settings[variable] = { default = default, get = get, set = set }
      return settings[variable]
    end,
    CreateCheckbox = function() end,
    RegisterAddOnCategory = function(category) registered = category end,
  }
"""


@case("0.4.0's saved off setting turns both off, and /glf results changes them mid-roll")
def _():
    out = table(run(r"""
      local db = GroupLootForeverDB
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1); closeFrame()
      local off = { heldCard(1) == nil, db.resultsNeed, db.resultsGreed, db.showResults == nil }
      SlashCmdList.GROUPLOOTFOREVER("results on")
      local on = { heldCard(1) ~= nil, db.resultsNeed, db.resultsGreed }
      SlashCmdList.GROUPLOOTFOREVER("results greed")
      local greed = { db.resultsNeed, db.resultsGreed, chat[#chat]:find("Greed only", 1, true) ~= nil }
      SlashCmdList.GROUPLOOTFOREVER("results need")
      local need = { db.resultsNeed, db.resultsGreed }
      SlashCmdList.GROUPLOOTFOREVER("results off")
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_WON, 7, "Thrall", link(100)))
      return { off, on, greed, need, { heldCard(1) == nil, db.resultsNeed, db.resultsGreed } }""",
        setup=PARTY + "GroupLootForeverDB_seed = { showResults = false }"))
    assert out == [[True, False, False, True], [True, True, True], [False, True, True], [True, False],
                   [True, False, False]], out


@case("Need on, Greed off: a Greed click keeps no card, a Need click keeps one and its result; "
      "a Pass keeps none even with both on")
def _():
    out = table(run(r"""
      items[1], items[2], items[3] = 100, 200, 300
      for i = 1, 3 do fire("START_LOOT_ROLL", i, 60000) end
      openFrame(1); click("GreedButton")
      local greed = heldCard(1) == nil
      openFrame(2); click("NeedButton")
      local need = heldCard(2) ~= nil
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED_SELF, 8, link(200)))
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_WON, 8, "Thrall", link(200)))
      local result = heldCard(2).status.text
      SlashCmdList.GROUPLOOTFOREVER("results on")
      openFrame(3); click("PassButton")
      return { greed, need, result, heldCard(3) == nil }""",
        setup=PARTY + "GroupLootForeverDB_seed = { resultsNeed = true, resultsGreed = false }"))
    assert out == [True, True, "Winner: |cff0070ddThrall|r (34)", True], out


@case("your chat line wins over the click: a Need cancelled and repicked as Greed drops the card")
def _():
    out = table(run(r"""
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000)
      openFrame(1); click("NeedButton")
      local held = heldCard(1) ~= nil
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_GREED_SELF, 7, link(100)))
      return { held, heldCard(1) == nil }""",
        setup=PARTY + "GroupLootForeverDB_seed = { resultsNeed = true, resultsGreed = false }"))
    assert out == [True, True], out


@case("the AddOns panel: Need and Greed checkboxes, on by default, write the saved settings")
def _():
    out = table(run(r"""
      local need, greed = settings.GroupLootForeverResultsNeed, settings.GroupLootForeverResultsGreed
      local before = { need.default, greed.default, need.get(), greed.get() }
      greed.set(false)
      return { before, GroupLootForeverDB.resultsNeed, GroupLootForeverDB.resultsGreed, registered }""",
        setup=SETTINGS_STUB))
    assert out == [[True, True, True, True], True, False, "Group Loot Forever"], out


@case("/glf opens and closes the options window; its checkboxes and - + change the settings")
def _():
    out = table(run(r"""
      SlashCmdList.GROUPLOOTFOREVER("")
      local w = GroupLootForeverOptions
      local opened = { visible(w), w.checks.resultsNeed.checked, w.checks.resultsGreed.checked,
        w.checks.minimap.checked, w.duration.text, UISpecialFrames[1] }
      local c = w.checks.resultsGreed
      c:SetChecked(false); c.scripts.OnClick(c)
      w.plus.scripts.OnClick(w.plus); w.plus.scripts.OnClick(w.plus); w.minus.scripts.OnClick(w.minus)
      SlashCmdList.GROUPLOOTFOREVER("results off")
      local synced = w.checks.resultsNeed.checked
      SlashCmdList.GROUPLOOTFOREVER("")
      return { opened, GroupLootForeverDB.resultsGreed, GroupLootForeverDB.resultDuration, w.duration.text,
        synced, visible(w) }""", setup=PARTY))
    assert out == [[True, True, True, True, "4 s", "GroupLootForeverOptions"], False, 5, "5 s", False,
                   False], out


@case("the minimap button: made at load on the minimap's edge, a click opens the window, a drag "
      "moves it, unticking hides it and it stays hidden after a reload")
def _():
    out = table(run(r"""
      local b = GroupLootForeverMinimapButton
      local at = { b.point[2] == Minimap, math.floor(b.point[4] + 0.5), math.floor(b.point[5] + 0.5) }
      b.scripts.OnClick(b)
      local opened = visible(GroupLootForeverOptions)
      cursor = { 1200, 900 } -- straight above the minimap's centre
      b.scripts.OnDragStart(b); b.scripts.OnUpdate(b); b.scripts.OnDragStop(b)
      local dragged = { GroupLootForeverDB.minimapAngle, math.floor(b.point[4] + 0.5), b.point[5] }
      local c = GroupLootForeverOptions.checks.minimap
      c:SetChecked(false); c.scripts.OnClick(c)
      return { at, opened, dragged, visible(b), GroupLootForeverDB.minimapHide }""", setup=PARTY))
    # 225 degrees at radius 70 + 5: 53 left and 53 down.
    assert out == [[True, -53, -53], True, [90, 0, 75], False, True], out
    hidden = run('return GroupLootForeverMinimapButton == nil',
                 setup=PARTY + "GroupLootForeverDB_seed = { minimapHide = true }")
    assert hidden is True, hidden


@case("the duration slider restores the saved value and controls when the next result fades")
def _():
    out = table(run(r'''
      local before = slider.get()
      slider.set(50)
      local clamped = slider.get()
      slider.set(18)
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1); closeFrame()
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_WON, 7, "Thrall", link(100)))
      runTimer(18)
      return { slider.default, before, clamped, GroupLootForeverDB.resultDuration,
        bounds, heldCard(1).scripts.OnUpdate ~= nil }''', setup=PARTY + r'''
          GroupLootForeverDB_seed = { resultDuration = 12 }
          Settings = {
            RegisterVerticalLayoutCategory = function(name) return name end,
            RegisterProxySetting = function(_, variable, _, _, default, get, set)
              return { variable = variable, default = default, get = get, set = set }
            end,
            CreateCheckbox = function() end,
            CreateSliderOptions = function(min, max, step) return { min, max, step } end,
            CreateSlider = function(_, setting, options) slider, bounds = setting, options end,
            RegisterAddOnCategory = function() end,
          }
        '''))
    assert out == [4, 12, 30, 18, [3, 30, 1], True], out


@case("/glf duration sets how long the next result stays, clamped; without a number it says")
def _():
    out = table(run(r'''
      SlashCmdList.GROUPLOOTFOREVER("duration 7")
      local set = GroupLootForeverDB.resultDuration
      SlashCmdList.GROUPLOOTFOREVER("duration 99")
      local clamped = GroupLootForeverDB.resultDuration
      SlashCmdList.GROUPLOOTFOREVER("duration 6")
      chat = {}
      SlashCmdList.GROUPLOOTFOREVER("duration")
      local said = chat[1]
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1); closeFrame()
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_WON, 7, "Thrall", link(100)))
      runTimer(6)
      return { set, clamped, GroupLootForeverDB.resultDuration, said:find("results stay 6 seconds", 1, true) ~= nil,
        heldCard(1).scripts.OnUpdate ~= nil }''', setup=PARTY))
    assert out == [7, 30, 6, True, True], out


@case("the frame reused for another roll shows that roll's counts")
def _():
    out = table(run(r'''
      items[1], items[2] = 100, 200
      fire("START_LOOT_ROLL", 1, 60000); fire("START_LOOT_ROLL", 2, 60000)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED, 7, "Thrall", link(100)))
      openFrame(2)
      return { badge("NeedButton") or "-", #shownRows() }'''))
    assert out == ["-", 2], out


@case("CANCEL_ALL_LOOT_ROLLS ends every roll")
def _():
    shown = run(r'''
      items[1], items[2] = 100, 200
      fire("START_LOOT_ROLL", 1, 60000); fire("START_LOOT_ROLL", 2, 60000)
      fire("CANCEL_ALL_LOOT_ROLLS")
      return #shownRows()''')
    assert shown == 0, shown


@case("loot history players replace the group, and its states are the picks")
def _():
    rows = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_GREED, 7, "Uther", link(100)))
      history["5:2"] = { itemHyperlink = link(100), rollInfos = {
        { playerName = "Thrall", playerClass = "SHAMAN", state = 0 },
        { playerName = "Jaina", playerClass = "MAGE", state = 4 },
        { playerName = "Uther", playerClass = "PALADIN", state = 4 },
        { playerName = "Eraluna", playerClass = "ROGUE", state = 5 } } }
      fire("LOOT_HISTORY_UPDATE_DROP", 5, 2)
      return shownRows()'''))
    # Uther's Greed came by chat before the history caught up: kept.
    assert rows[0][1] == ["Pending 1", "Need 1", "Greed 1", "Pass 1"], rows


# Names as a debug log from Forever shows them: UnitName gives the surname apart, the history
# and other players' chat lines give the full name.
SURNAMES = r"""
group = {
  player = { "Eraluna", "ROGUE", 49, true, "Shadowstep" },
  party1 = { "Nytehoof", "SHAMAN", 48, true, "Ashhorn" },
  party2 = { "Guh", "MAGE", 47, true, "Macau" },
}
function roster(me, mate, other)
  history["0:9"] = { itemHyperlink = link(100), rollInfos = {
    { playerName = "Eraluna Shadowstep", playerClass = "ROGUE", state = me },
    { playerName = "Nytehoof Ashhorn", playerClass = "SHAMAN", state = mate },
    { playerName = "Guh Macau", playerClass = "MAGE", state = other } } }
  fire("LOOT_HISTORY_UPDATE_DROP", 0, 9)
end
"""


@case("surnames: one entry per player from chat to history, with levels")
def _():
    out = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_GREED, 9, "Nytehoof Ashhorn", link(100)))
      local chat = shownRows()
      roster(4, 3, 4)
      local seen = { chat, shownRows(), enter("GreedButton"), hoverPending() }
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_GREED_SELF, 9, link(100)))
      seen[5] = shownRows()
      return seen''', setup=SURNAMES))
    chat, history, greed, pending, mine = out
    assert chat[0][1] == history[0][1] == ["Pending 2", "Need 0", "Greed 1", "Pass 0"], (chat, history)
    assert greed == ["GreedButton", "|cff0070ddNytehoof Ashhorn|r (48)"], greed
    assert pending == ["Pending", "|cfffff468Eraluna Shadowstep|r (49)", "|cff3fc7ebGuh Macau|r (47)"], pending
    assert mine[0][1] == ["Pending 1", "Need 0", "Greed 2", "Pass 0"], mine


@case("surnames: the held card dims the buttons you did not pick and names the winner's level")
def _():
    out = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1)
      click("GreedButton")
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_GREED_SELF, 9, link(100)))
      roster(3, 3, 5)
      local card = heldCard(1)
      local alphas = { card.picks.greed:GetAlpha(), card.picks.need:GetAlpha(), card.picks.pass:GetAlpha() }
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_WON_NO_SPAM_GREED, 9, "Nytehoof Ashhorn", 87, link(100)))
      return { alphas, card.status.text }''', setup=SURNAMES))
    assert out == [[1, 0.4, 0.4], "Winner: |cff0070ddNytehoof Ashhorn|r (48)"], out


@case("off Forever the second name is a realm, and stays out")
def _():
    lines = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_GREED, 9, "Nytehoof-Ashhorn", link(100)))
      return enter("GreedButton")''', setup=SURNAMES, before="INTERFACE = 120107"))
    assert lines == ["GreedButton", "|cff0070ddNytehoof|r (48)"], lines


@case("loot history with a winner ends the roll")
def _():
    out = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1); closeFrame()
      history["5:2"] = { itemHyperlink = link(100), winner = { playerName = "Thrall" }, rollInfos = {} }
      fire("LOOT_HISTORY_UPDATE_DROP", 5, 2)
      return { #shownRows(), heldCard(1).status.text }'''))
    assert out == [0, "Winner: |cff0070ddThrall|r (34)"], out


@case("repeating a completed history update cannot close a second roll for the same item")
def _():
    shown = run(r'''
      items[1], items[2] = 100, 100
      fire("START_LOOT_ROLL", 1, 60000); fire("START_LOOT_ROLL", 2, 60000)
      history["5:2"] = { itemHyperlink = link(100), winner = { playerName = "Thrall" }, rollInfos = {} }
      fire("LOOT_HISTORY_UPDATE_DROP", 5, 2)
      fire("LOOT_HISTORY_UPDATE_DROP", 5, 2)
      return #shownRows()''')
    assert shown == 1, shown


@case("a broken history call is logged, not raised")
def _():
    out = table(run(r'''
      C_LootHistory.GetSortedInfoForDrop = function() error("boom") end
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000)
      fire("LOOT_HISTORY_UPDATE_DROP", 5, 2)
      return GroupLootForeverDB.log'''))
    assert any("history error" in l for l in out), out


@case("the regular roll log survives reloads and keeps player names out")
def _():
    out = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED, 7, "Thrall", link(100)))
      fire("ADDON_LOADED", "GroupLootForever")
      fire("ADDON_LOADED", "GroupLootForever")
      return GroupLootForeverDB.log'''))
    assert sum("loaded addon test-version client build 71139" in line for line in out) == 3, out
    assert any("start roll 1 item 100" in line for line in out), out
    assert any("chat need item 100" in line for line in out), out
    assert all("Thrall" not in line for line in out), out


@case("the saved log stays bounded and dumps require detailed logging")
def _():
    out = table(run(r'''
      for i = 1, 1001 do fire("CANCEL_LOOT_ROLL", i) end
      SlashCmdList.GROUPLOOTFOREVER("dump")
      return GroupLootForeverDB.log'''))
    assert len(out) == 1000, len(out)
    assert all("dump " not in line for line in out), out
    assert out[0].endswith("cancel roll 2"), out[0]
    assert out[-1].endswith("cancel roll 1001"), out[-1]


@case("ordinary loot lines and other items change nothing")
def _():
    rows = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000)
      fire("CHAT_MSG_LOOT", "You receive loot: " .. link(100) .. ".")
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED, 7, "Thrall", link(999)))
      return shownRows()'''))
    assert rows[0][1] == ["Pending 4", "Need 0", "Greed 0", "Pass 0"], rows


@case("/glf test opens a copy of the game's roll frame with the counts on it, solo")
def _():
    out = table(run(r'''
      SlashCmdList.GROUPLOOTFOREVER("test")
      rollFrameUnderTest = GroupLootForeverTestFrame
      return { GroupLootForeverTestFrame.shown, badge("NeedButton") or "-", badge("GreedButton") or "-",
        badge("PassButton") or "-", pendingLabel() or "-", enter("NeedButton") }''', setup="group = {}"))
    shown, need, greed, passed, pending, tip = out
    assert (shown, need, greed, passed, pending) == (True, 1, 1, 1, "2"), out
    assert tip == ["Need", "|cff0070ddThrall|r (34)"], tip


@case("/glf test: a click previews the waiting card and the result")
def _():
    out = table(run(r'''
      SlashCmdList.GROUPLOOTFOREVER("test")
      local b = GroupLootForeverTestFrame.LootButtonContainer.GreedButton
      b.scripts.OnClick(b)
      local card = heldCard("test")
      local waiting = card.status.text
      local lit = card.picks.greed:GetAlpha() == 1 and card.picks.need:GetAlpha() == 0.4
      runTimer(2)
      return { GroupLootForeverTestFrame.shown, waiting, lit, card.picks.greed.badge.text,
        heldCard("test").status.text }''', setup="group = {}"))
    assert out == [False, "Waiting for rolls (2)", True, 2, "Winner: |cff0070ddThrall|r (34)"], out


@case("/glf test without GroupLootFrame1 to copy: says so")
def _():
    out = table(run(r'''
      local said
      DEFAULT_CHAT_FRAME = { AddMessage = function(_, t) said = t end }
      SlashCmdList.GROUPLOOTFOREVER("test")
      return { said }''', setup="group = {}; GroupLootFrame1 = nil"))
    assert "no roll frame" in out[0], out


@case("the copy is a clone: the same keys, not the game's scripts, not this addon's own parts")
def _():
    out = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1); closeFrame()
      SlashCmdList.GROUPLOOTFOREVER("test")
      local f = GroupLootForeverTestFrame
      local b = f.LootButtonContainer.NeedButton
      local ownParts = 0
      for _, x in ipairs(frames) do
        if rawget(x, "glfOwn") and rawget(x, "parent") == b then ownParts = ownParts + 1 end
      end
      return { f ~= GroupLootFrame1, b ~= GroupLootFrame1.LootButtonContainer.NeedButton,
        f.LootButtonContainer.TransmogButton.shown, ownParts }''', setup="group = {}"))
    # One number on the copy's Need button: its own, not also the one cloned from the real frame.
    assert out == [True, True, False, 1], out

@case("/glf dump logs the real roll frame and the copy (debug on)")
def _():
    out = table(run(r'''
      GroupLootForeverDB.debug = true
      SlashCmdList.GROUPLOOTFOREVER("test")
      SlashCmdList.GROUPLOOTFOREVER("dump")
      return GroupLootForeverDB.log''', setup="group = {}"))
    assert any(" dump GroupLootFrame1.LootButtonContainer" in l for l in out), out
    assert any(" dump GroupLootForeverTestFrame.LootButtonContainer" in l for l in out), out

@case("/glf test over: the copy closes and the roll is gone")
def _():
    out = table(run(r'''
      SlashCmdList.GROUPLOOTFOREVER("test")
      for _, t in ipairs(timers) do if t.t == 30 then t.fn() end end
      return { GroupLootForeverTestFrame.shown, #shownRows() }''', setup="group = {}"))
    assert out == [False, 0], out

@case("leaving the group clears the rolls")
def _():
    shown = run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000)
      group = {}; fire("GROUP_ROSTER_UPDATE")
      return #shownRows()''')
    assert shown == 0, shown


@case("roll frame position: container without anchor -> bottom centre guess, and drawn")
def _():
    out = table(run(r'''
      GroupLootContainer:Hide()
      SlashCmdList.GROUPLOOTFOREVER("test")
      local f = GroupLootForeverTestFrame
      local b = f.LootButtonContainer.GreedButton
      local t, copyDrawn = f.point, drawn(f)
      return { t[1], t[2] == UIParent, t[3], t[4], t[5], copyDrawn }''',
        setup="group = {}; GroupLootContainer = CreateFrame('Frame', nil, UIParent)"))
    assert out == ["BOTTOM", True, "BOTTOM", 0, 200, True], out


@case("roll frame position: a real roll frame seen -> saved, and the copy goes there")
def _():
    out = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1); closeFrame()
      SlashCmdList.GROUPLOOTFOREVER("test")
      local t = GroupLootForeverTestFrame.point
      return { GroupLootForeverDB.rollAt, t[3], t[4], t[5] }'''))
    assert out == [[640, 180], "BOTTOMLEFT", 640, 180], out


@case("roll frame position: the container once it has an anchor")
def _():
    out = table(run(r'''
      function GroupLootContainer:GetNumPoints() return 1 end
      SlashCmdList.GROUPLOOTFOREVER("test")
      local t = GroupLootForeverTestFrame.point
      return { t[1], t[2] == GroupLootContainer, t[3] }''',
        setup="group = {}; GroupLootContainer = CreateFrame('Frame', nil, UIParent)"))
    assert out == ["BOTTOM", True, "BOTTOM"], out


# The game's container: 256x1, a managed frame of BottomManagedFrameContainer (ManagedFrameSystem.lua):
# shown, it is added to showingFrames and parented to that container, whose Layout() anchors every
# shown child with a layoutIndex; hidden, it is removed and loses its anchor. ignoreFramePositionManager
# is checked only when adding. Its roll frames stack on it.
CONTAINER = r"""
group = {}
BottomManagedFrameContainer = CreateFrame('Frame', nil, UIParent)
local bottom = BottomManagedFrameContainer
bottom.showingFrames = {}
function bottom:Layout()
  for _, child in ipairs({ self:GetChildren() }) do
    if child:IsShown() and child.layoutIndex then
      child:ClearAllPoints()
      child:SetPoint('BOTTOM', UIParent, 'BOTTOMLEFT', 640, 180)
    end
  end
end
function bottom:UpdateFrame(frame)
  frame:ClearAllPoints()
  frame:SetParent(self)
  self:Layout()
end
function bottom:AddManagedFrame(frame)
  if frame.ignoreFramePositionManager or not frame:IsShown() then return end
  self.showingFrames[frame] = frame
  self:UpdateFrame(frame)
end
function bottom:RemoveManagedFrame(frame)
  if not self.showingFrames[frame] then return end
  self.showingFrames[frame] = nil
  frame:ClearAllPoints()
  self:Layout()
end
GroupLootContainer = CreateFrame('Frame', nil, UIParent)
GroupLootContainer:SetSize(256, 1)
GroupLootContainer.layoutParent, GroupLootContainer.layoutIndex, GroupLootContainer.reservedSize = bottom, 3, 100
GroupLootContainer.scripts.OnShow = function(self) self.layoutParent:AddManagedFrame(self) end
GroupLootContainer.scripts.OnHide = function(self) self.layoutParent:RemoveManagedFrame(self) end
-- GroupLootContainer_Update, when a roll comes or goes.
function rollsChanged() GroupLootContainer.layoutParent:Layout() end
bottom:AddManagedFrame(GroupLootContainer)
function GroupLootContainer:GetCenter() return self.point[4], self.point[5] end
-- The mover's OnUpdate: the one frame with that script once a drag started.
function mover()
  for _, f in ipairs(frames) do
    if rawget(f, "scripts").OnUpdate then return f end
  end
end
-- The container's place: anchor, parent, and whether the managed layout holds it.
function containerAt()
  local c = GroupLootContainer
  local p = c.point
  return { p and p[4] or -1, p and p[5] or -1, c:GetParent() == UIParent and 'UIParent' or 'managed',
    BottomManagedFrameContainer.showingFrames[c] ~= nil }
end
"""


@case("roll frame position: dragging the game's roll frame moves the container, saves the spot, "
      "and the drag ends with the button")
def _():
    out = table(run(r'''
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1)
      cursor, mouseDown = { 700, 300 }, true
      GroupLootFrame1.hooks.OnDragStart(GroupLootFrame1)
      cursor = { 800, 400 }
      mover().scripts.OnUpdate(mover())
      local c = GroupLootContainer.point
      local moved = { GroupLootForeverDB.rollMoved, c[1], c[2] == UIParent, c[3], c[4], c[5],
        GroupLootContainer.ignoreFramePositionManager, GroupLootFrame1.mouse }
      mouseDown, cursor = false, { 900, 900 }
      local m = mover(); m.scripts.OnUpdate(m)
      return { moved, GroupLootForeverDB.rollMoved, mover() == nil }''', setup=PARTY + CONTAINER))
    # A hundred pixels right and up of where the drag started: the base follows by the same.
    assert out[0] == [[740, 280], "BOTTOM", True, "BOTTOMLEFT", 740, 280, True, True], out
    assert out[1] == [740, 280] and out[2] is True, out


@case("roll frame position: the saved spot is back at load, and the game's layout is told to leave it")
def _():
    out = table(run(r'''
      local c = GroupLootContainer.point
      return { c[1], c[2] == UIParent, c[3], c[4], c[5], GroupLootContainer.ignoreFramePositionManager }''',
        setup=PARTY + CONTAINER + "GroupLootForeverDB_seed = { rollMoved = { 500, 250 } }"))
    assert out == ["BOTTOM", True, "BOTTOMLEFT", 500, 250, True], out
    # Never moved: the game's own place, and its layout is not touched.
    out = table(run(r'''
      return { GroupLootContainer.point[4], GroupLootContainer.ignoreFramePositionManager == true }''',
        setup=PARTY + CONTAINER))
    assert out == [640, False], out


@case("roll frame position: dragging the /glf test copy before the container has an anchor moves it "
      "there, and the copy follows")
def _():
    out = table(run(r'''
      GroupLootContainer:ClearAllPoints()
      SlashCmdList.GROUPLOOTFOREVER("test")
      local f = GroupLootForeverTestFrame
      cursor, mouseDown = { 700, 300 }, true
      f.hooks.OnDragStart(f)
      cursor = { 750, 350 }
      mover().scripts.OnUpdate(mover())
      local c, t = GroupLootContainer.point, f.point
      return { GroupLootForeverDB.rollMoved, c[4], c[5], t[2] == GroupLootContainer, drawn(f), f.mouse }''',
        setup=PARTY + CONTAINER))
    # The copy sat at the bottom centre guess (640, 200); the cursor moved 50 right, 50 up.
    assert out == [[690, 250], 690, 250, True, True, True], out


# A drag of the game's roll frame, 100 right and up of where it started, then the button up.
DRAG = r"""
  items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1)
  cursor, mouseDown = { 700, 300 }, true
  GroupLootFrame1.hooks.OnDragStart(GroupLootFrame1)
  cursor = { 800, 400 }
  mover().scripts.OnUpdate(mover())
  mouseDown = false
  mover().scripts.OnUpdate(mover())
"""


@case("roll frame position: the first drag of a session holds when the game's layout runs again "
      "(a roll comes or goes, the stack hides and shows)")
def _():
    out = table(run(DRAG + r'''
      local moved = containerAt()
      rollsChanged()
      local afterLayout = containerAt()
      GroupLootContainer:Hide()
      local hidden = containerAt()
      GroupLootContainer:Show()
      rollsChanged()
      return { moved, afterLayout, hidden, containerAt() }''', setup=PARTY + CONTAINER))
    # Where the drag put it, out of the managed layout and under UIParent, through all of it.
    assert out[0] == [740, 280, "UIParent", False], out
    assert out[1] == out[0], out
    assert out[2] == out[0], out  # hiding does not clear an anchor the layout no longer holds
    assert out[3] == out[0], out


@case("roll frame position: before any drag the game's layout keeps the container")
def _():
    out = table(run(r'''
      local first = containerAt()
      GroupLootContainer:Hide(); GroupLootContainer:Show()
      return { first, containerAt() }''', setup=PARTY + CONTAINER))
    assert out == [[640, 180, "managed", True], [640, 180, "managed", True]], out


@case("roll frame position: a saved spot off the screen is brought back inside it")
def _():
    # UIParent is 1280x720; the first roll frame is 100 high.
    for seed, want in (("{ 5000, 5000 }", [1280, 620]), ("{ -300, -40 }", [0, 0]), ("{ 400, 300 }", [400, 300])):
        out = table(run(r'''return containerAt()''',
            setup=PARTY + CONTAINER + "GroupLootForeverDB_seed = { rollMoved = %s }" % seed))
        assert out[:2] == want and out[2:] == ["UIParent", False], (seed, out)
    # Only what is shown moves: the saved spot itself is kept for a bigger screen.
    out = table(run(r'''return GroupLootForeverDB.rollMoved''',
        setup=PARTY + CONTAINER + "GroupLootForeverDB_seed = { rollMoved = { 5000, 5000 } }"))
    assert out == [5000, 5000], out
    # A drag past the edge stays on screen too.
    out = table(run(DRAG.replace("cursor = { 800, 400 }", "cursor = { 9000, 9000 }") + r'''
      return containerAt()''', setup=PARTY + CONTAINER))
    assert out[:2] == [1280, 620], out


@case("/glf reset: forgets the spot and gives the container back to the game's layout, shown or hidden")
def _():
    out = table(run(DRAG + r'''
      SlashCmdList.GROUPLOOTFOREVER("test")
      local copy = GroupLootForeverTestFrame
      local moved = containerAt()
      SlashCmdList.GROUPLOOTFOREVER("reset")
      local shown = containerAt()
      local saved, flag = GroupLootForeverDB.rollMoved, GroupLootContainer.ignoreFramePositionManager
      local follows = copy.point[2] == GroupLootContainer
      GroupLootContainer:Hide(); GroupLootContainer:Show()
      rollsChanged()
      return { moved, shown, saved == nil, flag == nil, follows, containerAt() }''',
        setup=PARTY + CONTAINER))
    assert out[0] == [740, 280, "UIParent", False], out
    assert out[1] == [640, 180, "managed", True], out
    assert out[2:5] == [True, True, True], out
    assert out[5] == [640, 180, "managed", True], out
    # Moved, the stack gone, then reset: the old spot's anchor is left on nothing, and the next
    # Show takes the container into the layout.
    out = table(run(DRAG + r'''
      GroupLootContainer:Hide()
      SlashCmdList.GROUPLOOTFOREVER("reset")
      local hidden, flag = containerAt(), GroupLootContainer.ignoreFramePositionManager
      GroupLootContainer:Show()
      rollsChanged()
      return { hidden, flag == nil, containerAt() }''', setup=PARTY + CONTAINER))
    assert out == [[-1, -1, "UIParent", False], True, [640, 180, "managed", True]], out
    # Never moved, or without the game's container: nothing breaks.
    run(r'''SlashCmdList.GROUPLOOTFOREVER("reset")''', setup=PARTY + CONTAINER)
    run(r'''SlashCmdList.GROUPLOOTFOREVER("reset")''', setup=PARTY)


@case("the removed panel's saved position is dropped at load")
def _():
    out = run(r'''return GroupLootForeverDB.point == nil''',
        setup=PARTY + "GroupLootForeverDB_seed = { point = { 'TOP', 'TOP', 10, -20 } }")
    assert out is True, out


# The Classic clients' roll frame (Era 1.15.9, Anniversary 2.5.6, Mists Classic 5.5.4 share
# LootFrame.xml in wow-ui-source): GroupLootFrameTemplate, the buttons on the frame itself, no
# Transmog or Disenchant, and a backdrop the game sets at OnShow (GroupLootFrame_OnShow), drawn
# by BackdropTemplateMixin as piece textures such as .Center.
CLASSIC = PARTY + r"""
local f = CreateFrame("Frame", "GroupLootFrame1", UIParent, "BackdropTemplate")
f.shown = false
f:SetSize(243, 84)
for _, k in ipairs({ "NeedButton", "GreedButton", "PassButton" }) do
  local b = CreateFrame("Button", nil, f)
  b.scripts.OnEnter = function(self) GameTooltip:SetOwner(self); GameTooltip:AddLine(k) end
  f[k] = b
end
f.IconFrame = CreateFrame("Button", nil, f)
f.IconFrame.Icon = f.IconFrame:CreateTexture()
f.Timer = CreateFrame("StatusBar", nil, f)
f.Name = f:CreateFontString()
f.SlotTexture = f:CreateTexture()
gameBackdrop = { bgFile = "Interface\\DialogFrame\\UI-DialogBox-Gold-Background", tile = true }
f.scripts.OnShow = function(self)
  self:SetBackdrop(gameBackdrop)
  self.Center = rawget(self, "Center") or self:CreateTexture()
end
function f:GetCenter() return 640, 213 end
function f:GetBottom() return 180 end
-- The number on a button of the Classic frame, or nil when hidden.
function classicBadge(frame, k)
  local b = frame[k]
  for _, x in ipairs(frames) do
    if rawget(x, "parent") == b and x ~= rawget(b, "fs") and visible(x) then return x.text end
  end
end
"""


@case("Classic roll frame: counts on its own Need, Greed and Pass buttons, and the pending count")
def _():
    out = table(run(r"""
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED, 7, "Thrall", link(100)))
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_PASSED, 7, "Jaina", link(100)))
      local f = GroupLootFrame1
      return { classicBadge(f, "NeedButton"), classicBadge(f, "GreedButton") or "none",
        classicBadge(f, "PassButton"), pendingLabel(), enter("NeedButton") }""",
        setup=CLASSIC + "function enter(k) local b = GroupLootFrame1[k]; GameTooltip.lines = {}; "
                        "b.scripts.OnEnter(b); b.hooks.OnEnter(b); return GameTooltip.lines end"))
    assert out == [1, "none", 1, "2", ["NeedButton", "|cff0070ddThrall|r (34)"]], out


@case("Classic roll frame: the held copy gets the game's backdrop of its own, not the piece textures")
def _():
    out = table(run(r"""
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_GREED_SELF, 7, link(100)))
      closeFrame()
      local card = heldCard(1)
      return { card ~= nil, card and card.backdrop == gameBackdrop, card and rawget(card, "Center") == nil,
        card and card.SlotTexture ~= nil, card and classicBadge(card, "GreedButton") }""", setup=CLASSIC))
    assert out == [True, True, True, True, 1], out


@case("/glf test on the Classic frame before any roll: the copy takes the game's non-BoP backdrop; "
      "Forever's frame gets none")
def _():
    out = table(run(r"""
      SlashCmdList.GROUPLOOTFOREVER("test")
      local b = GroupLootForeverTestFrame.backdrop
      return { b and b.bgFile, b and b.edgeSize, visible(GroupLootForeverTestFrame) }""", setup=CLASSIC))
    assert out == ["Interface\\DialogFrame\\UI-DialogBox-Background", 32, True], out
    out = run('SlashCmdList.GROUPLOOTFOREVER("test"); return GroupLootForeverTestFrame.backdrop == nil')
    assert out is True, out


@case("chat lines of the other clients: Era's won line with the roll after the item, Retail's "
      "picks without the [Loot] link and your own with [View Loot Rolls] after the item")
def _():
    # GlobalStrings from wago.tools: Era 1.15.9.71313, Retail 12.1.7.71423.
    era = run(r"""
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000); openFrame(1); closeFrame()
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_WON_NO_SPAM_NEED, 7, "Thrall", link(100), 87))
      return heldCard(1).status.text""",
        setup=PARTY + r"""LOOT_ROLL_WON_NO_SPAM_NEED = "|HlootHistory:%d|h[Loot]|h: %s won: %s |cff818181(Need - %d)|r" """)
    assert era == "Winner: |cff0070ddThrall|r (34)", era
    retail = table(run(r"""
      items[1] = 100; fire("START_LOOT_ROLL", 1, 60000)
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED, "Thrall", link(100)))
      fire("CHAT_MSG_LOOT", format(LOOT_ROLL_NEED_SELF, 7, link(100), 7))
      return shownRows()""", setup=PARTY + r"""
LOOT_ROLL_NEED = "%s has selected Need for: %s"
LOOT_ROLL_NEED_SELF = "|HlootHistory:%d|h[Loot]|h: You have selected Need for: %s |HlootHistory:%d|h|cnLOOT_LINK_COLOR:[View Loot Rolls]|r|h"
"""))
    assert retail == [["item100", ["Pending 2", "Need 2", "Greed 0", "Pass 0"]]], retail


VERSIONED = PARTY + r"""
C_AddOns = { GetAddOnMetadata = function() return "0.5.0" end }
sent, prefixes, guild, now = {}, {}, false, 1000000
C_ChatInfo = {
  RegisterAddonMessagePrefix = function(p) tinsert(prefixes, p) end,
  SendAddonMessage = function(p, text, channel) tinsert(sent, p .. " " .. text .. " " .. channel) end,
}
function IsInGuild() return guild end
function time() return now end
clock = 0
function GetTime() return clock end
function hear(version, channel, who) fire("CHAT_MSG_ADDON", "GroupLootFvr", version, channel, who) end
"""


@case("update notice: the version goes to the party and the guild after login, at most once a "
      "minute per channel")
def _():
    out = table(run(r"""
      guild = true
      runTimer(10); runTimer(5)
      local first = { unpack(sent) }
      fire("GROUP_ROSTER_UPDATE"); runTimer(5)
      local again = #sent
      clock = 60; runTimer(60)
      return { prefixes[1], first, again, sent[3] }""", setup=VERSIONED))
    first = sorted(out[1])
    assert out[0] == "GroupLootFvr" and first == ["GroupLootFvr 0.5.0 GUILD", "GroupLootFvr 0.5.0 PARTY"] \
        and out[2] == 2 and out[3] == "GroupLootFvr 0.5.0 PARTY", out


@case("update notice: a newer version heard prints once, then nothing for a week")
def _():
    out = table(run(r"""
      hear("0.6.0", "PARTY", "Thrall-Stormrage")
      local first = { unpack(chat) }
      hear("0.7.0", "PARTY", "Jaina")
      local saved, count = GroupLootForeverDB.newerVersion, #chat
      now = now + 7 * 24 * 3600
      runTimer(10)
      return { first, count, saved, chat[2] }""", setup=VERSIONED))
    assert out[0] == ["|cff40c0ffGroup Loot Forever:|r version 0.6.0 is out (Thrall has it); you have 0.5.0. "
                      "Update it on CurseForge, Wago or WowUp."], out
    assert out[1] == 1 and out[2] == "0.7.0", out
    # A week later, at login: the one heard in between.
    assert "version 0.7.0 is out (Jaina has it)" in out[3], out


@case("update notice: an older version heard gets ours in reply; the same version, a malformed one "
      "or another prefix gets nothing")
def _():
    out = table(run(r"""
      hear("0.5.0", "PARTY", "Eraluna"); hear("1.0", "PARTY", "Thrall"); hear("9.9.9-x", "PARTY", "Thrall")
      fire("CHAT_MSG_ADDON", "Stale-1.0", "GroupLootForever|9.9.9", "PARTY", "Thrall")
      local quiet = #timers
      hear("0.4.2", "PARTY", "Jaina"); runTimer(5)
      return { quiet, sent, #chat }""", setup=VERSIONED))
    assert out == [1, ["GroupLootFvr 0.5.0 PARTY"], 0], out


@case("update notice: at login, a version saved from an earlier session is told unless you "
      "have it already")
def _():
    told = run("runTimer(10); return chat[1]", setup=VERSIONED
               + "GroupLootForeverDB_seed = { newerVersion = '0.6.0', newerFrom = 'Uther' }")
    assert "version 0.6.0 is out (Uther has it); you have 0.5.0" in told, told
    out = table(run("runTimer(10); return { #chat, GroupLootForeverDB.newerVersion == nil }", setup=VERSIONED
                    + "GroupLootForeverDB_seed = { newerVersion = '0.5.0', newerFrom = 'Uther' }"))
    assert out == [0, True], out


@case("update notice off (/glf updates off, the window's checkbox): nothing sent, nothing heard")
def _():
    out = table(run(r"""
      SlashCmdList.GROUPLOOTFOREVER("updates off")
      fire("GROUP_ROSTER_UPDATE"); runTimer(10)
      hear("0.6.0", "PARTY", "Thrall")
      SlashCmdList.GROUPLOOTFOREVER("")
      return { #sent, #chat, GroupLootForeverOptions.checks.updates.checked, GroupLootForeverDB.updates }""",
        setup=VERSIONED))
    # The one chat line is the slash command's own answer.
    assert out == [0, 1, False, False], out


@case("update notice: no version in x.y.z in the .toc (a dev copy) sends nothing")
def _():
    out = run('fire("GROUP_ROSTER_UPDATE"); return #timers',
              setup=VERSIONED + "C_AddOns = { GetAddOnMetadata = function() return '@project-version@' end }")
    assert out == 0, out


failed = 0
for name, fn in CASES:
    try:
        fn()
        if VERBOSE:
            print("ok  ", name)
    except Exception as e:  # noqa: BLE001
        failed += 1
        print("FAIL", name, "-", repr(e))
print("ALL OK" if not failed else f"{failed} FAILED")
sys.exit(1 if failed else 0)
