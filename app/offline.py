"""An isolated, short-lived worker releases model memory after each utterance."""
import json, os, sys
from pathlib import Path
base=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(base/"vendor"))
os.environ["OPENBLAS_NUM_THREADS"]="1"
import numpy as np
from pywhispercpp.model import Model

name=sys.argv[1]
assert name in ("base","small","tiny","tiny_en","base_multi")
model=base/"models"/(name+".bin")
if not model.is_file(): raise FileNotFoundError(name)
words,lang=json.loads(sys.stdin.buffer.readline())
data=np.frombuffer(sys.stdin.buffer.read(),dtype="<i2").astype(np.float32)/32768
engine=Model(str(model),n_threads=min(4,os.cpu_count() or 2),
    language="en" if name in ("base","tiny_en") else (lang or "auto"),
    print_progress=False,print_realtime=False,print_timestamps=False,
    no_context=True,translate=False,initial_prompt=words)
print(" ".join(segment.text.strip() for segment in engine.transcribe(data)).strip())
