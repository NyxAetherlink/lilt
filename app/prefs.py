import json,os
from pathlib import Path
import gi
gi.require_version('Secret','1')
from gi.repository import Secret, GLib
from engine import MODELS
DIR=Path(GLib.get_user_config_dir())/'lilt'
DEFAULT=dict(endpoint="",custom_model="",model="groq",fallback=True,language="en",clipboard=False,banners=False,hold=False,preview=False,compact=True,style="Bars",color="Aurora",
             microphone="",vocabulary="GNOME, Groq, Lilt, Wayland")
SCHEMA=Secret.Schema.new("io.github.nyxaetherlink.Lilt",Secret.SchemaFlags.NONE,
                       {"provider":Secret.SchemaAttributeType.STRING})
def get_key(provider="groq"):
    return Secret.password_lookup_sync(SCHEMA,{"provider":provider},None) or ""
def set_key(value,provider="groq"):
    attrs={"provider":provider}
    if value:
        if not Secret.password_store_sync(SCHEMA,attrs,Secret.COLLECTION_DEFAULT,
            "Lilt • "+provider+" transcription",value,None): raise RuntimeError("Keyring locked")
    else: Secret.password_clear_sync(SCHEMA,attrs,None)
def load():
    d=DEFAULT.copy()
    try:
        src=json.loads((DIR/'settings.json').read_text())
        for k,v in DEFAULT.items():
            if isinstance(src.get(k),type(v)):d[k]=src[k]
        if d['model'] not in MODELS:d['model']="groq"
    except (OSError,ValueError,AttributeError): pass
    return d
def save(cfg):
    DIR.mkdir(parents=True,exist_ok=True,mode=0o700)
    tmp=DIR/'.settings.tmp'
    tmp.write_text(json.dumps({k:cfg[k] for k in DEFAULT},ensure_ascii=False,indent=2))
    tmp.replace(DIR/'settings.json')
