# Change log

## Build 19 final (31 December 2026)

### New

- **Stop and run the news.** Move the mouse over the news: a round button shows what the news does now. Green play: it runs. Grey pause: it stands still. Click it to change.
- In Snap, the button is in the middle of the news box. In other windows, it is in the middle of the last box at the right, and it works for all boxes.
- While the news stands still, the same story stays, also when new stories come in. The left and right edges still change the story. After you close and open the panel, the news runs again.
- **Full screen can run by itself.** The top bar has a new button. Grey Pause: it stands still, as when it opens. Green Play: the next story comes after the time of "Show each story for".

### Good to know

- The button is darker grey when there is nothing to turn, for example with one story.
- In full screen, each story that comes by counts as opened, as with the arrows. This matters only when "Read stories" is Hide or Delete.
- Your settings are kept. Tested on a pretend screen, not on the real Pi.

## Build 18 (31 December 2026)

### New

- **Story counter.** In Settings, each news site that is on shows how many stories it has now. "All sites" is the sum of these numbers.
- **Last sync.** Each news site shows the date and time when it last sent its stories, on or off. "never" means not yet. The times stay after a restart. If a site does not work, the last good time stays.
- **A question before a site is removed.** Your own sites have an X instead of "Remove". It asks first: Remove or Cancel.

### Changed

- Sites that are off have grey text.
- The Settings window is wider and lower. The help texts are shorter and stand to the right of the settings.
- The build number is in line with "Look for news every".

### Good to know

- Your settings are kept. After the update, a site shows "never" until its next sync.
- Tested on a pretend screen with pretend sites, not on the real Pi.

## Build 17 (30 December 2026)

- **Your own names have their own file.** The order of the cards, the timers, the pump and the word before "build" are now in `~/.config/zigbee-panel/home.json`. The program contains only examples.
- When you install it over build 16 or older, your names are copied into that file by themselves. Nothing changes on your screen.

## Build 16 (30 December 2026)

### New

- **Settings window.** "Sources" is now "Settings". Each setting is one bar with its choices next to each other.
- **Night mode.** Darker background, softer clock, text, buttons and photos: 20 - 06, 21 - 06, 22 - 06 or Always. Off at first.
- **Pump warning.** The pump's card turns orange when the pump runs longer than 15, 30 or 60 minutes, or 2 hours, and black again when it stops. 30 minutes at first.
- **Read stories: Keep, Hide or Delete.** Hidden stories come back when you choose Keep; deleted ones are gone for good.
- **Read means: Opened or Shown.** A story counts as read after you click it, or after it was in the news box once.
- **A bin for each site, and Purge all.** They remove the stories and photos at once. The same stories do not come back, also not after a restart.
- **Grey means: no effect now.** For example switches without a connection, or Custom without a saved size.
- **Bounce** when you choose something.

### Changed

- The clock is a little narrower. It is shorter in normal windows and a little larger in Snap.
- In normal windows the date stands halfway between the clock and the cards, and the four setting buttons are always visible. In Snap they still appear when the mouse is on the clock.
- Smooth round edges on all buttons, switches and the power menu, and sharper text.
- "Details" ends in line with the switches. In Snap, the second column of readings ends at the right edge.
- The full-screen view has equal margins. The Details window shows a scroll bar only when there is something to scroll.

### Good to know

- Your settings are kept. "Hide read stories" of build 15 becomes "Read stories: Hide".
- Smooth edges, the narrow clock and photos need `python3-pil.imagetk`. Without it the panel still works.
- Tested on a pretend 1920x1080 screen with pretend devices, not with a real pump.

## Build 15 (30 December 2026)

- Larger clock, centred together with the date.
- The setting buttons appear only while the mouse is at the top.
- Hide read stories: Off, Opened or Shown. The panel remembers them after a restart.
- Stories without a photo: larger title and body text, starting at the top. A photo that fails to load looks the same.

## Build 14 (30 December 2026)

- Hide video stories.
- The build number is shown in the Sources window.

Older builds are listed in [HANDOVER.md](HANDOVER.md).
