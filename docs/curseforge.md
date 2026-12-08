*Who picked what, and who is still deciding.*

When an item drops in your group, the roll window only shows your own choice. Group Loot Forever counts everyone's picks as they come in: how many chose Need, Greed or Pass, and how many have not picked yet. Hover to see who.

## At a glance

- **On the game's own roll window:** a number in the corner of the Need, Greed and Pass buttons, and the **pending** count in gold, left of Need and Greed.
- **Names on hover:** hover a button and its tooltip lists who picked it (the pending count lists who has not), each name in its class colour with the level in brackets, e.g. *Thrall (34)*.
- **After your pick**, the roll stays in its spot with the counts, your pick lit and how many are still deciding. Then it shows the winner, in their class colour with their level (or *Everyone passed*), for 4 seconds by default, and fades out. With several rolls at once, the held ones stack out of the way of the game's roll windows.
- **Disenchant and Transmog** get a count too, once someone picks them.
- **Works in combat**, and in any language: it reads the game's own loot messages.

## Commands

- `/glf test`: a made-up roll for 30 seconds on a copy of the game's roll window, to see it all without a group; click a button to preview the held roll and the result
- `/glf results on`, `/glf results need` or `/glf results off`: keep the roll after your pick and show the result for every roll, only for the items you picked Need on, or never (also under **Options → AddOns → Group Loot Forever**)
- `/glf duration 6`: how many seconds the result stays, 3 to 30 (4 by default)
- `/glf debug`: turn the debug log on or off

## FAQ

**Someone shows as pending but never picks.**
Players out of range of the loot get no roll. The addon counts everyone online in the group when the roll starts, so they stay pending until the roll ends, unless the game's loot history lists the real participants.

**Something looks wrong. What do I send?**
Type `/glf debug`, roll for some loot in a group, then `/reload`. Attach `WTF\Account\<account>\SavedVariables\GroupLootForever.lua` to a comment here or to a [GitHub issue](https://github.com/RafaelHGOliveira/GroupLootForever/issues).

## Supported versions

WoW Forever (1.60.1). This is a first version: feedback from real groups is welcome.

## Source

Code and issues: [github.com/RafaelHGOliveira/GroupLootForever](https://github.com/RafaelHGOliveira/GroupLootForever). Bug reports are welcome there too.

MIT license.
