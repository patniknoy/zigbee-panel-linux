# Sourced by scenarios.sh: a pretend 1920x1080 XFCE screen with a 27 px taskbar.
# Needs: xvfb xfwm4 dbus imagemagick xdotool x11-utils wmctrl python3-tk python3-pil.imagetk
export HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")"; pwd) PY=${PY:-python3} OUT=${OUT:-/tmp/shots}; mkdir -p $OUT
rm -rf /dev/shm/zigbee-panel-*; rm -f /tmp/more /tmp/fetchlog
export HOME=/tmp/h DISPLAY=:9; rm -rf /tmp/h; mkdir -p /tmp/h
mkdir -p /tmp/stub; rm -f /tmp/cmds; for c in xdg-open systemctl sudo xset xfce4-session-logout; do printf '#!/bin/sh\necho "%s $*" >> /tmp/cmds\n[ -e /tmp/fail_%s ] && { echo "Access denied" >&2; exit 1; }\nexit 0\n' $c $c > /tmp/stub/$c; chmod +x /tmp/stub/$c; done; export PATH=/tmp/stub:$PATH
Xvfb :9 -screen 0 1920x1080x24 >/dev/null 2>&1 & X=$!; sleep 1
dbus-run-session xfwm4 >/tmp/wm.log 2>&1 & W=$!; sleep 2
# fake bottom taskbar 27px
$PY - <<'P' &
import tkinter as tk,importlib.util
import glob, os, re
HERE = os.environ["HERE"]
PANEL = os.environ.get("PANEL") or max(
    glob.glob(os.path.join(HERE, "..", "zigbee-panel-v*.py")),
    key=lambda p: int(re.search(r"-v(\d+)", p).group(1)))
sp=importlib.util.spec_from_file_location("z",PANEL);z=importlib.util.module_from_spec(sp);sp.loader.exec_module(z)
r=tk.Tk();r.attributes("-type","dock");r.geometry("1920x27+0+1053");r.configure(bg="#eee");r.update()
d=z.Desktop(r);w=d.window();import ctypes
v=(ctypes.c_long*12)(0,0,0,27,0,0,0,0,0,0,0,1919);d.x.XChangeProperty(d.d,w,d.atom("_NET_WM_STRUT_PARTIAL"),6,32,0,v,12);d.x.XFlush(d.d);r.mainloop()
P
T=$!; sleep 1
shot(){ import -window root $OUT/$1.png; }
geo(){ xwininfo -id $(xdotool search --name "Zigbee Panel"|tail -1)|grep -E "Absolute|Width|Height"|tr -s ' \n' ' ';echo; }
click(){ set -- $1 $2 $(xwininfo -id $(xdotool search --name "Zigbee Panel"|tail -1)|awk '/Absolute/{print $NF}'); xdotool mousemove $(($3+$1)) $(($4+$2)); sleep .4; xdotool click 1; sleep 1.2; }
N=/tmp/h/.config/zigbee-panel
panel(){ [ -n "$A" ] && { kill $A; sleep .5; }; $PY $HERE/fake_panel.py >>/tmp/app.log 2>&1 & A=$!; sleep 5; }
settings(){ mkdir -p $N; echo "$1" > $N/news.json; }
at(){ set -- $1 $2 $(xwininfo -id $(xdotool search --name "Zigbee Panel"|tail -1)|awk '/Absolute/{print $NF}'); xdotool mousemove $(($3+$1)) $(($4+$2)); sleep .4; }
finish(){ echo "-- program log (empty is good):"; cat /tmp/app.log; kill $(jobs -p) 2>/dev/null; wait 2>/dev/null; }
A=; : > /tmp/app.log
