# Zigbee Panel: handover

Build 17, Wednesday, 30 December 2026. File: `zigbee-panel-v17.py`.

This guide is for the owner, and for whoever changes the program next (a person or Claude).

## 1. What it is

A desktop window that shows and controls Zigbee2MQTT devices, with a big clock, a power menu and a news box. One Python file using Tkinter.

| | |
|---|---|
| Panel runs on | Raspberry Pi with the screen: DietPi, XFCE (xfwm4), 1920x1080, 27 px taskbar at the bottom, DejaVu Sans font |
| Devices are on | The other Pi (address and user are in `settings.json`): Mosquitto, Zigbee2MQTT, Node-RED |
| Connection | An SSH tunnel from the panel to Mosquitto. Nothing on the other Pi was changed except one added SSH key |
| Needs | `python3`, `python3-tk`, `openssh-client`; for photos also `python3-pil.imagetk` |

## 2. Install, go back, remove

Close the panel first.

```bash
python3 ~/Downloads/zigbee-panel-v17.py --install
```

It prints "Version 17 installed." The build is also shown at the bottom of the Settings window.

- **Go back:** run the same command with an older numbered file, such as `zigbee-panel-v16.py`. Settings are kept.
- **If photos are missing:** `sudo apt install -y python3-pil.imagetk`
- **See error messages:** `python3 ~/.local/share/zigbee-panel/zigbee-panel.py` in a terminal.
- **Remove:** delete `~/.local/share/zigbee-panel/`, `~/.config/zigbee-panel/` and the two `zigbee-panel.desktop` files (desktop and `~/.local/share/applications/`).

## 3. Files on the Pi

| Place | Content |
|---|---|
| `~/.local/share/zigbee-panel/` | the installed program and its icon |
| `~/.config/zigbee-panel/settings.json` | address, user and MQTT base topic |
| `~/.config/zigbee-panel/home.json` | your own names: `order`, `timers`, `motors`, `label` |
| `~/.config/zigbee-panel/id_ed25519` | **private key to the other Pi: never share it** |
| `~/.config/zigbee-panel/window.json` | Default, Custom, Always top, Snap, night mode, pump warning |
| `~/.config/zigbee-panel/news.json` | sites, times, photo layout, body text, hide videos, read stories |
| `~/.config/zigbee-panel/read.json` | short codes, no addresses: `read` (at most 5000) and `gone` for deleted and purged stories (at most 8000) |
| `~/.config/zigbee-panel/motors.json` | motor running time of today |
| `/dev/shm/zigbee-panel-<uid>/` | stories and photos, in memory only. Cleared by restart or power loss, as the owner asked |

The password is typed once to add the key. It is never saved.

## 4. Easy changes (top of the .py file)

| Name | Now | Meaning |
|---|---|---|
| `VERSION`, `BUILT` | 17, date | shown in Settings: change both for each new build |
| `ORDER`, `TIMERS`, `MOTORS`, `LABEL` | examples | the owner's real names are in `home.json`, never in the program |
| `SIZE` | 1180 x 850 | Default window |
| `SNAP_WIDTH` | 275 | Snap (1x6) width |
| `TITLE_SHIFT` | 46 | centres the title text over the clock |
| `DAY`, `DARKER`, `DAY_CARDS`, `NIGHT_CARDS` | | all colours, by day and at night |
| `GREY`, `GREY_TOP`, `GREY_WHITE` | | colours of what cannot be used now |
| `NIGHTS`, `PUMP_LIMITS` | | the choices of Night mode and Pump warning |
| `PRESETS` | 18 sites | news sites: name, address, feed, group |
| `KEEP` | 100 | stories kept per site |

Device names are compared without looking at capitals, spaces or underscores.

## 5. What it does

