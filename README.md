# Zigbee Panel

Control your Zigbee devices from a Raspberry Pi desktop. With a big clock, pump warning and news.

**Build 19, final** · [Download](https://github.com/patniknoy/zigbee-panel-linux/releases/latest) · [Change log](CHANGELOG.md)

<p align="center">
<img src="screenshots/snap-with-other-window.png" width="49%" alt="Snap next to another window">
<img src="screenshots/full-screen.png" width="49%" alt="Full-screen photo">
</p>

<p align="center">
<img src="screenshots/news-running.png" width="24%" alt="News running">
<img src="screenshots/news-stopped.png" width="24%" alt="News standing still">
<img src="screenshots/full-screen-running.png" width="49%" alt="Full screen running by itself">
</p>

<p align="center">
<img src="screenshots/default.png" width="24%" alt="Default window">
<img src="screenshots/power-menu.png" width="24%" alt="Power menu">
<img src="screenshots/pump-warning.png" width="24%" alt="Pump warning">
<img src="screenshots/night.png" width="24%" alt="Night mode">
</p>

<p align="center">
<img src="screenshots/snap.png" width="10%" alt="Snap">
<img src="screenshots/snap-settings.png" width="10%" alt="Snap with the setting buttons">
<img src="screenshots/snap-power-menu.png" width="10%" alt="Snap with the power menu">
<img src="screenshots/snap-pump-warning.png" width="10%" alt="Snap with a pump warning">
<img src="screenshots/snap-night.png" width="10%" alt="Snap at night">
<img src="screenshots/details.png" width="29%" alt="Details of a device">
</p>

<p align="center">
<img src="screenshots/settings.png" width="49%" alt="Settings">
<img src="screenshots/settings-remove.png" width="49%" alt="Settings, question before a site is removed">
</p>

*Devices and stories in the pictures are not real.*

## Features

- **Devices:** switches, power readings and signal
- **Pump:** running time, and an orange warning if it runs too long
- **Clock:** click it to power off, reboot, log out or turn off the screen
- **News:** stories and photos from sites you choose, with a story counter and the last sync time
- **Night mode:** darker colours at night
- **Snap:** a narrow strip beside your other windows

## Hardware

- Raspberry Pi with a 1920x1080 screen, for the panel
- Second Raspberry Pi, for Zigbee2MQTT
- Zigbee USB adapter ([supported list](https://www.zigbee2mqtt.io/guide/adapters/))
- Zigbee switches and sockets ([supported list](https://www.zigbee2mqtt.io/supported-devices/))
- For a pump: a socket that measures current and is strong enough for the pump

## Software

| Pi with the screen | Needed | Tested on the Pi |
|---|---|---|
| Debian or DietPi | 11 or newer | 13.8 |
| XFCE (xfwm4) | any | 4.20 |
| Python | 3.9 or newer | 3.13 |
| Tk | 8.6 | 8.6 |
| Pillow | any | 11.1 |
| OpenSSH | 8.4 or newer | 10.0 |

| Second Pi | Needed |
|---|---|
| Zigbee2MQTT | 1.17 or newer |
| Mosquitto | any, without a password for local use |
| SSH server | any |

## Install

On the Pi with the screen:

1. Install the packages (first time only):

   ```bash
   sudo apt install -y python3 python3-tk openssh-client python3-pil.imagetk
   ```

2. Download `zigbee-panel-v19.py` from [Releases](https://github.com/patniknoy/zigbee-panel-linux/releases/latest).

3. Close the panel if it is open. Then run, without `sudo`:

   ```bash
   python3 ~/Downloads/zigbee-panel-v19.py --install
   ```

4. Double-click **Zigbee Panel** on the desktop.

5. First time only: enter the address, username and password of the second Pi. The password is not saved.

**Desktop shortcut:** step 3 makes it. If it is gone, run step 3 again. If the desktop asks about trust, choose **Mark Executable** or **Launch Anyway**.

**Update:** repeat steps 2 to 4. Your settings are kept.

**Go back:** do steps 3 and 4 with a file from [older-builds](older-builds).

**Remove:** delete `~/.local/share/zigbee-panel`, `~/.config/zigbee-panel`, and `zigbee-panel.desktop` on the desktop and in `~/.local/share/applications`.

## Use

- **Power menu:** click the clock. It acts at once, without asking.
- **Snap buttons:** move the mouse over the clock.
- **Keep other windows beside the panel:** turn on **Snap** and **Always top**.
- **News:** click the left or right edge to change the story. Click the story for full screen.
- **Stop the news:** move the mouse over the news and click the round button. Green play means it runs, grey pause means it stands still.
- **Full screen:** click **Pause** in the top bar, and it changes to green **Play**: the stories now run by themselves. Click again to stop.
- **Settings:** move the mouse over the news, then click **Settings**.
- **Grey** means it cannot be used now.

| Setting | Meaning |
|---|---|
| Last sync | When the site last sent its stories |
| Stories | How many stories a site has now. Only sites that are on are counted |
| X | Removes a site that you added. It asks first |
| Bin, Purge all | Remove the stories of one site or all sites, at once |
| Read stories | Keep, hide or delete them |
| Read means | You opened the story, or it was shown once |
| Hide video stories | Skip video stories |
| Night mode | Hours with darker colours |
| Pump warning | Longest running time before the warning |

## Your device names

Devices appear by themselves. To set the card order, timers or a pump, make the file `~/.config/zigbee-panel/home.json`:

```json
{
  "order": ["Living Room", "Bedroom", "Kitchen", "Pump Socket"],
  "timers": [["Bathroom", "right"]],
  "motors": [["Pump Socket", 1.0]],
  "label": "DTA"
}
```

- `order`: order of the cards
- `timers`: switches that show their on or off time (`left` or `right`)
- `motors`: sockets with a motor, and the ampere above which it is running
- `label`: word before the build number

Use the names from Zigbee2MQTT. Then open the panel again.

## Problems

| Problem | Fix |
|---|---|
| Login not accepted | Check the username and password of the second Pi |
| Not answering | Check that the second Pi is on, and its address |
| No photos | Run install step 1 again |
| Panel does not open | Run `python3 ~/.local/share/zigbee-panel/zigbee-panel.py` and read the message |

## Good to know

- The pump warning works only while the panel is open. **Do not use it as a safety device.**
- News loads again after a restart.
- Tempo has no photos. Kompas has titles only.
- **Never share `~/.config/zigbee-panel`.** It holds the key to your second Pi.

## Screenshots

### Snap beside another window

![Snap beside another window](screenshots/snap-with-other-window.png)

### Snap

| Normal | Mouse on the clock | Power menu | Pump warning | Night |
|---|---|---|---|---|
| ![Snap](screenshots/snap.png) | ![Setting buttons](screenshots/snap-settings.png) | ![Power menu](screenshots/snap-power-menu.png) | ![Pump warning](screenshots/snap-pump-warning.png) | ![Night mode](screenshots/snap-night.png) |

### Default window

![Default window](screenshots/default.png)

### Power menu

![Power menu](screenshots/power-menu.png)

### Pump warning

![Pump warning](screenshots/pump-warning.png)

### Night mode

![Night mode](screenshots/night.png)

### Settings

![Settings](screenshots/settings.png)

With your own sites. X asks before it removes one:

![Question before a site is removed](screenshots/settings-remove.png)

### Device details

![Device details](screenshots/details.png)

### Stop and run the news

| Running | Standing still |
|---|---|
| ![Green play button](screenshots/news-running.png) | ![Grey pause button](screenshots/news-stopped.png) |

### Full-screen photo

![Full-screen photo, standing still](screenshots/full-screen.png)

Running by itself:

![Full-screen photo, running](screenshots/full-screen-running.png)

## Work time

| Work | Time |
|---|---|
| Builds 1 to 14 | not recorded |
| Builds 15 to 19, tests, GitHub and documents | 4 h 30 min |

## More

- [Handover notes](HANDOVER.md): code, tests and history
- License: [MIT](LICENSE)
- Made by [@patniknoy](https://github.com/patniknoy) (idea and design) and Claude (code, tests and documents)
