# Zigbee Panel: handover

Build 19, final. These notes were updated on Thursday, 31 December 2026.

They are for the owner, and for whoever changes the panel next (a person or Claude). Read parts 1 to 3 first.

## 1. Where we are now

**Done**

- Build 19 is the final build: finished, tested on a pretend screen, and released.
- Builds 14 to 19 are on the public Releases page. Builds 14 to 16 there have example names; the originals with the real names stay in the private repo.
- The README is short and complete: features, hardware, software versions, install, use, problems, all screenshots, work time.
- The private repo is the working place. The public repo follows it by itself.
- The panel runs on the owner's Pi in Snap. The card order, bathroom timer, pump icon, pump times and power readings show there.

**Still to check**

- Which build is on the Pi: look at the bottom of the Settings window. It must say build 19.
- The orange pump warning with the real pump.
- Night mode on the real screen.

**To do later, if the owner wants**

- Find out why Tempo shows no photos (part 10).

No new change to the panel has been asked for yet.

## 2. The two repos

| Repo | Use |
|---|---|
| `zigbee-panel-linux-private` | **Work here.** Only the owner can see it |
| `zigbee-panel-linux` | Public copy. **Never change it by hand:** the next copy replaces it |

What happens after a push to `main` of the private repo:

1. It looks for private words in the files, the file names and the commit message. If it finds one, it stops and nothing becomes public.
2. It copies the newest files to the public repo, without the old history. The folder `private/` and the file `mirror.yml` are never copied.
3. For each build that has no release yet, the public repo makes a release with the text from `CHANGELOG.md` and the program file.

Remember:

- The private words are in `private/words.txt`. Add new private names there.
- Never write the owner's address, username, room names or device names in a file that is copied. Use the example names. Only "DTA" in the build line stays.
- The check cannot read pictures. Look at every new screenshot yourself.
- The copy uses the secret `PUBLIC_DEPLOY_KEY` in the private repo, and a deploy key in the public repo. If they are lost, make a new pair and replace both.
- Never put `~/.config/zigbee-panel` in a repo.

## 3. How to make a change

1. Show the owner a picture first. Write code only after a yes.
2. Make the change and run the tests (part 11).
3. Update everything in the list below.
4. Push to the private repo. Check that the public repo and the release are right.

### With every new build, do all of these

1. `VERSION`, `BUILT` and the number in the file name
2. `README.md`: file name and number in "Install", and new screenshots of every window and state that looks different; the README shows them all together at the top, and each one again in its own section.
3. `HANDOVER.md`: every section that changed, and the history
4. `CHANGELOG.md`. The word after the number in the heading, such as `## Build 19 final (date)`, also comes in the release title. Only one heading may have "final"
5. `README-FIRST.txt`: the build number
6. Work time: add a line to part 13, and update the total in `README.md`
7. The tests: add the new features, then run `unit.py` and `scenarios.sh all`
8. GitHub: push to the private repo. The mirror and the release follow by themselves; check both. How to install is only in the README
9. Previous builds are never deleted: move the last `.py` file to `older-builds/`, and keep every release

Commits carry the owner's GitHub name, `patniknoy`, with Claude as co-author.

## 4. What the owner likes

- Explain every change and every option with a screenshot and a short description, always. Do not wait to be asked.
- Write code only when the owner says so ("code", "build"). Choosing an option is not yet a yes to code.
- Only one build is "final". When the owner says "final build", the new one gets the word and the one before loses it: change its heading in `CHANGELOG.md` and its line in the history. The release titles follow by themselves.
- Check the layout yourself before showing it: measure margins, columns, gaps and middles in every window.
- "Bit" means a little: about 5 to 8 percent.
- A new number in the file name for every build.
- Green for on, dark for off, grey for what cannot be used. No "on/off" text on the setting buttons; switches keep it.
- Smooth round edges, sharp text on whole pixels, a small bounce when something is chosen.
- The clock large, slightly narrower than the font, with equal space around the date.
- No confirmation or Cancel in the power menu or for purging; clicking elsewhere closes the menu. Removing an own site does ask first.
- Do not crop small photos. Words and buttons lie over the full-screen photo, so the screen does not jump.
- No arrows in the news box, only the glow.
- Titles: at most 3 lines in Snap, 2 in other windows.
- The build line shows the full date. It stands at the right in Settings: its top in line with "Look for news every", its left edge in line with the help texts.
- Text of a site that is off is grey.
- Counters must add up to the total on the screen.
- Everything that matters later is written in these notes.
- When asked for these notes as a download, the file name ends with the date: `Zigbee-Panel-HANDOVER-yyyymmdd.md`.
- Short, plain English, without comparisons. Keep the README short: simple words, no long sentences.

## 5. The system

One Python file with a Tkinter window. How to install, go back and remove it is in `README.md`.

