import tempfile
import unittest
from singflow import DEMO, SR, align, decode, fixture, melody, render
import numpy as np
from pathlib import Path
import subprocess
from imageio_ffmpeg import get_ffmpeg_exe

class TestSession(unittest.TestCase):
    def test_video(self):
        with tempfile.TemporaryDirectory(dir=".") as tmp:
            wav = Path(tmp)/"test.wav"
            mp4 = wav.with_suffix(".mp4")
            fixture(wav)
            subprocess.run([get_ffmpeg_exe(),"-v","error","-f","lavfi","-i",
                "color=size=160x90:rate=25","-i",str(wav),"-shortest","-c:a","aac",str(mp4)],check=True)
            x = decode(mp4)
            plan = align(melody(x),DEMO)
            self.assertEqual((plan["shift"],plan["first"],plan["last"]),(3,1,9))
            events = plan["events"]
            self.assertEqual([e["chord"] for e in events],["D#","G#","Fm","A#7","D#"])
            np.testing.assert_allclose([e["start"] for e in events],[.25,2.13,4.07,4.83,5.89],atol=.06)
            for style in ("picked","keys"):
                y = render(plan,len(x),style)
                self.assertEqual(len(x),len(y))
                self.assertTrue(.02<np.max(abs(y))<1)
                self.assertFalse(y[int(3.6*SR):int(3.95*SR)].any())

    def test_silence(self):
        with self.assertRaises(ValueError):
            align(melody(np.zeros(SR)),DEMO)
