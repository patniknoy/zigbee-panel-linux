#!/bin/bash
# bash scenarios.sh NAME   (all pictures go to /tmp/shots). Look at the pictures afterwards.
cd "$(dirname "$0")"
ALL='["Detik","Kompas","9GAG","Lemmy Memes"]'
if [ "$1" = all ]; then for t in window news view motor broken videos menu hover opened shown delete nophoto small pump night purge offline many plain switch sync pause; do echo "=== $t"; timeout 100 bash "$0" $t; sleep 1; done; exit; fi
. ./screen.sh
settings "{\"minutes\":15,\"seconds\":10,\"layout\":\"auto\",\"on\":$ALL}"; panel
snap(){ click 1115 77; at 137 400; sleep 1; }
# in the Settings window: x from the left, y from the top or, with a minus, from the bottom
pos(){ local W=$(xdotool search --name "^Settings$"|tail -1) x=$1 y=$2; set -- $(xwininfo -id $W|awk '/Absolute|Height/{print $NF}')
       [ $y -lt 0 ] && y=$(($3+$y)); xdotool mousemove $(($1+$x)) $(($2+$y)); sleep .3; xdotool click 1; sleep 1; }
case $1 in
window) shot window1; geo; snap; shot window2; geo ;;
news)   snap; rm -f /tmp/fetchlog; export OFF=1; panel; at 137 400
        echo "photo downloads after a restart without internet (0 is good): $(grep -c img.test /tmp/fetchlog)"; shot news1
        unset OFF; touch /tmp/more; panel; at 137 400; shot news2 ;;
view)   snap; click 137 1000; shot view1; xdotool key t; sleep .5; shot view2; xdotool key t Right; sleep 1; shot view3
        xdotool mousemove 1467 33 click 1; sleep .6; echo "Open site: $(cat /tmp/cmds)"; rm -f /tmp/cmds
        settings '{"minutes":15,"seconds":10,"on":["Detik"]}'; panel   # wide photos: the title is always here
        click 137 1000; shot view5; xdotool mousemove 80 978 click 1; sleep .6
        echo "title: $(cat /tmp/cmds)"; shot view4 ;;
motor)  echo "(one logged error is expected here too)"; echo 1.42 > /tmp/amps; sleep 5; shot motor1; echo 0.9 > /tmp/amps; sleep 2; shot motor2; cat $N/motors.json; echo
        touch /tmp/evil; sleep 2; shot motor3 ;;
broken) echo "(one logged error 'not a device' is expected here)"; touch /tmp/evil; sleep 2; touch /tmp/down; sleep 2; shot broken1; touch /tmp/up; sleep 2; click 85 163; shot broken2 ;;
videos) snap; shot videos1; click 225 728; shot videos2; pos 575 -199; shot videos3; cat $N/news.json; echo
        xdotool key Escape; panel; at 137 400; shot videos4 ;;
menu)   snap; click 137 65; shot menu1; click 182 145; click 137 65; click 92 235; echo "menu commands:"; cat /tmp/cmds ;;
hover)  at 600 300; shot hover1; click 600 60; shot hover3; click 30 400; snap; shot hover4; at 137 70; shot hover5
        # upper part of the clock: a setting, never the power menu
        click 170 28; shot hover6; click 170 28; click 235 28; at 137 400; echo "top part, no commands expected: $(cat /tmp/cmds 2>/dev/null)"; geo
        snap; W=$(xdotool search --name "Zigbee Panel"|tail -1); set -- $(xwininfo -id $W|awk '/Absolute/{print $NF}')
        # a click in the same moment as the mouse arrives does nothing
        xdotool mousemove $(($1+235)) $(($2+28)) click 1; sleep 1; echo "still narrow:"; geo ;;
opened) settings "{\"minutes\":15,\"seconds\":5,\"read_do\":\"hide\",\"read_when\":\"opened\",\"on\":$ALL}"; panel; snap; shot opened1
        click 137 850; shot opened2; xdotool key Escape; sleep .6; shot opened3; cat $N/read.json; echo; panel; at 137 400; shot opened4; cat $N/news.json; echo ;;
shown)  settings "{\"minutes\":15,\"seconds\":5,\"read_do\":\"hide\",\"read_when\":\"shown\",\"on\":[\"Kompas\",\"9GAG\"]}"; panel; at 137 400; shot shown1; sleep 6; shot shown2
        click 40 770; shot shown3; at 137 400; sleep 14; shot shown4
        xdotool search --name "Zigbee Panel" | tail -1 | xargs -I{} wmctrl -i -c {}; sleep 1.5; echo "saved at closing:"; cat $N/read.json; echo; panel; at 137 400; shot shown5 ;;
