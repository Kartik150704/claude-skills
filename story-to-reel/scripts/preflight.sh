#!/usr/bin/env bash
# Report which tools story-to-reel needs are present. Installs nothing.
SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
ok(){ printf "  [ok]      %s\n" "$1"; }
miss(){ printf "  [missing] %s  ->  %s\n" "$1" "$2"; }
echo "story-to-reel preflight"
command -v ffmpeg >/dev/null && ok "ffmpeg" || miss "ffmpeg" "brew install ffmpeg"
command -v ffprobe >/dev/null && ok "ffprobe" || miss "ffprobe" "brew install ffmpeg"
command -v node >/dev/null && ok "node $(node -v)" || miss "node" "brew install node"
[ -d "/Applications/Google Chrome.app" ] && ok "Google Chrome" || miss "Google Chrome" "install Chrome or set CHROME_PATH"
[ -d "$SKILL_DIR/node_modules/puppeteer-core" ] && ok "puppeteer-core" || miss "puppeteer-core" "npm install --prefix $SKILL_DIR"
[ -d "$SKILL_DIR/node_modules/three" ] && ok "three" || miss "three" "npm install --prefix $SKILL_DIR"
command -v agy >/dev/null && ok "agy" || miss "agy" "install the Antigravity CLI"
if [ -n "$ELEVENLABS_API_KEY$ELEVEN_LABS_API_KEY" ] || grep -qE '^(ELEVENLABS_API_KEY|ELEVEN_LABS_API_KEY)=' .env 2>/dev/null; then
  ok "ElevenLabs key"; else miss "ElevenLabs key" "add ELEVENLABS_API_KEY to ./.env (or use --voice say:<Voice>)"; fi
B=$(ls -d ~/.claude/plugins/marketplaces/brag/skills/brag/assets 2>/dev/null)
[ -n "$B" ] && ok "brag music+sfx at $B" || echo "  [info]    brag assets not found; bring your own music/sfx"
