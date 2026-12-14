#!/usr/bin/env bash
# Power menu (opened from the Arch icon in Waybar). Asks before acting.
set -u

choice=$(printf '%s\n' "󰐥  Shut down" "󰜉  Restart" "󰍃  Log out" "󰒲  Suspend" |
  rofi -dmenu -i -p "Power" -no-custom -theme-str 'window { width: 280px; } listview { lines: 4; }') || exit 0
[[ -z $choice ]] && exit 0
action=${choice#*  }

confirm=$(printf '%s\n' "No" "Yes, ${action,,}" |
  rofi -dmenu -i -p "${action}?" -no-custom -theme-str 'window { width: 280px; } listview { lines: 2; }') || exit 0
[[ $confirm == Yes* ]] || exit 0

case $action in
  "Shut down") systemctl poweroff ;;
  "Restart") systemctl reboot ;;
  "Log out")
    if command -v hyprshutdown >/dev/null 2>&1; then hyprshutdown; else hyprctl dispatch 'hl.dsp.exit()'; fi ;;
  "Suspend") systemctl suspend ;;
esac
