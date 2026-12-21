"""Lilt. No recordings or transcriptions on disk."""
import io, json, os, re, subprocess, sys, wave
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
MODELS = {"groq":"whisper-large-v3", "turbo":"whisper-large-v3-turbo",
          "small":"small.bin", "base":"base.bin"}
LABELS = {"groq":"Groq · Large V3", "turbo":"Groq · Turbo",
          "small":"Local · Small", "base":"Local · Base English"}
CLOUD = ("groq", "turbo")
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

def cloud(data, name, key, words, lang):
    import requests
    fields={"model":MODELS[name],"response_format":"json","temperature":"0"}
    if lang: fields["language"]=lang
    if words: fields["prompt"]=words[:360]
    try:
        with requests.Session() as session:
            session.trust_env=False
            r=session.post("https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization":"Bearer "+key},files={"file":("clip.wav",wav_bytes(data),"audio/wav")},
                data=fields,timeout=(5,48),allow_redirects=False)
            if r.status_code in (401,403): raise Problem("Check your Groq key")
            if r.status_code==429: raise Problem("Groq rate limit reached")
            if r.status_code!=200: raise Problem(f"Groq returned {r.status_code}")
            msg=r.json()
            if not isinstance(msg,dict) or not isinstance(msg.get("text"),str):
                raise Problem("Groq returned an unreadable response")
            return msg["text"].strip()
    except (requests.RequestException,ValueError):
        raise Problem("Groq unavailable")

def local(data, name, words, lang):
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
    reasons=[]
    for name in names:
        try:
            if name in CLOUD and not key: raise Problem("No Groq key")
            progress(name)
            args=(cfg.get("vocabulary",""),cfg.get("language","en"))
            text=cloud(data,name,key,*args) if name in CLOUD else local(data,name,*args)
            if not text or text.strip().upper() in ("[BLANK_AUDIO]","[SILENCE]","[NO_SPEECH]"): raise Problem("No speech recognized")
            # Preserve wording and punctuation; avoid pasting control sequences.
            text=re.sub(r"[\x00-\x1f\x7f]+"," ",text).strip()
            if not text or text.strip().upper() in ("[BLANK_AUDIO]","[SILENCE]","[NO_SPEECH]"): raise Problem("No speech recognized")
            return text,name," · ".join(reasons)
        except Problem as e:
            reasons.append(str(e))
    raise Problem(" · ".join(reasons))
