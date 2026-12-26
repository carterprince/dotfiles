#!/bin/sh
# Fastfetch's CPU line with the fastest core's current clock (its own shows the kernel's theoretical maximum).
name=$(sed -n 's/^model name[^:]*: //p;T;q' /proc/cpuinfo | sed -E 's/\((R|TM)\)//g; s/ [0-9]+-Core Processor.*//; s/ CPU @.*//; s/ w\/ .*//')
khz=$(cat /sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq 2>/dev/null | sort -rn | head -1)
printf '%s (%s)' "$name" "$(getconf _NPROCESSORS_ONLN)"
[ -n "$khz" ] && awk "BEGIN { printf \" @ %.2f GHz\", $khz / 1e6 }"
for h in /sys/class/hwmon/hwmon*; do
    case $(cat "$h/name") in k10temp|coretemp)
        awk '{ t = $1 / 1000; printf " - \033[%dm%.1f°C\033[0m", t <= 60 ? 32 : t <= 80 ? 33 : 31, t }' "$h/temp1_input"
        break;;
    esac
done
echo
