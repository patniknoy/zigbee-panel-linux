# Zigbee Panel

Control your Zigbee devices from a window on your Raspberry Pi. It works with Zigbee2MQTT and also has a big clock, a power menu, a pump warning and a news box.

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

**On this page:** [What it does](#what-it-does) · [What you need](#what-you-need) · [How to install](#how-to-install) · [How to use](#how-to-use) · [Use your own device names](#use-your-own-device-names) · [If something is wrong](#if-something-is-wrong) · [Screenshots](#screenshots)

## What it does

- **Devices:** one card for each device, with its switches, power readings and signal.
- **Pump:** shows if the pump is running, for how long, and the total of today. The card turns orange if it runs too long.
- **Clock:** big and easy to read. Click it to power off, reboot, log out or turn the screen off.
- **News:** stories and photos from the sites you choose.
- **Night mode:** darker colours at night.
- **Snap:** a narrow strip at the side of the screen, next to your other windows.

## What you need

### Hardware

| Part | What it is for |
|---|---|
| Raspberry Pi with a desktop | Runs the panel |
| Screen, 1920x1080 | The panel was made and tested for this size |
| Mouse | Some buttons appear only when the mouse is over them |
| Keyboard | Only for the first login and for adding news sites |
| Second Raspberry Pi | Runs Zigbee2MQTT and Mosquitto. It needs no screen |
| Zigbee USB adapter | Plugged into the second Pi, to talk to the devices. See the [supported adapters](https://www.zigbee2mqtt.io/guide/adapters/) |
| Zigbee switches and sockets | The things you control. See the [supported devices](https://www.zigbee2mqtt.io/supported-devices/) |
| Home network | Connects the two Pis. The news box also needs internet |

**For the pump:** use a Zigbee socket that measures current (ampere), and check that it is strong enough for your pump. Without this measurement, the panel cannot see if the pump is running.

Using one Pi for everything has not been tested.

### Software

**On the Pi with the screen**

| Software | Version | What it is for |
|---|---|---|
| DietPi, or another Debian system | Debian 11 or newer | The system |
| XFCE with xfwm4 | tested with 4.18 | The desktop and its windows |
| Python | 3.9 or newer, tested with 3.12 | Runs the panel |
| Tk (`python3-tk`) | 8.6 | Draws the window |
| Pillow (`python3-pil.imagetk`) | tested with 10.2 | Photos and smooth edges |
| OpenSSH client | 8.4 or newer | The connection to the second Pi |

Step 1 below installs Python, Tk, Pillow and OpenSSH.

**On the second Pi**

| Software | Version | What it is for |
|---|---|---|
| Zigbee2MQTT | 1.17 or newer | Talks to the Zigbee devices |
| Mosquitto | any version with MQTT 3.1.1 | Passes the messages on |
| OpenSSH server | any recent version | Lets the panel log in |

Zigbee2MQTT and Mosquitto must already work. Mosquitto must accept connections from that Pi itself without a password.

"Or newer" is what the program needs. "Tested with" is what the tests ran on.

## How to install

Do this on the Pi with the screen.

1. **Install the needed packages** (only the first time):

   ```bash
   sudo apt install -y python3 python3-tk openssh-client python3-pil.imagetk
   ```

2. **Download** `zigbee-panel-v17.py` from the [Releases page](https://github.com/patniknoy/zigbee-panel-linux/releases/latest).

3. **Close the panel** if it is open.

4. **Install it.** Do not use `sudo`:

   ```bash
   python3 ~/Downloads/zigbee-panel-v17.py --install
   ```

   This also makes the shortcut **Zigbee Panel** on the desktop and in the Applications menu. You should see "Version 17 installed." If the file is not in Downloads, change `~/Downloads`.

5. **Open it.** Double-click **Zigbee Panel** on the desktop. The first time, enter the address, username and password of the Pi that runs Zigbee. The password is used once and not saved.

| To | Do this |
|---|---|
| Update | Steps 2 to 5 with the new file. Your settings and login are kept |
| Go back | Steps 3 to 5 with a file from [older-builds](older-builds) |
| Remove | Delete the folders `~/.local/share/zigbee-panel` and `~/.config/zigbee-panel`, and the file `zigbee-panel.desktop` on the desktop and in `~/.local/share/applications` |

### Desktop shortcut

Step 4 makes the shortcut for you. If you deleted it, run step 4 again, or copy it back from the menu:

```bash
cp ~/.local/share/applications/zigbee-panel.desktop "$(xdg-user-dir DESKTOP)/"
```

If the desktop asks whether you trust the shortcut, choose **Mark Executable** or **Launch Anyway**.

## How to use

| To | Do this |
|---|---|
| Switch a device | Click its switch |
| See all readings | Click **Details** on the card |
| Power off, reboot, log out, screen off | Click the clock, then choose. **It happens at once, without a question** |
| Change the window | Click **Default**, **Custom**, **Always top** or **Snap** beside the clock. In Snap, move the mouse over the clock to see them |
| Keep other windows beside the panel | Turn on both **Snap** and **Always top** |
| See the next or previous story | Click the right or left edge of the news box |
| Open a story in full screen | Click the story |
| See one news site only | Click the site name in the news box |
| Change the settings | Move the mouse over the news box, then click **Settings** |

Anything **grey** cannot be used now, or has no effect now.

### Settings explained

| Setting | What it does |
|---|---|
| Bin, Purge all | Removes the stories of one site, or of all sites, at once. They do not come back |
| Read stories | **Keep** shows them. **Hide** hides them until you choose Keep. **Delete** removes them for good |
| Read means | A story is read after you **opened** it, or after it was **shown** once |
| Hide video stories | Leaves out stories that are marked as video |
| Night mode | Darker colours between the hours you choose |
| Pump warning | How long the pump may run before its card turns orange |

## Use your own device names

The panel finds your devices by itself. You need this only to set the order of the cards, a timer or a pump.

Make the file `~/.config/zigbee-panel/home.json`. Use the same names as in Zigbee2MQTT:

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
| `order` | The order of the cards. Other devices come after these |
| `timers` | Switches that show how long they are on or off: the device, and `left` or `right` |
| `motors` | Sockets with a motor. The number is the current in ampere: above it, the motor is running |
| `label` | A word before "build" in the Settings window |

Capital letters, spaces and underscores do not matter. Close and open the panel after a change.

## If something is wrong

| Problem | What to do |
|---|---|
| "The username or password was not accepted" | Check the login of the Pi that runs Zigbee |
| "... is not answering" | Check that this Pi is on, and that the address is right |
| "... no longer has the identity this computer remembers" | Did you reinstall that Pi? Then run the `ssh-keygen -R` command that the message shows. If you did not, find out why first |
| No photos, or edges are not smooth | Run `sudo apt install -y python3-pil.imagetk`, then open the panel again |
| The panel does not open | Run `python3 ~/.local/share/zigbee-panel/zigbee-panel.py` in a terminal and read the message |

## Good to know

- The pump warning and pump times work only while the panel is open. **It is a help, not a safety device.**
- News is kept in memory only. After a restart it loads again, so you may see the same stories. Hidden, deleted and purged stories stay away.
- Tempo shows no photos. Kompas gives titles only.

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

Move the mouse over the news box and click **Settings**. What each choice does is explained [above](#settings-explained).

![Settings window](screenshots/settings.png)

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

The first login adds one SSH key to the other Pi. This key can reach only Mosquitto. Nothing else is changed there.

**Keep private:** never share the folder `~/.config/zigbee-panel`. It holds this key and your own device names.

## More

- [HANDOVER.md](HANDOVER.md): how the code works, how to test it, open points and history
- [CHANGELOG.md](CHANGELOG.md): what changed in each build
- [older-builds](older-builds): earlier versions

## License

[MIT](LICENSE): you may use, change and share it. Keep the license text with it.

## Contributors

- [@patniknoy](https://github.com/patniknoy): idea and design
- Claude (Anthropic): code, tests and documents
