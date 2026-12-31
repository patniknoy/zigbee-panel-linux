# Older builds

These builds are kept so that you can go back:

```bash
python3 zigbee-panel-v16.py --install
```

Your settings and login are kept. Build 17 reads `home.json`. Builds up to 16 do not read `home.json`: the order of the cards, the timers and the pump are at the top of the file (`ORDER`, `TIMERS`, `MOTORS`), with example names. Change them there before you install.

The changes of each build are in [CHANGELOG.md](../CHANGELOG.md).
