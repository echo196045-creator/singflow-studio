"""Install the two pinned SenseVoice assets, without extracting arbitrary paths."""
from pathlib import Path
import hashlib, shutil, urllib.request, tarfile, tempfile

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17"
URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/" + MODEL.name + ".tar.bz2"
EXPECTED = {
    "model.int8.onnx": "c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51",
    "tokens.txt": "f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc",
}

def valid(p):
    if not p.is_file():
        return False
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()==EXPECTED[p.name]

def main():
    MODEL.mkdir(exist_ok=True)
    if all(valid(MODEL/n) for n in EXPECTED):
        print("SenseVoice verified")
        return
    print("Downloading SenseVoice...",flush=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        folder=Path(tmp)
        with urllib.request.urlopen(URL,timeout=120) as request, tarfile.open(fileobj=request,mode="r|bz2") as tar:
            for m in tar:
                name=Path(m.name).name
                if name in EXPECTED and m.isfile() and m.size<=250000000:
                    with (folder/name).open("wb") as out:
                        shutil.copyfileobj(tar.extractfile(m),out)
        if not all(valid(folder/n) for n in EXPECTED):
            raise ValueError("Model verification failed. Check upstream version.")
        for name in EXPECTED:
            (folder/name).replace(MODEL/name)
    print("SenseVoice installed and verified")

if __name__=="__main__":
    main()
