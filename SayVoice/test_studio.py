"""Offline checks with synthetic data. Run python -m unittest inside the studio directory."""
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import numpy as np
import soundfile as sf
import app
import voice


def tone(seconds, gain=0.1):
    w = gain * np.sin(np.arange(seconds*24000) * (2*np.pi*220/24000))
    buf = io.BytesIO()
    sf.write(buf, w, 24000, format="WAV")
    return buf.getvalue()


class Checks(unittest.TestCase):
    def test_reference(self):
        self.assertAlmostEqual(len(voice.reference(tone(7))) / 24000, 7, places=2)
        for data in (b"bad", tone(1), tone(7, 0), tone(12), tone(6, 2)):
            with self.assertRaises(ValueError):
                voice.reference(data)

    def test_text(self):
        self.assertEqual(voice.parts('كي؟', 'fa'), ['کی?'])
        self.assertEqual(voice.parts('Привет! Как дела?', 'ru'), ['Привет!', 'Как дела?'])
        parts = voice.parts('سلام دوست من ' * 45, 'fa')
        self.assertTrue(all(len(p) <= 105 for p in parts))
        self.assertEqual(' '.join(parts), ('سلام دوست من '*45).strip())
        for s in ('', '۱۲ بار', 'a'*1501):
            with self.assertRaises(ValueError):
                voice.parts(s, 'fa')

    def test_profile_isolation(self):
        with tempfile.TemporaryDirectory() as d, patch.object(voice, 'HOME', Path(d)):
            voice.profile('fa').write_bytes(b'test')
            self.assertFalse(voice.profile('ru').exists())
            with self.assertRaises(ValueError):
                voice.profile('../secret')
            with self.assertRaises(ValueError):
                voice.synth('ru', 'Привет.')

    def test_mp3(self):
        data = voice.ffmpeg(tone(6), [], ['-codec:a', 'libmp3lame', '-b:a', '160k', '-f', 'mp3'])
        self.assertGreater(len(voice.reference(data)), 5*24000)

    def test_browser_boundary(self):
        with tempfile.TemporaryDirectory() as d, patch.object(voice, 'HOME', Path(d)):
            with TestClient(app.app, base_url="http://127.0.0.1") as c:
                self.assertEqual(c.get('/').status_code, 200)
                self.assertEqual(c.get('/status').status_code, 403)
                self.assertEqual(c.get('/', headers={'host':'foreign.test'}).status_code, 403)
                headers={'x-studio':app.KEY}
                self.assertEqual(c.get('/status', headers=headers).json()['profiles'], {'ru':False,'fa':False})
                self.assertEqual(c.post('/remove/ru', headers=headers).status_code, 403)
                headers['origin']='http://127.0.0.1'
                self.assertEqual(c.post('/remove/ru', headers=headers).status_code, 200)
                self.assertEqual(c.post('/profile/ru', content=b'broken', headers=headers).status_code, 400)


if __name__ == '__main__':
    unittest.main()
