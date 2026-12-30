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

    def test_phrase_directions(self):
        rows = [dict(text='وقتشه', mood='question', pause=550), dict(text='واقعاً', mood='surprise')]
        steps = voice.plan('fa', rows, 'وقتشه = وَقتِشه')
        self.assertEqual(steps, [('وَقتِشه?', 'question', 550), ('واقعاً!', 'surprise', 240)])
        self.assertEqual(rows[0]['text'], 'وقتشه')
        self.assertEqual(voice.lexicon('Замок и замок', 'замок = замо́к'), 'замо́к и замо́к')
        self.assertEqual(voice.lexicon('десны десныX', 'десны = дёсны'), 'дёсны десныX')
        self.assertEqual(voice.lexicon('دندان پزشک', 'دندان = دَندان\nدندان پزشک = دَندان پِزشک'), 'دَندان پِزشک')
        for bad in [dict(text='hello', mood='../bad'),dict(text='hi',pause=-1)]:
            with self.assertRaises(ValueError):
                voice.plan('ru',[bad])
        with self.assertRaises(ValueError):
            voice.plan('ru',rows,'empty = ')

    def test_tones(self):
        w = voice.reference(tone(6))
        for mood in voice.MOODS:
            self.assertIs(voice.inflect(w, mood, 0), w)
            result = voice.inflect(w, mood, 0.8)
            self.assertEqual(len(result), len(w))
            self.assertTrue(np.all(np.isfinite(result)))
            if mood != 'neutral':
                self.assertGreater(float(np.std(result-w)), 0.01)

    def test_takes(self):
        paths = {voice.profile(lang, m) for lang in ('fa','ru') for m in voice.MOODS}
        self.assertEqual(len(paths), 12)
        self.assertEqual(voice.profile('fa', 'neutral'), voice.profile('fa'))
        with self.assertRaises(ValueError):
            voice.profile('ru','../../other')
        with tempfile.TemporaryDirectory() as d, patch.object(voice, 'HOME', Path(d)):
            voice.profile('fa').write_bytes(b'base')
            voice.profile('fa','question').write_bytes(b'take')
            with TestClient(app.app, base_url="http://127.0.0.1") as c:
                h={'x-studio':app.KEY, 'origin':'http://127.0.0.1'}
                self.assertIn('question', c.get('/status',headers=h).json()['takes']['fa'])
                res=c.post('/readback/fa',headers=h,json={'rows':[{'text':'هنوز','mood':'question'}]})
                self.assertEqual(res.json()[0][0],'هنوز?')
                self.assertEqual(c.post('/remove/fa?mood=question', headers=h).status_code,200)
                self.assertFalse(voice.profile('fa','question').exists())
                self.assertEqual(voice.profile('fa').read_bytes(),b'base')

    def test_locked_pronunciation(self):
        src = tone(3)
        data = voice.reshape(src, 'question', focus=0.55)
        samples, sr = sf.read(io.BytesIO(data))
        self.assertEqual(sr, 24000)
        self.assertEqual(len(samples), 3*24000)
        self.assertLess(float(np.max(abs(samples))), 1)
        with self.assertRaises(ValueError):
            voice.reshape(src, 'question', focus=1.1)
        with TestClient(app.app, base_url="http://127.0.0.1") as c:
            r=c.post('/reshape/calm/mp3?focus=0.3', content=src,
                     headers={'x-studio':app.KEY, 'origin':'http://127.0.0.1'})
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.headers['content-type'], 'audio/mpeg')
            self.assertGreater(len(r.content), 10000)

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
