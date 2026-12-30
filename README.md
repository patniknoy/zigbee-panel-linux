# Zigbee Panel

A desktop window for a Raspberry Pi that shows and controls Zigbee2MQTT devices. It also has a big clock, a power menu, a pump warning and a news box. Everything is in one Python file that uses Tkinter.

Current build: **17** (30 December 2026) · [Download](https://github.com/patniknoy/zigbee-panel-linux/releases/latest) · [Change log](CHANGELOG.md)

<p align="center">
<img src="screenshots/snap-with-other-window.png" width="49%" alt="Snap next to another window">
<img src="screenshots/full-screen.png" width="49%" alt="Full-screen photo">
</p>

<p align="center">
<img src="screenshots/default.png" width="24%" alt="Default window">
<img src="screenshots/power-menu.png" width="24%" alt="Power menu">
<img src="screenshots/pump-warning.png" width="24%" alt="Pump warning">
<img src="screenshots/night.png" width="24%" alt="Night mode">
</p>

<p align="center">
<img src="screenshots/snap.png" width="8%" alt="Snap">
<img src="screenshots/snap-settings.png" width="8%" alt="Snap with the setting buttons">
<img src="screenshots/snap-power-menu.png" width="8%" alt="Snap with the power menu">
<img src="screenshots/snap-pump-warning.png" width="8%" alt="Snap with a pump warning">
<img src="screenshots/snap-night.png" width="8%" alt="Snap at night">
<img src="screenshots/settings.png" width="29%" alt="Settings">
<img src="screenshots/details.png" width="25%" alt="Details of a device">
</p>

*Click a picture to see it in full size. The screenshots use pretend devices, stories and photos.*

## What it does

- **Device cards:** switches, power readings, signal and details for each device.
- **Pump:** the motor icon turns green while the pump runs. The card shows the running or stopped time and today's total, and turns orange when the pump runs too long.
- **Clock:** click it for Power off, Reboot, Log out and Screen off. These act at once, without asking first.
- **News box:** stories and photos from the sites you choose. Stories you have read can be hidden or deleted.
- **Night mode:** darker colours in the evening and at night.
- **Window settings:** Default, Custom, Always top and Snap.
- **Grey** means that something has no effect or cannot be used now.

## How to install

It was made for DietPi with the XFCE desktop and a 1920x1080 screen. Do this on the Pi with the screen.

1. **Install the packages it needs** (only the first time):

   ```bash
   sudo apt install -y python3 python3-tk openssh-client python3-pil.imagetk
   ```

2. **Download** `zigbee-panel-v17.py` from the [Releases page](https://github.com/patniknoy/zigbee-panel-linux/releases/latest).

3. **Close the panel** if it is open.

4. **Install it**, without `sudo`:

   ```bash
   python3 ~/Downloads/zigbee-panel-v17.py --install
   ```

   It prints "Version 17 installed." If the file is in another folder, change `~/Downloads`.

5. **Open it:** double-click **Zigbee Panel** on the desktop. The first time, enter the address, username and password of the Pi that runs Zigbee. The password is not saved.

**Update:** the same steps 2 to 5 with the newer file. Your settings and login are kept.

**Go back:** run step 4 with an older file, from [older-builds](older-builds).

**Remove:** delete the folders `~/.local/share/zigbee-panel` and `~/.config/zigbee-panel`, and the file `zigbee-panel.desktop` on the desktop and in `~/.local/share/applications`.

## Screenshots

### Snap next to another window

With **Snap** and **Always top** on, other windows use only the rest of the screen, also when they are maximized.

![Snap at the right side of the screen, next to a maximized text editor](screenshots/snap-with-other-window.png)

### Snap

A narrow strip at the side of the screen, with all cards in one column.

| Normal | Mouse on the clock | Power menu |
|---|---|---|
| ![Snap](screenshots/snap.png) | ![Snap with the setting buttons over the clock](screenshots/snap-settings.png) | ![Snap with the power menu](screenshots/snap-power-menu.png) |

| Pump warning | Night mode |
|---|---|
| ![Snap with an orange pump card](screenshots/snap-pump-warning.png) | ![Snap with night colours](screenshots/snap-night.png) |

### Default window

The four buttons at the top right change the window.

![Zigbee Panel in the Default window](screenshots/default.png)

### Power menu

Click the clock. In Snap, click the part of the clock below the setting buttons.

![Default window with the power menu](screenshots/power-menu.png)

### Pump warning

![The pump's card is orange because the pump runs longer than 30 minutes](screenshots/pump-warning.png)

### Night mode

![Zigbee Panel with night colours](screenshots/night.png)

### Settings

Put the mouse on the news box and click **Settings**.

![Settings window](screenshots/settings.png)

| Setting | What it does |
|---|---|
| Bin, Purge all | removes the stories of one site, or of all, at once. Only newer ones will come |
| Read stories | **Keep** them, **Hide** them (they come back with Keep), or **Delete** them for good |
| Read means | a story counts as read when you **opened** it, or when it was **shown** once |
| Night mode | darker colours between the chosen hours |
| Pump warning | how long the pump may run before its card turns orange |

### Details of a device

![Details window with switches and readings](screenshots/details.png)

### Full-screen photo

Click a story in the news box.

![A news photo in full screen, with the panel in Snap](screenshots/full-screen.png)

## How it connects

```text
Pi with the screen                     Pi with the devices
Zigbee Panel  ----- SSH tunnel ----->  Mosquitto <--> Zigbee2MQTT
```

The first login adds one SSH key to the other Pi. The panel makes no other changes there. The password is used once and never saved.

## Change it for your home

The panel finds all devices by itself. To set the order of the cards, a timer or a pump, make the file `~/.config/zigbee-panel/home.json` with the names from Zigbee2MQTT:

```json
{
  "order": ["Living Room", "Bedroom", "Kitchen", "Pump Socket"],
  "timers": [["Bathroom", "right"]],
  "motors": [["Pump Socket", 1.0]],
  "label": "DTA"
}
```

| Name | Meaning |
|---|---|
| `order` | order of the cards; other devices come after these |
| `timers` | switches that show how long they are on or off: device and side (`left` or `right`) |
| `motors` | sockets with a motor, and the amperes above which it runs |
| `label` | a word before "build" in the Settings window |

Capitals, spaces and underscores make no difference in the names. Close and open the panel after a change. The news sites are in the program itself, under `PRESETS`.

## Keep private

Never put the folder `~/.config/zigbee-panel` in this repo or share it. It holds the private key that opens the other Pi, and your own names.

## Known limits

- The pump warning and the pump times work only while the panel is open. It is a help, not a safety device.
- Tempo shows no photos, and Kompas gives titles only.
- After a restart the news is loaded again, so you may see the same stories, unless you hide, delete or purge them.
- Build 17 was tested with pretend devices, not with real pump readings.

## More

[HANDOVER.md](HANDOVER.md) explains how the code is built, how to run the tests, the open points and the history of all builds.

## License

[MIT](LICENSE): you may use, change and share it, as long as the license text stays with it.

## Contributors

- [@patniknoy](https://github.com/patniknoy): idea and design
- Claude (Anthropic): code, tests and documents
