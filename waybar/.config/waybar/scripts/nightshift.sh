#!/usr/bin/env bash
# Night shift control for Waybar, via hyprsunset's IPC.
#   nightshift.sh icon              JSON for the always-visible icon (custom/nightshift-icon)
#   nightshift.sh status            JSON for the level shown on hover (custom/nightshift)
#   nightshift.sh warmer | cooler   step the colour temperature
#   nightshift.sh toggle            normal colours <-> last night-shift level
#   nightshift.sh schedule          drop manual changes; follow hyprsunset.conf again
set -u
MIN=2500 MAX=6000 STEP=250   # 6000K = normal colours (what hyprsunset reports when off)
state="${XDG_RUNTIME_DIR:-/tmp}/waybar-nightshift-off"   # holds the level saved by toggle

temp() { hyprctl hyprsunset temperature 2>/dev/null | tr -dc '0-9'; }
refresh() { pkill -RTMIN+9 -x waybar 2>/dev/null; }
set_temp() {
  local t=$1
  (( t < MIN )) && t=$MIN
  (( t > MAX )) && t=$MAX
  rm -f "$state"
  hyprctl hyprsunset temperature "$t" >/dev/null
}

case "${1:-status}" in
  warmer|cooler)
    cur=$(temp); [[ -f $state ]] && cur=$MAX; cur=${cur:-$MAX}
    if [[ $1 == warmer ]]; then set_temp $((cur - STEP)); else set_temp $((cur + STEP)); fi
    refresh ;;
  toggle)
    if [[ -f $state ]]; then
      set_temp "$(cat "$state")"
    else
      cur=$(temp); (( ${cur:-$MAX} >= MAX )) && cur=4000
      echo "$cur" > "$state"
      hyprctl hyprsunset identity >/dev/null
    fi
    refresh ;;
  schedule)
    rm -f "$state"
    pkill -x hyprsunset; sleep 0.3
    setsid hyprsunset >/dev/null 2>&1 &
    sleep 0.7; refresh ;;
  icon|status|*)
    mode=${1:-status}
    if ! pgrep -x hyprsunset >/dev/null; then
      printf '{"text":"󰖔 --","tooltip":"hyprsunset is not running (right-click to start it)","class":"off"}\n'; exit 0
    fi
    t=$(temp); t=${t:-$MAX}
    if [[ -f $state ]] || (( t >= MAX )); then
      [[ $mode == status ]] && off_text="off" || off_text="󰖨"
      printf '{"text":"%s","tooltip":"Night shift off\\nScroll up: warmer · click: back to %sK · right-click: schedule","class":"off"}\n' "$off_text" "$(cat "$state" 2>/dev/null || echo 4000)"
      exit 0
    fi
    # Warmth gauge: 6 cells, full at MIN.
    n=$(( ( (MAX - t) * 6 + (MAX - MIN) / 2 ) / (MAX - MIN) ))
    bar=""; for i in 1 2 3 4 5 6; do (( i <= n )) && bar+="▰" || bar+="▱"; done
    if [[ $mode == icon ]]; then
      printf '{"text":"󰖔","tooltip":"Night shift %sK\\nScroll: warmer/cooler · click: off · right-click: schedule","class":"on"}\n' "$t"; exit 0
    fi
    printf '{"text":"%s %sK","tooltip":"Night shift %sK\\nScroll up: warmer · down: cooler · click: off · right-click: back to schedule","class":"on","percentage":%d}\n' "$bar" "$t" "$t" $(( (MAX - t) * 100 / (MAX - MIN) )) ;;
esac
