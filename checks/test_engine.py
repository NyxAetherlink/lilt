"""These tests use simulated HTTP, never a microphone or a real credential."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"app"))
import engine as e
AUDIO=b'\x01\x04'*24000
CFG=dict(model="groq",fallback=True,vocabulary="Wayland",language="en")

class EngineTests(unittest.TestCase):
    def test_form(self):
        with patch('requests.Session.post') as send:
            send.return_value.status_code=200
            send.return_value.json.return_value={"text":"  Test sentence.  "}
            for model in ("groq","turbo"):
                result=e.transcribe(AUDIO,dict(CFG,model=model),"placeholder")
                self.assertEqual(result,("Test sentence.",model,""))
                opts=send.call_args.kwargs
                self.assertEqual(opts['data']['model'],e.MODELS[model])
                self.assertEqual(opts['files']['file'][1][:4],b'RIFF')
                self.assertFalse(opts['allow_redirects'])
                self.assertEqual(opts['data']['prompt'],"Wayland")
    def test_no_network_when_local(self):
        with patch.object(e,'cloud') as cloud,patch.object(e,'local',return_value='Offline'):
            self.assertEqual(e.transcribe(AUDIO,dict(CFG,model="small"),"unused")[1],"small")
            self.assertEqual(e.transcribe(AUDIO,CFG,"")[1],"small")
            cloud.assert_not_called()
    def test_two_fallbacks(self):
        with patch('requests.Session.post') as send,patch.object(e,'local',side_effect=[e.Problem('missing'),'Result']):
            send.return_value.status_code=429
            result=e.transcribe(AUDIO,CFG,"placeholder")
            self.assertEqual(result[1],"base")
            self.assertIn('limit',result[2])
    def test_strict_mode(self):
        with patch.object(e,'local') as offline:
            with self.assertRaises(e.Problem):e.transcribe(AUDIO,dict(CFG,fallback=False),"")
            offline.assert_not_called()
    def test_empty_audio(self):
        with self.assertRaises(e.Problem):e.transcribe(b'',CFG,'')
        with patch.object(e,'local',return_value='[BLANK_AUDIO]'):
            with self.assertRaises(e.Problem):e.transcribe(AUDIO,CFG,'')
    def test_recording_limit(self):
        with self.assertRaises(e.Problem):e.transcribe(b'\x00'*19200001,CFG,'')
if __name__=="__main__":unittest.main()