| | |
|---|---|
| Panel runs on | Raspberry Pi with the screen: DietPi, XFCE (xfwm4), 1920x1080, 27 px taskbar at the bottom, DejaVu Sans font |
| Devices are on | The other Pi (address and user are in `settings.json`): Mosquitto, Zigbee2MQTT, Node-RED |
| Connection | An SSH tunnel from the panel to Mosquitto. Nothing on the other Pi was changed except one added SSH key |
| Needs | `python3`, `python3-tk`, `openssh-client`; for photos also `python3-pil.imagetk` |

## 6. Files on the Pi

| Place | Content |
|---|---|
| `~/.local/share/zigbee-panel/` | the installed program and its icon |
| `~/.config/zigbee-panel/settings.json` | address, user and MQTT base topic |
| `~/.config/zigbee-panel/home.json` | your own names: `order`, `timers`, `motors`, `label` |
| `~/.config/zigbee-panel/id_ed25519` | **private key to the other Pi: never share it** |
| `~/.config/zigbee-panel/window.json` | Default, Custom, Always top, Snap, night mode, pump warning |
| `~/.config/zigbee-panel/news.json` | sites, times, photo layout, body text, hide videos, read stories |
| `~/.config/zigbee-panel/read.json` | short codes, no addresses: `read` (at most 5000) and `gone` for deleted and purged stories (at most 8000) |
| `~/.config/zigbee-panel/sync.json` | when each news site last sent its stories. Saved once an hour, at closing, and when a site is turned on or off |
| `~/.config/zigbee-panel/motors.json` | motor running time of today |
| `/dev/shm/zigbee-panel-<uid>/` | stories and photos, in memory only. Cleared by restart or power loss, as the owner asked |

The password is typed once to add the key. It is never saved.

## 7. Easy changes (top of the .py file)

| Name | Now | Meaning |
|---|---|---|
| `VERSION`, `BUILT` | 19, date | shown in Settings: change both for each new build |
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

## 8. What the panel does

- **Cards:** always 2x3 in a normal window, 1x6 in Snap. Each has switches, readings, signal and Details.
- **Setting buttons:** Default, Custom, Always top, Snap. Default and Snap exclude each other. With Snap *and* Always top on, other windows use only the rest of the screen. In normal windows they are always visible beside the clock. In Snap they appear over the upper half of the clock while the mouse is on it; nothing moves. The maximize button is removed.
- **Clock:** the colon blinks. Clicking the clock opens Power off, Reboot, Log out and Screen off. They act at once. In Snap, click the part of the clock below the setting buttons.
- **Pump:** motor icon, green while the current is above 1 A. Shows Running/Stopped time and today's total. Counts only while the panel is open.
- **Pump warning:** the card turns orange when the pump runs longer than the chosen time (Off, 15, 30, 60 minutes, 2 hours; 30 at first) and black again when it stops.
- **Night mode:** Off (at first), 20 - 06, 21 - 06, 22 - 06 or Always. Darker background, softer clock, text, buttons and photos. The title bar belongs to XFCE and stays light.
- **Grey:** whatever has no effect or cannot be used now is grey: switches without a connection or of an offline device, Custom without a saved size, Read means with Keep, bins of empty sites, news settings without sites, the arrows of the full view with one story. An offline device can still be tried: its switch only looks grey.
- **News box:** photo with the title on top; the left and right edges glow on hover and turn the page; Settings appears on hover; clicking the site name shows one site only. Without a photo, or if it does not load: a larger title and body text from the top (at most 3 lines, 8 in Snap).
- **Play and pause:** a round button, seen only while the mouse is on the news. It shows the status, not what a click will do: green play while it runs, grey pause while it stands still. Always exactly in the middle of the last box (in Snap there is one box), 22.5 % of its shorter side, with or without text. While paused, new stories are placed around the ones in the box (`around`). Not saved: after a restart the news runs.
- **Full screen runs by itself** after a click on Pause/Play in the top bar, with the time of "Show each story for". It always opens standing still. No button in the middle there.
- **Full-screen photo:** previous, Pause/Play, next, Text (up to 3 lines of body text), Open site, Close. Clicking the title or Open site closes the view first, then opens the website.
- **Settings window:** sites with the last sync and the story counter, a bin for each site, Purge all, add a site, the news settings as bars, Night mode, Pump warning, build number.
- **Last sync:** date and time of the last good answer of each site, on or off; "never" if there was none. A failed try does not change it.
- **Story counter:** the stories in memory of each site that is on, also the hidden ones. "All sites" is the sum of the numbers on the screen.
- **X on own sites:** asks "Remove ...?" in the line of "My sites". Remove, or Cancel.
- **Read stories:** Keep (at first), Hide (they come back with Keep) or Delete (gone for good). **Read means:** Opened (after a click) or Shown (after it was in the news box once). With Hide and Shown, the left edge brings the last page back. Nothing counts as shown while the window is minimised, Screen off is on, the mouse is on the news box or the full view is open; it does count while another window covers the panel. Opened stories are saved at once, shown ones every 5 minutes and at closing, to spare the SD card.
- **Bin, Purge all:** act at once, without a question or undo. Sites send the same stories again and again, so the panel keeps a short code of each removed story and skips it, also after a restart.
- **After a restart or power loss** the stories in memory are gone. The panel then loads the newest ones again, which are often the same.
- **Hide video stories:** off by default. A story counts as a video if its title ("Video: ...", "[Video]"), its link (`/video/`, 20.detik.com, YouTube, .mp4 ...) or the first media in its feed says so. Unmarked videos are not found. The panel never plays video.

