from pathlib import Path
from huggingface_hub import hf_hub_download
import wave, json
try:
    from piper_tts import PiperVoice
except ImportError:
    from piper import PiperVoice
root = Path(__file__).parent
repo = "navgurukul-ai-labs/text-to-speech-en-IN-piper"
fname = "en_IN-dataset=spicor-english-base=ljspeech-epochs=1089.onnx"
model = hf_hub_download(repo_id=repo, filename=fname, revision="main")
config = hf_hub_download(repo_id=repo, filename=fname+".json", revision="main")
voice = PiperVoice.load(model, config_path=config)
dest = root/"indian-audio"
dest.mkdir(exist_ok=True)
lines = json.loads((root/"narration.json").read_text())
for i, line in enumerate(lines):
    with wave.open(str(dest/f"{i:02d}.wav"), "wb") as w:
        voice.synthesize_wav(line, w)
    with wave.open(str(dest/f"{i:02d}.wav"), "rb") as w:
        print(i, w.getframerate(), round(w.getnframes()/w.getframerate(), 2), flush=True)
print("Successfully generated",len(lines),"Indian English narration tracks",flush=True)