delete) settings '{"minutes":15,"seconds":5,"read_do":"delete","read_when":"opened","on":["Kompas"]}'; panel; shot delete1; click 100 750; xdotool key Escape; sleep .6; shot delete2
        cat $N/read.json; echo; panel; shot delete3 ;;
pump)   export QUICK=1; echo '{"pump":0.05}' > $N/window.json; panel; echo 1.82 > /tmp/amps; sleep 5; shot pump1; snap; shot pump2; echo 0.1 > /tmp/amps; sleep 2; shot pump3 ;;
night)  echo '{"night":"always"}' > $N/window.json; panel; shot night1; at 137 500; click 1120 695; shot night2; pos 280 -76; sleep .6; shot night3; pos 658 -76; sleep .6; xdotool key Escape; sleep .5; snap; shot night4; at 137 60; shot night5; cat $N/window.json; echo ;;
purge)  click 1120 695; pos 301 172; shot purge1; pos 1163 262; shot purge2; cat $N/read.json; echo; xdotool key Escape; panel; shot purge3 ;;
offline) touch /tmp/evil; sleep 1; shot offline1; touch /tmp/down; sleep 1.5; click 335 227; shot offline2; touch /tmp/up; sleep 1.5; shot offline3 ;;
many)   C=; O='"Kompas"'; for i in 1 2 3 4 5 6 7 8; do C="$C,{\"name\":\"My long site name $i\",\"site\":\"s$i.id\",\"urls\":[\"https://x/c/cats?$i\"]}"; O="$O,\"My long site name $i\""; done
        settings "{\"on\":[$O],\"custom\":[${C#,}]}"; panel; at 137 500; click 1120 695; shot many1; settings '{"on":[]}'; panel; click 260 695; shot many2 ;;
pause)  settings '{"seconds":5,"on":["Detik"]}'; snap; panel; at 100 800; xdotool mousemove_relative 3 3; sleep .5; shot pause1; click 137 860; shot pause2
        at 137 300; sleep 12; at 100 800; xdotool mousemove_relative 3 3; sleep .5; shot pause3; click 137 860; at 137 300; sleep 7; shot pause4
        click 100 780; sleep 1; shot pause5; sleep 7; shot pause6; xdotool mousemove 1221 33 click 1; sleep .5; shot pause7; sleep 6; shot pause8
        xdotool click 1; sleep 7; shot pause9; xdotool key Escape; sleep .5
        settings '{"seconds":5,"on":["Antara","Detik","9GAG"]}'; click 1115 77; echo '{}' > $N/window.json; panel; at 110 760; xdotool mousemove_relative 3 3; sleep .5; shot pause10; click 1028 756; shot pause11
        settings '{"seconds":5,"on":["9GAG"]}'; panel; at 110 760; xdotool mousemove_relative 3 3; sleep .5; shot pause12 ;;
sync)   C='{"name":"Lemmy cats","site":"lemmy.world","urls":["https://x/c/cats?1"]},{"name":"liputan6.com","site":"liputan6.com","urls":["https://x/c/cats?2"]}'
        mkdir -p $N; echo "{\"Kompas\":$(($(date +%s)-90000)),\"Tempo\":1700000000}" > $N/sync.json
        settings "{\"on\":[\"Antara\",\"Detik\",\"NASA\",\"9GAG\",\"Lemmy cats\",\"liputan6.com\"],\"custom\":[$C]}"; panel; at 137 500; click 1120 695; pos 361 52; shot sync1
        pos 133 332; shot sync2; pos 396 300; shot sync3; grep -c "Lemmy cats" $N/news.json; pos 133 332; pos 316 300; shot sync4; grep -c "Lemmy cats" $N/news.json $N/sync.json; cat $N/sync.json; echo ;;
plain)  export NOPIL=1; panel; shot plain1; click 1120 695; shot plain2; xdotool key Escape; sleep .5; snap; at 137 28; shot plain3; click 137 65; shot plain4 ;;
switch) click 340 467; shot switch1; sleep 1; shot switch2; click 340 467; sleep 1; shot switch3 ;;
small)  W=$(xdotool search --name "Zigbee Panel"|tail -1); xdotool windowsize $W 800 850; sleep 1; at 700 40; shot small1; xdotool windowsize $W 1600 1000; sleep 1; at 1300 40; shot small2 ;;
nophoto) settings '{"minutes":15,"seconds":60,"on":["Antara","Detik","Kompas"]}'; panel; at 137 400; shot nophoto1; click 150 780; sleep 1; shot nophoto2; xdotool key Escape; sleep .5; snap; shot nophoto3 ;;
esac
finish
