import ctypes
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock
from contextlib import redirect_stdout
from io import StringIO
import desktop as d


class TestDesktop(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'Дождь $x;пейзаж &.JPG'
        self.path.write_bytes(b'\xff\xd8\xff' + bytes(50))
        mock = patch.object(d.subprocess,'run')
        self.cmd = mock.start()
        self.cmd.return_value.stdout = ""
        self.addCleanup(mock.stop)

    @patch.object(sys, "platform", "linux")
    def test_images(self):
        self.assertEqual(d.image_path(str(self.path)),self.path)
        for ext, body in (('png', b'\x89PNG\r\n\x1a\n'), ('bmp',b'BM'), ('webp', b'RIFF0000WEBP')):
            p=self.path.with_suffix('.'+ext)
            p.write_bytes(body)
            self.assertEqual(d.image_path(p),p)
        for ext, body in (('jpg',b''),('png', b'exe'), ('webp',b'RIFF0000WAVE'), ('exe',b'BM')):
            p=self.path.with_suffix('.'+ext)
            p.write_bytes(body)
            with self.assertRaises(ValueError):
                d.image_path(p)

    @patch.dict(os.environ, XDG_CURRENT_DESKTOP='ubuntu:GNOME')
    def test_gnome(self):
        self.cmd.return_value.stdout = "picture-uri\npicture-uri-dark\n"
        d.apply_linux(self.path)
        self.assertEqual(self.cmd.call_count,3)
        self.assertEqual(self.cmd.call_args.args[0],('gsettings','set','org.gnome.desktop.background','picture-uri-dark',self.path.as_uri()))

    @patch.dict(os.environ, XDG_CURRENT_DESKTOP='X-Cinnamon')
    def test_cinnamon(self):
        self.cmd.return_value.stdout = "picture-uri\n"
        d.apply_linux(self.path)
        self.assertEqual(self.cmd.call_count,2)
        self.assertEqual(self.cmd.call_args.args[0],('gsettings','set','org.cinnamon.desktop.background','picture-uri',self.path.as_uri()))

    @patch.dict(os.environ, XDG_CURRENT_DESKTOP='KDE')
    def test_kde(self):
        d.apply_linux(self.path)
        self.assertEqual(self.cmd.call_args.args[0],('plasma-apply-wallpaperimage',str(self.path)))
        self.assertFalse(self.cmd.call_args.kwargs.get('shell', False))

    @patch.dict(os.environ, XDG_CURRENT_DESKTOP='XFCE')
    def test_xfce(self):
        self.cmd.return_value.stdout = "/backdrop/screen0/monitor1/last-image\n/backdrop/screen0/monitor1/style\n/test/last-image\n"
        d.apply_linux(self.path)
        self.assertEqual(self.cmd.call_count,2)
        self.assertEqual(self.cmd.call_args.args[0],('xfconf-query','-c','xfce4-desktop','-p','/backdrop/screen0/monitor1/last-image','-s',str(self.path)))

    @patch.dict(os.environ, XDG_CURRENT_DESKTOP='other')
    def test_no_support(self):
        with self.assertRaises(RuntimeError):
            d.apply_linux(self.path)
        self.cmd.assert_not_called()

    @patch.object(ctypes,'WinDLL', create=True)
    def test_win(self,dll):
        d.apply_windows(self.path)
        dll.return_value.SystemParametersInfoW.assert_called_once_with(20,0,str(self.path),3)

    @patch('desktop.apply')
    def test_cli(self,apply):
        with patch.object(sys,'argv',['desktop.py',str(self.path)]),redirect_stdout(StringIO()):
            for answer in ('нет','', '12'):
                with patch('builtins.input',return_value=answer):
                    self.assertEqual(d.main(),0)
                    apply.assert_not_called()
            with patch('builtins.input',return_value='ДА'):
                self.assertEqual(d.main(),0)
                apply.assert_called_once_with(self.path)

    @patch('desktop.apply')
    @patch('tkinter.Tk')
    @patch('tkinter.messagebox.showinfo')
    @patch('tkinter.messagebox.askyesno')
    @patch('tkinter.filedialog.askopenfilename')
    def test_gui(self,askfile,askyes,info,tk,apply):
        askfile.return_value=''
        self.assertEqual(d.gui(),0)
        askyes.assert_not_called()
        askfile.return_value=str(self.path)
        askyes.return_value=False
        self.assertEqual(d.gui(),0)
        apply.assert_not_called()
        askyes.return_value=True
        self.assertEqual(d.gui(),0)
        apply.assert_called_once_with(self.path)
        info.assert_called_once()
