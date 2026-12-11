#!/usr/bin/env bash
# Chat-compatible specialist dispatcher: translate|music|video|tts|research
set -Eeuo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
task="${1:?task}"; shift
case "$task" in
    translate)
        curl -s --max-time 300 http://127.0.0.1:10110/v1/chat/completions -H 'Content-Type: application/json' \
            -d "{\"model\":\"hy-mt2\",\"messages\":[{\"role\":\"user\",\"content\":\"$*\"}],\"max_tokens\":512}" \
            | python3 -c "import json,sys;print(json.load(sys.stdin)['choices'][0]['message']['content'])";;
    research)
        curl -s --max-time 1800 http://127.0.0.1:10110/v1/chat/completions -H 'Content-Type: application/json' \
            -d "{\"model\":\"mirothinker\",\"messages\":[{\"role\":\"user\",\"content\":\"$*\"}],\"max_tokens\":4096}" \
            | python3 -c "import json,sys;print(json.load(sys.stdin)['choices'][0]['message']['content'])";;
    tts)
        "$ROOT/.oracle/runtimes/omnivoice/bin/python" -c "
from omnivoice import OmniVoice
import soundfile as sf, torch
m = OmniVoice.from_pretrained('k2-fsa/OmniVoice', device_map='cpu')
a = m.generate(text='$*')
sf.write('$HOME/oracle-tts.wav', a[0], 24000)
print('$HOME/oracle-tts.wav')";;
    music)
        curl -s --max-time 30 -X POST http://127.0.0.1:8087/synth -H 'Content-Type: application/json' \
            -d "{\"style\":\"$*\",\"lyrics\":\"[verse]\\nplaceholder\"}" | python3 -c "import json,sys;print(json.load(sys.stdin)['id'])";;
    video)
        "$ROOT/.oracle/runtimes/sdcpp/1f843098c1f25f432846aa7e4fc11011b53ff51c/sd-cli" -M vid_gen \
            --diffusion-model "$ROOT/.oracle/models/wan22-5b/wan-q4ks.gguf" --llm "$ROOT/.oracle/models/wan22-5b/umt5.gguf" \
            --vae "$ROOT/.oracle/models/wan22-5b/vae.safetensors" -p "$*" -o "$HOME/oracle-video.avi" \
            --cfg-scale 5.0 --steps 20 -W 704 -H 480 --video-frames 33 --fps 24;;
esac