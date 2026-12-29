#!/bin/bash
# Contact sheet of one composition at chosen times.
# Usage: contact_sheet.sh PROJECT.ecproj "Comp name" OUT.png TIME [TIME ...]      Needs python3 with Pillow.
set -eu
[ $# -ge 4 ] || { sed -n 2,3p "$0"; exit 1; }
P=$1; C=$2; OUT=$3; shift 3; TIMES=("$@")
CLI=${EFFECTCRAFT_CLI:-}
if [ -z "$CLI" ]; then for d in "$HOME/Applications" /Applications; do [ -x "$d/EffectCraft.app/Contents/MacOS/effectcraft-cli" ] && CLI="$d/EffectCraft.app/Contents/MacOS/effectcraft-cli" && break; done; fi
[ -n "$CLI" ] || { echo "effectcraft-cli not found; set EFFECTCRAFT_CLI" >&2; exit 1; }
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
for k in 0 1 2; do ( for ((i=k;i<${#TIMES[@]};i+=3)); do "$CLI" render-frame --project "$P" --comp "$C" --time "${TIMES[$i]}" --max-side 640 --out "$W/$i.png" >"$W/$i.log" 2>&1 || true; done ) & done; wait
for i in "${!TIMES[@]}"; do [ -s "$W/$i.png" ] || { echo "No frame at ${TIMES[$i]}s:" >&2; cat "$W/$i.log" >&2; exit 1; }; done
python3 - "$W" "$OUT" "${TIMES[@]}" <<'PY'
import sys
from PIL import Image,ImageDraw
w,out,*t=sys.argv[1:]
im=[Image.open(f'{w}/{i}.png').convert('RGB') for i in range(len(t))]; a,b=im[0].size
s=Image.new('RGB',(a*3,b*((len(t)+2)//3)))
for i,m in enumerate(im): ImageDraw.Draw(m).text((6,6),t[i]+'s',fill='yellow'); s.paste(m,((i%3)*a,(i//3)*b))
s.save(out); print(out)
PY