- **Cards:** always 2x3 in a normal window, 1x6 in Snap. Each has switches, readings, signal and Details.
- **Setting buttons:** Default, Custom, Always top, Snap. Default and Snap exclude each other. With Snap *and* Always top on, other windows use only the rest of the screen. In normal windows they are always visible beside the clock. In Snap they appear over the upper half of the clock while the mouse is on it; nothing moves. The maximize button is removed.
- **Clock:** the colon blinks. Clicking the clock opens Power off, Reboot, Log out and Screen off. They act at once. In Snap, click the part of the clock below the setting buttons.
- **Pump:** motor icon, green while the current is above 1 A. Shows Running/Stopped time and today's total. Counts only while the panel is open.
- **Pump warning:** the card turns orange when the pump runs longer than the chosen time (Off, 15, 30, 60 minutes, 2 hours; 30 at first) and black again when it stops.
- **Night mode:** Off (at first), 20 - 06, 21 - 06, 22 - 06 or Always. Darker background, softer clock, text, buttons and photos. The title bar belongs to XFCE and stays light.
- **Grey:** whatever has no effect or cannot be used now is grey: switches without a connection or of an offline device, Custom without a saved size, Read means with Keep, bins of empty sites, news settings without sites, the arrows of the full view with one story. An offline device can still be tried: its switch only looks grey.
- **News box:** photo with the title on top; the left and right edges glow on hover and turn the page; Settings appears on hover; clicking the site name shows one site only. Without a photo, or if it does not load: a larger title and body text from the top (at most 3 lines, 8 in Snap).
- **Full-screen photo:** previous, next, Text (up to 3 lines of body text), Open site, Close. Clicking the title or Open site closes the view first, then opens the website.
- **Settings window:** sites, a bin for each site, Purge all, add a site, the news settings as bars, Night mode, Pump warning, build number.
- **Read stories:** Keep (at first), Hide (they come back with Keep) or Delete (gone for good). **Read means:** Opened (after a click) or Shown (after it was in the news box once). With Hide and Shown, the left edge brings the last page back. Nothing counts as shown while the window is minimised, Screen off is on, the mouse is on the news box or the full view is open; it does count while another window covers the panel. Opened stories are saved at once, shown ones every 5 minutes and at closing, to spare the SD card.
- **Bin, Purge all:** act at once, without a question or undo. Sites send the same stories again and again, so the panel keeps a short code of each removed story and skips it, also after a restart.
- **After a restart or power loss** the stories in memory are gone. The panel then loads the newest ones again, which are often the same.
- **Hide video stories:** off by default. A story counts as a video if its title ("Video: ...", "[Video]"), its link (`/video/`, 20.detik.com, YouTube, .mp4 ...) or the first media in its feed says so. Unmarked videos are not found. The panel never plays video.

## 6. What the owner likes (keep to this)

- Show a picture first, in real size and one window per picture. Write code only after a yes.
- Check the layout yourself before showing it: measure margins, columns, gaps and middles in every window.
- "Bit" means a little: about 5 to 8 percent.
- A new number in the file name for every build.
- Green for on, dark for off, grey for what cannot be used. No "on/off" text on the setting buttons; switches keep it.
- Smooth round edges, sharp text on whole pixels, a small bounce when something is chosen.
- The clock large, slightly narrower than the font, with equal space around the date.
- No confirmation or Cancel in the power menu or for purging; clicking elsewhere closes the menu.
- Do not crop small photos. Words and buttons lie over the full-screen photo, so the screen does not jump.
- No arrows in the news box, only the glow.
- Titles: at most 3 lines in Snap, 2 in other windows.
- The build line shows the full date, with two empty lines above it.
- Short, plain English, without comparisons.

### Two repos

- `zigbee-panel-linux-private` is where the work is done. `zigbee-panel-linux` is its public mirror: never change that one by hand, because the next mirror replaces it.
- Every push to `main` of the private repo is mirrored automatically: only the newest files, without the history. A new build number also gets a release, with the text from `CHANGELOG.md`.
- The mirror stops when it finds a private word. Still, never write the owner's address, username, room names or other private details in files that are mirrored. Use the example names. Only "DTA" in the build line stays. Pictures are not checked: look at them.

### With every build, update all of these

1. `VERSION`, `BUILT` and the number in the file name
2. `README.md`: file name and number in "How to install", and new screenshots of every window and state that looks different; the README shows them all together at the top, and each one again in its own section
3. `HANDOVER.md`: every section that changed, and the history
4. `CHANGELOG.md`
5. `README-FIRST.txt`: the build number
6. The tests: add the new features, then run `unit.py` and `scenarios.sh all`
7. GitHub: push to the private repo. The mirror and the release follow by themselves; check both. How to install is only in the README
8. Previous builds are never deleted: move the last `.py` file to `older-builds/`, and keep every release

Commits carry the owner's GitHub name, `patniknoy`, with Claude as co-author.

## 7. How the code is built

Top to bottom in the file:

| Part | Job |
|---|---|
| `ssh_base`, `first_login`, `explain_ssh` | SSH, and plain messages for its errors |
| `Broker` (thread) | small MQTT 3.1.1 client through the tunnel; reconnects by itself |
| `Device` | one Zigbee2MQTT device: `useful`, `timed`, `motor`, `running`, `status` |
| `ACTIONS`, `run_action` | power menu commands |
| `Desktop` | X11 through ctypes: reserve the screen edge, round corners, undo maximize |
| `PRESETS`, `parse_feed`, `find_source` | news sites and feeds |
| `marked_video`, `holds_video` | recognise video stories |
| `News` (thread) | asks each site when its time has come; keeps stories |
| `Photos` (thread) | downloads, stores and composes photos |
| `Mail` | queue from the threads to the window; a pipe wakes Tk, so there is no polling |
| `start_ui()` | `Clock` (clock, date and setting buttons on one canvas), `Switch`, `Bar` (choices in one rectangle), `Round` (bin, Purge all, Remove), `Tile`, `Viewer` and the main `App` |
| `install()` | copies the program and makes the icons |

