#!/usr/bin/env bash
# Phase 2 gate. Run inside scripts/shell.sh, from anywhere:
#   scripts/shell.sh scripts/phase2_gate.sh
# 1. The same scenario, generated twice in separate processes (different PYTHONHASHSEED),
#    gives byte-identical files: world, textures, ground truth, ERP, manifest.
# 2. Another seed gives another world and other databases.
# 3. The occluded scenario can be generated: its truth.db lists the hidden pallets, and in a
#    headless render their labels cannot be read from the aisle while their neighbours can.
# Everything printed goes to results/phase2/gate-<time>/run.txt, with the manifests and frames.
set -uo pipefail
[ "${NIGHTCOUNT_ENV:-}" = 1 ] || { echo "run inside scripts/shell.sh"; exit 2; }
cd "$NIGHTCOUNT_ROOT"
OUT=results/phase2/gate-$(date +%Y%m%d-%H%M%S)
WORK=$(mktemp -d)                  # generated scenarios: reproducible, not committed
mkdir -p "$OUT"
exec > >(tee "$OUT/run.txt") 2>&1
FAILED=0
step() { echo; echo "\$ $*"; "$@"; local rc=$?; [ $rc = 0 ] || { echo "exit $rc"; FAILED=1; }
        return $rc; }
generate() { step env PYTHONHASHSEED="$1" taskset -c 0-3 \
  ros2 run nightcount_eval generate_scenario "$2" --out "$WORK/$3"; }

echo "# Phase 2 gate, $(date '+%F %T'), commit $(git rev-parse --short HEAD)$(
  git diff --quiet HEAD -- src scripts scenarios || echo ', with uncommitted changes')"
echo "# work directory: $WORK"

echo; echo "## 1. Same seed, two processes"
generate 1 scenarios/s001.yaml s001_a
generate 2 scenarios/s001.yaml s001_b
step diff -r "$WORK/s001_a" "$WORK/s001_b" && echo "no difference: $(find "$WORK/s001_a" -type f |
  wc -l) files, byte for byte"
step sha256sum "$WORK"/s001_{a,b}/{world.sdf,truth.db,erp.db,manifest.json}

echo; echo "## 2. Another seed"
sed 's/^seed: 1 /seed: 2 /; s/^seed: 1$/seed: 2/' scenarios/s001.yaml > "$WORK/s001_seed2.yaml"
step grep -n '^seed' scenarios/s001.yaml "$WORK/s001_seed2.yaml"
generate 1 "$WORK/s001_seed2.yaml" s001_seed2
for f in world.sdf truth.db erp.db; do
  cmp -s "$WORK/s001_a/$f" "$WORK/s001_seed2/$f" && { echo "$f: SAME (unexpected)"; FAILED=1; } ||
    echo "$f: differs"
done

echo; echo "## 3. The occluded scenario"
generate 1 scenarios/occluded.yaml occluded
step python3 - "$WORK/occluded/truth.db" "$WORK/occluded/erp.db" <<'EOF'
import sqlite3, sys
truth, erp = (sqlite3.connect(p) for p in sys.argv[1:])
for row in truth.execute('SELECT o.occluder_id, o.hides_address, o.hides_slot, p.pallet_id, '
                         'p.sku, p.visible FROM occluders o JOIN pallets p ON '
                         'p.address = o.hides_address AND p.slot = o.hides_slot ORDER BY 1'):
    listed = erp.execute('SELECT quantity FROM stock WHERE address = ? AND sku = ?',
                         (row[1], row[4])).fetchone()
    print(f'{row[0]} hides {row[1]} slot {row[2]}: {row[3]} {row[4]}, visible={row[5]}, '
          f'ERP lists {listed[0] if listed else 0} of {row[4]} there')
hidden = truth.execute('SELECT COUNT(*) FROM pallets WHERE visible = 0').fetchone()[0]
print('hidden pallets:', hidden)
EOF
HIDDEN=$(python3 -c "import sqlite3, sys; print(' '.join(r[0] for r in sqlite3.connect(sys.argv[1]
  ).execute('SELECT hides_address FROM occluders ORDER BY 1')))" "$WORK/occluded/truth.db")
step python3 scripts/check_scene_labels.py "$WORK/occluded" $HIDDEN --out "$WORK/check_occluded"
step python3 scripts/check_scene_labels.py "$WORK/s001_a" B01-01 D02-01 A05-01 A05-02 A02-03 \
  B02-02 --out "$WORK/check_s001"

for d in s001_a s001_b s001_seed2 occluded; do cp "$WORK/$d/manifest.json" "$OUT/$d.manifest.json"; done
mkdir -p "$OUT/frames"
for d in occluded s001; do
  for f in "$WORK/check_$d"/*.jpg; do cp "$f" "$OUT/frames/${d}_$(basename "$f")"; done
done
echo; echo "# gate: $([ $FAILED = 0 ] && echo PASSED || echo FAILED), $(date '+%F %T')"
exit $FAILED
