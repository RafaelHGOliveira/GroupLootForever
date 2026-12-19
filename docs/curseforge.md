*Who picked what, and who is still deciding.*

When an item drops in your group, the roll window only shows your own choice. Group Loot Forever counts everyone's picks as they come in: how many chose Need, Greed or Pass, and how many have not picked yet. Hover to see who.

## At a glance

- **On the game's own roll window:** a number in the corner of the Need, Greed and Pass buttons, and the **pending** count in gold, left of Need and Greed.
- **Names on hover:** hover a button and its tooltip lists who picked it (the pending count lists who has not), each name in its class colour with the level in brackets, e.g. *Thrall (34)*.
- **After your Need or Greed**, the roll stays in its spot with the counts, your pick lit and how many are still deciding. Then it shows the winner, in their class colour with their level (or *Everyone passed*), for 4 seconds by default, and fades out. With several rolls at once, the held ones stack out of the way of the game's roll windows. Turn it off for Need, for Greed, or both.
- **Options window** from `/glf` or the minimap button.
- **Disenchant and Transmog** get a count too, once someone picks them.
- **Works in combat**, and in any language: it reads the game's own loot messages.
- **New version notice:** when someone in your group or guild has a newer version, one chat line tells you, at most once a week. Turn it off in the options.

## Commands

- `/glf`: open the options window (keep the roll after Need, after Greed, result duration, minimap button, new version notice)
- `/glf test`: a made-up roll for 30 seconds on a copy of the game's roll window, to see it all without a group; click a button to preview the held roll and the result
- `/glf reset`: put the roll frames back where the game places them (drag a roll frame to move them)
- `/glf results on`, `need`, `greed` or `off`: keep the roll and show who won after Need and Greed, Need only, Greed only, or never
- `/glf duration 6`: how many seconds the result stays, 3 to 30 (4 by default)
- `/glf updates on` or `off`: the new version notice
- `/glf debug`: turn the debug log on or off

## FAQ

**Someone shows as pending but never picks.**
Players out of range of the loot get no roll. The addon counts everyone online in the group when the roll starts, so they stay pending until the roll ends, unless the game's loot history lists the real participants.

**Something looks wrong. What do I send?**
Type `/glf debug`, roll for some loot in a group, then `/reload`. Attach `WTF\Account\YOUR_ACCOUNT\SavedVariables\GroupLootForever.lua` to a comment here or to a [GitHub issue](https://github.com/RafaelHGOliveira/GroupLootForever/issues).

## Supported versions

Made and played on WoW Forever (1.60.1). It also loads on Classic Era (1.15.9), Anniversary (2.5.6), Mists of Pandaria Classic (5.5.4) and Retail (12.1.7), built from Blizzard's own UI code for each, but not played there yet: a report from those clients, good or bad, is very welcome. On the Classic clients the picks come from the loot chat lines only, and only Need, Greed and Pass get a count on the roll window.

## Source

Code and issues: [github.com/RafaelHGOliveira/GroupLootForever](https://github.com/RafaelHGOliveira/GroupLootForever). Bug reports are welcome there too.

MIT license.

## Support

<a href="https://buymeacoffee.com/rafaelh9six"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="42"></a>
<a href="https://ko-fi.com/rafaelh9six"><img src="https://storage.ko-fi.com/cdn/kofi2.png?v=3" alt="Support me on Ko-fi" height="42"></a>
