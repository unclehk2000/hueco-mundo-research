#!/bin/bash
# Rebuild the calendar models from their 5 Nov 2026 sources with the Rikugan blend.
#   SRC: folder with Gran_Rey_Cero.pine, Desgarron.pine, Vizard.pine, Hollow.pine (5 Nov 2026 versions)
#   OUT: output folder;  PINETOOLS: a clone of github.com/unclehk2000/pinetools
#   Benihime_v3.pine (5 Nov) and Rikugan.pine (v2) in SRC are patched too, if present
# blend.py -> fix_inline -> pine_hoist -> pine_tips (unless txAdd is there) -> seal -> make_hm.py -> flat check copy
set -e
cd "$(dirname "$0")"
SRC=$(realpath "${SRC:-src}"); OUT=$(realpath -m "${OUT:-out}"); export PINETOOLS=$(realpath "${PINETOOLS:-../../pinetools}")
mkdir -p "$OUT/hm"
python3 blend.py "$SRC" "$OUT"
[ -f "$SRC/Benihime_v3.pine" ] && patch -s -o "$OUT/Benihime_v3.pine" "$SRC/Benihime_v3.pine" patches/benihime_v3_blend.diff
[ -f "$SRC/Rikugan.pine" ] && patch -s -o "$OUT/Rikugan.pine" "$SRC/Rikugan.pine" patches/rikugan_v2_1_release_days.diff
(cd "$PINETOOLS/hm_build" && HM_SRC="$OUT" HM_OUT="$OUT/hm" python3 make_hm.py)
sed -i 's#import Unclehk2000/HM_\(Desgarron\|GranRey\|Vizard\|Hollow\)/1 as#import Unclehk2000/HM_\1/2 as#' "$OUT/hm/Hueco_Mundo.pine"
python3 fix_inline.py "$OUT/hm/Hueco_Mundo.pine"
python3 "$PINETOOLS/pine_flat.py" "$OUT/hm/Hueco_Mundo.pine" "$OUT/HM_flat.pine" \
  --lib HM_Desgarron="$OUT/hm/HM_Desgarron.pine" --lib HM_GranRey="$OUT/hm/HM_GranRey.pine" \
  --lib HM_Vizard="$OUT/hm/HM_Vizard.pine" --lib HM_Hollow="$OUT/hm/HM_Hollow.pine"
for f in "$OUT"/*.pine "$OUT"/hm/*.pine; do python3 "$PINETOOLS/pine_size.py" "$f" | tail -1; done
