"""Lilt. No recordings or transcriptions on disk."""
import io, json, os, re, subprocess, sys, wave
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
from urllib.parse import urlsplit
from models import CATALOG
from threading import Lock

_local_lock = Lock()

MODELS = {"groq":"whisper-large-v3", "turbo":"whisper-large-v3-turbo", "custom":""}
CLOUD = tuple(MODELS)
LABELS = {"groq":"Groq · Large V3", "turbo":"Groq · Turbo", "custom":"Custom · OpenAI-compatible"}
for name, (label, *_) in CATALOG.items():
    MODELS[name] = name + ".bin"
    LABELS[name] = "Local · " + label

class Problem(Exception): pass

def wav_bytes(data):
    f=io.BytesIO()
    with wave.open(f,'wb') as h:
        h.setparams((1,2,16000,0,"NONE",""))
        h.writeframes(data)
    return f.getvalue()

def example():
    try:
        voice=subprocess.check_output(["espeak-ng","-s","145","-v","en-us","--stdout",
            "The blue train arrives at the station at nine o'clock."],timeout=6)
        return subprocess.run(["ffmpeg","-loglevel","error","-i","pipe:0","-ar","16000","-ac","1",
            "-f","s16le","pipe:1"],input=voice,check=True,stdout=subprocess.PIPE,timeout=10).stdout
    except (OSError,subprocess.SubprocessError):
        raise Problem("The sample needs espeak-ng and FFmpeg.")

def endpoint(url):
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError:
        raise Problem("Invalid transcription URL") from None
    local = parsed.hostname in ("localhost", "127.0.0.1", "::1")
    if (not parsed.hostname or parsed.username is not None or parsed.query or parsed.fragment
            or any(c.isspace() or c == chr(92) for c in url)
            or not (parsed.scheme == "https" or (local and parsed.scheme == "http"))
            or not parsed.path.endswith("/audio/transcriptions")):
        raise Problem("Use an HTTPS transcription URL or local HTTP ending in /audio/transcriptions")
    return url


def cloud(data, name, key, words, lang, cfg=None):
    import requests
    custom = name == "custom"
    url = endpoint(cfg["endpoint"]) if custom else "https://api.groq.com/openai/v1/audio/transcriptions"
    provider = "Custom provider" if custom else "Groq"
    model = cfg["custom_model"] if custom else MODELS[name]
    fields={"model":model,"response_format":"json"}
    if not custom:
        fields["temperature"]="0"
    if lang: fields["language"]=lang
    if words: fields["prompt"]=words[:360]
    try:
        with requests.Session() as session:
            session.trust_env=False
            r=session.post(url,
                headers={"Authorization":"Bearer "+key} if key else {},files={"file":("clip.wav",wav_bytes(data),"audio/wav")},
                data=fields,timeout=(5,48),allow_redirects=False)
            if r.status_code in (401,403): raise Problem(provider+" rejected the key")
            if r.status_code==429: raise Problem(provider+" rate limit reached")
            if r.status_code!=200: raise Problem(f"{provider} returned {r.status_code}")
            msg=r.json()
            if not isinstance(msg,dict) or not isinstance(msg.get("text"),str):
                raise Problem(provider+" returned an unreadable response")
            return msg["text"].strip()
    except (requests.RequestException,ValueError):
        raise Problem(provider+" unavailable")

def local(data, name, words, lang):
    # A live preview and a final transcript must not load two models at once.
    with _local_lock:
        return _local(data, name, words, lang)


def _local(data, name, words, lang):
    path=BASE/"models"/MODELS[name]
    if not path.is_file(): raise Problem("Local model missing")
    try:
        child=subprocess.run([sys.executable,"-I",str(BASE/"app"/"offline.py"),name],
            input=(json.dumps([words[:360],lang])+"\n").encode()+data,
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=240)
        if child.returncode: raise Problem("Offline transcription failed")
        return child.stdout.decode().strip()
    except subprocess.TimeoutExpired: raise Problem("Local transcription timed out")
    except OSError: raise Problem("Unable to start the local engine")

def transcribe(data,cfg,key,progress=lambda name:None):
    if len(data)<9600: raise Problem("Hold that thought a little longer.")
    if len(data)>16000*2*600: raise Problem("The recording exceeds ten minutes.")
    requested=cfg["model"]
    names=[requested]
    if requested in CLOUD and cfg["fallback"]:
        names.extend(["small","base"] if cfg.get("language","en")=="en" else ["small"])
        for extra in ("base_multi","tiny_en","tiny"):
            if extra=="tiny_en" and cfg.get("language")!="en":
                continue
            if (BASE/"models"/MODELS[extra]).is_file():
                names.append(extra)
    reasons=[]
    for name in names:
        try:
            if name in ("groq","turbo") and not key: raise Problem("No Groq key")
            progress(name)
            args=(cfg.get("vocabulary",""),cfg.get("language","en"))
            text=cloud(data,name,key,*args,cfg=cfg) if name in CLOUD else local(data,name,*args)
            if not text or text.strip().upper() in ("[BLANK_AUDIO]","[SILENCE]","[NO_SPEECH]"): raise Problem("No speech recognized")
            # Preserve wording and punctuation; avoid pasting control sequences.
            text=re.sub(r"[\x00-\x1f\x7f]+"," ",text).strip()
            if not text or text.strip().upper() in ("[BLANK_AUDIO]","[SILENCE]","[NO_SPEECH]"): raise Problem("No speech recognized")
            return text,name," · ".join(reasons)
        except Problem as e:
            reasons.append(str(e))
    raise Problem(" · ".join(reasons))