## 9. How the code is built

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
| `start_ui()` | `Clock` (clock, date and setting buttons on one canvas), `Switch`, `Bar` (choices in one rectangle), `Round` (X, bin, Purge all, Remove), `Tile`, `Viewer` and the main `App` |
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

## 10. Open points and limits

- **Tempo shows no photos.** Cause unknown: its feed could not be opened while building. Next step: on the Pi, run `curl -sL https://rss.tempo.co/nasional | head -60` and give the result to Claude.
- Live video was discussed and not built. The feeds mostly give photos only; it would need a player such as `mpv`.
- Motor start and stop are seen when the socket reports, so times can be off by one report.
- The motor total starting again at midnight was not tested by waiting for midnight.
- Real video stories have not been checked.

### News sites: what was found

- **Kompas:** no feed with photos. Titles come through Google News, which gives no photo or text. Its rules forbid automated copying without written permission, so its pages are not read.
- **Reddit:** closed its public feeds in November 2026.
- **Imgur:** needs a registered key; the owner skipped it.
- **9GAG:** through 9gagrss.com, which is not official and may stop.
- **Lemmy:** works for any community; type for example `lemmy cats`.

## 11. Tests

On a computer with a normal Linux, not needed for daily use:

```bash
sudo apt install xvfb xfwm4 dbus imagemagick xdotool x11-utils wmctrl python3-tk python3-pil.imagetk
cd tests
python3 unit.py             # logic
bash scenarios.sh all       # pretend screen; pictures go to /tmp/shots
```

One scenario: `window`, `news`, `view`, `motor`, `broken`, `videos`, `menu`, `hover`, `opened`, `shown`, `delete`, `nophoto`, `small`, `pump`, `night`, `purge`, `offline`, `many`, `plain` (without Pillow), `switch`, `sync` or `pause`. Look at the pictures afterwards: the scenarios do not judge them. They use pretend shutdown commands and a pretend home folder (`/tmp/h`), but clear the panel's stored stories, so run them somewhere other than the Pi. `motor` and `broken` log one error on purpose. The clicks use fixed places: if the layout changes, change the numbers too.

## 12. History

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
| 18 | story counter and last sync for each news site, grey text for sites that are off, X with a question, wider Settings window |
| 19 final | play and pause button for the news, full screen that runs by itself |

Details of the newer builds are in `CHANGELOG.md`.

Builds 3-10 are summarised from memory of the work; the exact build of a small change may differ.

## 13. Work time

Track the time from now on. For each work session, write the date, the start (first message or commit), the end (last commit) and what was done. Times are Jakarta time. Short breaks are included. Never guess: write "not recorded" when the time is not known.

| Date | Time | Duration | Work |
|---|---|---|---|
| before 30 December 2026, 20:05 | not recorded | not recorded | Builds 1 to 14 |
| 30 December 2026 | 20:05 - 23:20 | 3 h 15 min | Builds 15 to 17, tests, both repos, releases, README |
| 31 December 2026 | 07:13 - 07:20 | 7 min | Work time, these notes |
| 31 December 2026 | 09:20 - 09:45 | 25 min | Build 18: story counter, last sync, X with a question |
| 31 December 2026 | 10:25 - 11:08 | 43 min | Build 19 final: play and pause, full screen runs by itself |

**Recorded total: 4 h 30 min**, without builds 1 to 14.

## 14. Notes for the next Claude chat

- Start by reading these notes, then clone `zigbee-panel-linux-private`. Never push to the public repo.
- The session may not be allowed to change GitHub settings. The owner does that, or it is done in his browser after he agrees.
- Keys and passwords: the owner enters them himself. Never ask for them in the chat.
- The tests need a Python with Tk. If `python3` has none, try `/usr/bin/python3.12`. All scenarios together take about 6 minutes.
- After a push, wait about 30 seconds. Then compare the public repo with the private one, and look at the Releases page for a new build.
- `bash private/mirror.sh --check` looks for private words before a push.
- The originals of builds 14 and 16, with the real names, are in the history and the release `v16` of the private repo. The original of build 15 is in neither repo.
- The owner's real device names are only in `home.json` on his Pi. His screenshots show them: never put those pictures in a repo.

**Software on the owner's Pi with the screen** (30 December 2026): Debian 13.8 64-bit, Python 3.13.5, OpenSSH 10.0, Pillow 11.1, xfwm4 4.20. The versions on the second Pi are not known.
