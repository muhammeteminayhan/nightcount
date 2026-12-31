# Shell helpers shared by the gate scripts from Phase 4 on; source it after setting ROOT, OUT
# and LOGS. (phase1_gate.sh and phase3_gate.sh keep their own copies: they ran as committed.)

log() { echo "$(date +%T) $*" | tee -a "$OUT/run.txt"; }
pl1() {
  local f=/sys/class/powercap/intel-rapl-mmio:0/constraint_0_power_limit_uw
  if [ -r "$f" ]; then echo "$(($(cat "$f") / 1000000)) W"; else echo unreadable; fi
}
machine() { log "$1: PL1 $(pl1), load $(cut -d' ' -f1-3 /proc/loadavg)"; }
foreign_gazebo() {   # by executable, as in phase1_gate.sh; ours runs a world under $ROOT
  ps -eo pid,etime,comm,args | awk '($3 ~ /^ruby/ && /ign gazebo|gz sim/) || $3 == "gzserver"' \
    | grep -v -e nightcount_sim -e "$ROOT/" | cut -c1-120
}
our_stack() { ps -eo pid,args | grep -E '[i]gn gazebo.*nightcount|[r]os2 launch nightcount' | cut -c1-120; }
wait_active() {   # $1: lifecycle node
  local end=$((SECONDS + 300))
  while [ "$SECONDS" -lt "$end" ]; do
    if [ "$(timeout 10 ros2 lifecycle get "$1" 2>/dev/null | cut -d' ' -f1)" = active ]; then
      log "$1 active"; return 0
    fi
    timeout 5 tail -f /dev/null
  done
  log "$1 not active after 5 min; see $LOGS/launch.log"; return 1
}