`keep_home` runs once at `--install`: it copies the names from an installed build 16 or older into `home.json`.

Rules that prevent old mistakes:

- Only the main thread may touch Tk. Threads send `("call", function)` through `Mail`.
- One bad message or feed must never stop the loop: `pump` logs it and goes on.
- Write settings with `save_json`, so that a power loss cannot damage them.
- Tk's `-zoomed` does not work in xfwm4; `Desktop.restore` sends the X11 message.
- Feed times without a zone are UTC.
- Round shapes come from `shape` (Pillow draws them 8 times larger and shrinks them); without Pillow they are plain ovals. Text on canvases goes through `write`, which puts it on whole pixels.
- `use_colours` swaps the colours for the night; `App.look_at_clock` then draws all windows again. Read colours when drawing, never store them at the start.
- Only the `News` thread changes `cache`. The window removes stories by adding their codes to `gone` and waking the thread.
- A click on a window that is not active first reports "mouse left"; `Clock.gone` looks again before it hides the buttons.
- `xset` output must not reach the panel's message bar.
- Icons are PNG text (base64) inside the file. Those lines are long on purpose.

## 8. News sites: what was found

- **Kompas:** no feed with photos. Titles come through Google News, which gives no photo or text. Its rules forbid automated copying without written permission, so its pages are not read.
- **Reddit:** closed its public feeds in November 2026.
- **Imgur:** needs a registered key; the owner skipped it.
- **9GAG:** through 9gagrss.com, which is not official and may stop.
- **Lemmy:** works for any community; type for example `lemmy cats`.

## 9. Open points and limits

- **Tempo shows no photos.** Cause unknown: its feed could not be opened while building. Next step: on the Pi, run `curl -sL https://rss.tempo.co/nasional | head -60` and give the result to Claude.
- Live video was discussed and not built. The feeds mostly give photos only; it would need a player such as `mpv`.
- Motor start and stop are seen when the socket reports, so times can be off by one report.
- The motor total starting again at midnight was not tested by waiting for midnight.
- Everything was tested with pretend devices, feeds and photos, not on the real Pi. Real pump readings and real video stories have not been checked.

## 10. Tests

On a computer with a normal Linux, not needed for daily use:

```bash
sudo apt install xvfb xfwm4 dbus imagemagick xdotool x11-utils wmctrl python3-tk python3-pil.imagetk
cd tests
python3 unit.py             # logic
bash scenarios.sh all       # pretend screen; pictures go to /tmp/shots
```

One scenario: `window`, `news`, `view`, `motor`, `broken`, `videos`, `menu`, `hover`, `opened`, `shown`, `delete`, `nophoto`, `small`, `pump`, `night`, `purge`, `offline`, `many`, `plain` (without Pillow) or `switch`. Look at the pictures afterwards: the scenarios do not judge them. They use pretend shutdown commands and a pretend home folder (`/tmp/h`), but clear the panel's stored stories, so run them somewhere other than the Pi. `motor` and `broken` log one error on purpose. The clicks use fixed places: if the layout changes, change the numbers too.

## 11. History

| Build | Main change |
|---|---|
| 1-2 | big clock on top, always 2x3 cards, setting buttons |
| 3 | Snap 1x6, green switches, title centred |
| 4-6 | narrower Snap, blinking clock, power menu, news box |
| 7-8 | full-height Snap, Screen off repaired |
| 9-10 | photos, more sites, stories kept in memory, glow edges |
| 11 | full-screen photo view |
| 12 | full check and clean-up, words over the photo, site opens after the view closes |
| 13 | motor icon and running time |
| 14 | Hide video stories, build number in Sources |
| 15 | larger clock, setting buttons on hover, Hide read stories, larger text for stories without a photo |
| 16 | Settings window with bars, night mode, pump warning, Keep/Hide/Delete, bins and Purge all, grey rule, smooth shapes, bounce |
| 17 | the owner's own names moved to `home.json`; examples in the program |

Details of the newer builds are in `CHANGELOG.md`.

Builds 3-10 are summarised from memory of the work; the exact build of a small change may differ.
