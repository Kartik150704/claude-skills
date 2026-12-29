#!/bin/bash
# Makes sounds and voiceovers with ElevenLabs. Needs curl and jq. Usage is in references/sound-and-voice.md.
#   elevenlabs.sh voices
#   elevenlabs.sh sfx OUT.mp3 SECONDS "PROMPT" [loop]
#   elevenlabs.sh music OUT.mp3 SECONDS "PROMPT"           instrumental track, 10 seconds or longer
#   elevenlabs.sh voice OUT.mp3 VOICE_ID "TEXT" [SPEED]     prints when each word is spoken
#   elevenlabs.sh transcribe FILE                           prints the words it hears, with times
# The key comes from $ELEVENLABS_API_KEY, or from the file named by $ENV_FILE (default ./.env).
# It goes to curl on standard input, so it never appears in a command line or in the output.
set -u
API=https://api.elevenlabs.io
KEY=${ELEVENLABS_API_KEY:-}
ENV_FILE=${ENV_FILE:-.env}
if [ -z "$KEY" ] && [ -f "$ENV_FILE" ]; then
  KEY=$(sed -nE 's/^(export )?ELEVENLABS_API_KEY[[:space:]]*=[[:space:]]*//p' "$ENV_FILE" | head -1 | tr -d "\"'\r\n ")
fi
[ -n "$KEY" ] || { echo "No key: set ELEVENLABS_API_KEY, or put it in $ENV_FILE" >&2; exit 1; }
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT

# call PATH [curl options]: the response lands in $TMP/out. Busy answers are tried again.
call() {
  local path=$1 code try; shift
  for try in 1 2 3 4; do
    code=$(printf 'header = "xi-api-key: %s"\n' "$KEY" | curl -s -K - -m 120 -o "$TMP/out" -w '%{http_code}' "$@" "$API$path")
    [ "$code" = 200 ] && return 0
    case $code in 409|429|5??) sleep $((try * 3));; *) break;; esac
  done
  echo "ElevenLabs answered $code: $(head -c 400 "$TMP/out" 2>/dev/null)" >&2; return 1
}
new_file() { [ ! -e "$1" ] || { echo "Already exists: $1" >&2; exit 1; }; }
usage() { sed -n '2,8p' "$0" >&2; exit 1; }

case ${1:-} in
  voices)
    call /v1/voices || exit 1
    jq -r '.voices[] | [.voice_id, .name, (.labels.gender // ""), (.labels.age // ""), (.labels.accent // ""), (.labels.use_case // "")] | @tsv' "$TMP/out" ;;
  sfx)
    [ $# -ge 4 ] || usage; new_file "$2"
    body=$(jq -nc --arg t "$4" --argjson d "$3" --argjson l "$([ "${5:-}" = loop ] && echo true || echo false)" \
      '{text: $t, duration_seconds: $d, prompt_influence: 0.5, loop: $l, model_id: "eleven_text_to_sound_v2"}') || exit 1
    call "/v1/sound-generation?output_format=mp3_44100_128" -H 'Content-Type: application/json' -d "$body" || exit 1
    mv "$TMP/out" "$2"; echo "Saved $2" ;;
  music)
    [ $# -ge 4 ] || usage; new_file "$2"
    body=$(jq -nc --arg t "$4" --argjson d "$3" '{prompt: $t, music_length_ms: ($d * 1000 | round), model_id: "music_v1", force_instrumental: true}') || exit 1
    call "/v1/music?output_format=mp3_44100_128" -H 'Content-Type: application/json' -d "$body" || exit 1
    mv "$TMP/out" "$2"; echo "Saved $2" ;;
  voice)
    [ $# -ge 4 ] || usage; new_file "$2"
    body=$(jq -nc --arg t "$4" --argjson s "${5:-1}" '{text: $t, model_id: "eleven_multilingual_v2",
      voice_settings: {stability: 0.45, similarity_boost: 0.8, style: 0.3, use_speaker_boost: true, speed: $s}}') || exit 1
    call "/v1/text-to-speech/$3/with-timestamps?output_format=mp3_44100_128" -H 'Content-Type: application/json' -d "$body" || exit 1
    jq -r .audio_base64 "$TMP/out" | base64 --decode > "$2" && echo "Saved $2"
    jq -r '.alignment as $a | reduce range(0; $a.characters | length) as $i ({words: [], open: false, tag: false};
        $a.characters[$i] as $c
        | if $c == "<" then .tag = true | .open = false
          elif .tag then (if $c == ">" then .tag = false else . end)
          elif ($c | test("\\s")) then .open = false
          elif .open then .words[-1].word += $c | .words[-1].to = $a.character_end_times_seconds[$i]
          else .open = true | .words += [{word: $c, from: $a.character_start_times_seconds[$i], to: $a.character_end_times_seconds[$i]}] end)
      | .words[] | "\(.word)\t\(.from)\t\(.to)"' "$TMP/out" ;;
  transcribe)
    [ $# -ge 2 ] && [ -f "$2" ] || usage
    call /v1/speech-to-text -F "file=@\"$2\"" --form-string model_id=scribe_v1 --form-string tag_audio_events=false || exit 1
    jq -r '.text, (.words[] | select(.type == "word") | "\(.text)\t\(.start)")' "$TMP/out" ;;
  *) usage ;;
esac
