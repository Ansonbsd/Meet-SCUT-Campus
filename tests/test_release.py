"""Integrity and API contract checks. Runs without network access."""
from pathlib import Path
import unittest,io,hashlib,wave,json
from unittest.mock import patch
import server,guide
class Release(unittest.TestCase):
    def test_voice_matches_text(self):
        for entry in guide.cards():
            file=server.HERE/'narration'/(hashlib.sha256(entry['text'].encode()).hexdigest()[:20]+'.wav')
            with wave.open(str(file)) as wav:
                self.assertEqual(wav.getparams()[:3],(1,2,24000))
                self.assertGreater(wav.getnframes(),24000)
                self.assertEqual(len(wav.readframes(wav.getnframes())),wav.getnframes()*2)
    def test_animation(self):
        for mode,count in enumerate([144,48,48]):
            for i in range(count):
                b=(server.WEB/'frames'/f'{mode}-{i}.webp').read_bytes()
                self.assertEqual(b[:4],b'RIFF')
                self.assertEqual(b[8:12],b'WEBP')
                self.assertEqual(len(b),int.from_bytes(b[4:8],'little')+8)
    def test_actor_blob(self):
        import struct
        raw=(server.WEB/'actor.bin').read_bytes()
        self.assertEqual(struct.unpack_from('<4I',raw),(2,72,6,512))
        self.assertEqual(len(raw),10051852)
        ref=json.loads((server.HERE/'notes'/'browser.json').read_text(encoding="utf8"))
        self.assertEqual(hashlib.sha256(raw).hexdigest(),ref['weights'])
    def test_voice_transport(self):
        entry=server.CARDS["hello"]
        raw=server.voice(entry['text'])
        n=int.from_bytes(raw[:4],'little')
        meta=json.loads(raw[4:n+4])
        self.assertEqual(''.join(seg['text'] for seg in meta['segments']),entry['text'])
        self.assertGreater(len(meta['frames']),100)
        self.assertEqual(raw[n+4:n+8],b'RIFF')
    @patch.object(server,'brain',None)
    def test_without_model(self):
        self.assertTrue(server.ask('五山校区',[])['fallback'])
        self.assertEqual(server.ask('今天的天气？',[])['id'],'unknown')
if __name__=='__main__':unittest.main()


