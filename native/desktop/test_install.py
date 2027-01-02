import ctypes
import os
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch
import install

class TestWallpaper(TestCase):
    def setUp(self):
        self.path = Path(__file__).resolve().parent / 'naïve folder with spaces & sun.jpg'
        mock = patch.object(install, "_command", return_value=[])
        self.command = mock.start()
        self.addCleanup(mock.stop)

    def test_linux(self):
        for env,tool in [('X-Cinnamon','gsettings'),('ubuntu:GNOME','gsettings'),
                         ('KDE','plasma-apply-wallpaperimage'),('MATE','gsettings'),('XFCE','xfconf-query')]:
            with self.subTest(env=env), patch.dict(os.environ, XDG_CURRENT_DESKTOP=env):
                self.command.reset_mock()
                self.command.return_value = ['picture-uri','picture-uri-dark','/backdrop/c/d/last-image']
                install._linux(self.path)
                self.assertEqual(self.command.call_args.args[0],tool)
                self.assertIn(self.command.call_args.args[-1], [str(self.path),self.path.as_uri()])
                if env=='ubuntu:GNOME':
                    self.assertEqual(self.command.call_count,3)
        with patch.dict(os.environ, XDG_CURRENT_DESKTOP="unavailable"), self.assertRaises(RuntimeError):
            install._linux(self.path)

    @patch.object(ctypes,'WinDLL',create=True)
    def test_windows(self, dll):
        install._windows(self.path)
        dll.return_value.SystemParametersInfoW.assert_called_once_with(20,0,str(self.path),3)

    def test_missing(self):
        with self.assertRaises(FileNotFoundError):
            install.apply(self.path)
        self.command.assert_not_called()

if __name__ == '__main__':
    main()
