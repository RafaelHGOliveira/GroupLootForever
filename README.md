# Group Loot Forever

<p align="center"><img src="Media/logo-256.png" width="200" alt="Group Loot Forever logo"></p>

A [WoW Forever](https://www.wowhead.com/forever) addon for group loot rolls (it also loads on
Classic Era, Anniversary, Mists Classic and Retail, not yet played there). It counts
who picked Need, Greed or Pass, and who has not picked yet. Hover for the names, in
class colours, each with its level.

On the game's own roll frame, each button gets a number in its corner and its tooltip
gets the names. The pending count, in gold, sits left of the Need and Greed buttons
(hover it for the names):

```
┌──────────────────────────────────────────┐
│ [icon] Electrocutioner Leg  2 [Need]² [Greed]¹ [Pass]¹ │
└──────────────────────────────────────────┘
          hover Need:  Need
                       Thrall (34)
```

After you pick, the addon keeps the item, pending count, and picks visible in the roll's
spot. Hover a count to see who made that pick. The winner, in their class colour with
their level, or the all-pass result stays for 4 seconds by default, then fades out. A Pass keeps
nothing on screen.

Type `/glf` or click the minimap button to open the options: keep the roll after **Need**, after
**Greed** (Disenchant and Transmog included), how long the result stays, and the minimap button
itself (drag it around the minimap), and the new version notice. All but the minimap button are also under
**Options → AddOns → Group Loot Forever**.

Disenchant and Transmog get a count too, once someone picks them. It all works in combat.

Drag a roll frame (or the `/glf test` one) by its background to move the whole stack; the spot is remembered.

When someone in your group or guild has a newer version of the addon, one line in the chat
tells you, at most once a week. The addon cannot reach the internet: players with it trade
their version in a hidden addon message. Untick it in the options window, or `/glf updates off`,
and it sends and hears nothing.

## Install

Get it from [CurseForge](https://www.curseforge.com/wow/addons/grouplootforever), or copy the `GroupLootForever` folder to
`World of Warcraft\_forever_\Interface\AddOns\GroupLootForever` (or the `Interface\AddOns` of
`_classic_era_`, `_anniversary_`, `_classic_` or `_retail_`), then log in or `/reload`.

## Commands

| Command | |
|---|---|
| `/glf` | open or close the options window |
| `/glf test` | a made-up roll on a copy of the game's roll frame; click a button to preview the waiting card and result |
| `/glf reset` | put the roll frames back where the game places them (after moving them by dragging) |
| `/glf results on`, `need`, `greed` or `off` | keep the roll and its result after Need and Greed, Need only, Greed only, or never |
| `/glf duration 6` | how many seconds the result stays, 3 to 30 (4 by default); without a number, shows it |
| `/glf updates on` or `off` | the chat line when someone in your group or guild has a newer version |
| `/glf debug` | turn the debug log on or off |

## How it knows

Each pick is read from the loot lines in chat ("Thrall has selected Need for: ..."), in
the game's own wording, so other languages work too. Who can roll is the group, online,
when the roll starts. The game's loot history, when it lists the players of a drop,
replaces that list and adds Transmog.

Someone out of range gets no roll. Unless the loot history says otherwise, they show as
pending until the roll ends.

## Debug log

Tick it with `/glf debug`, roll for something and `/reload`. The log is in
`WTF\Account\<account>\SavedVariables\GroupLootForever.lua`.

## Support

<a href="https://buymeacoffee.com/rafaelh9six"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="42"></a>
<a href="https://ko-fi.com/rafaelh9six"><img src="https://storage.ko-fi.com/cdn/kofi2.png?v=3" alt="Support me on Ko-fi" height="42"></a>

## License

MIT. See [LICENSE](LICENSE).
