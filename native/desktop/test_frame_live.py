from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock
import frame_live as live


class LiveTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.session = live.Session()
        self.exe = self.root / live.WORKER
        self.exe.touch()
        self.session.tool = self.exe
        self.movie = self.root / "Зима & sea 1.MP4"
        self.movie.touch()

    @patch.object(live.subprocess, "Popen")
    def test_start_stop(self, popen):
        popen.return_value.poll.return_value = None
        self.session.start(self.movie, "fit", False)
        self.assertEqual(popen.call_args.args[0], [str(self.exe), "run-video",
                         str(self.movie), "--scale", "fit"])
        self.assertFalse(popen.call_args.kwargs["shell"])
        self.session.stop()
        popen.return_value.kill.assert_called_once()
        popen.return_value.wait.assert_called_once()
        self.assertIsNone(self.session.child)

    def test_scenes(self):
        scene, model = self.root / "sky.pkg", self.root / "hero.model3.json"
        scene.touch()
        model.touch()
        self.assertEqual(live.arguments(scene, "fill", False), ["run-scene", str(scene), "--mute"])
        self.assertEqual(live.arguments(scene, "fill", True), ["run-scene", str(scene)])
        self.assertEqual(live.arguments(model, "fit", False), ["run-live2d", str(model)])

    def test_unsupported(self):
        for name in ("project.json", "web.html", "script.cmd", "app.exe"):
            f = self.root / name
            f.touch()
            with self.assertRaises(ValueError):
                self.session.start(f, "fill", True)
        with self.assertRaises(ValueError):
            live.arguments(self.movie, "--other", False)
        with self.assertRaises(ValueError):
            live.application(self.movie)

    @patch.object(live, "spawn")
    def test_gallery_cleanup(self, spawn):
        def export(path, fmt):
            Path(path).write_bytes(b"test")
            return True
        self.session.selected(Mock(save=export), "center", True)
        path = Path(spawn.call_args.args[1][1])
        self.assertTrue(path.exists())
        self.assertEqual(spawn.call_args.args[1][-1], "--unmute")
        self.session.stop()
        self.assertFalse(path.exists())
        self.assertTrue(self.movie.exists())

    @patch.object(live, "spawn")
    def test_manager(self, spawn):
        with patch.object(live, "WINDOWS", True), patch.object(live, "WORKER", "frame-tools.exe"):
            folder = self.root / "bin"
            folder.mkdir()
            worker = folder / "frame-tools.exe"
            worker.touch()
            self.session.tool = worker
            (self.root / "frame-rust.exe").touch()
            self.session.open_manager()
            spawn.assert_called_once_with(self.root / "frame-rust.exe", [])


class DownloadTests(unittest.TestCase):
    def test_store_and_verify_without_player(self):
        import json
        import motion
        root = Path(__file__).resolve().parents[1]
        with TemporaryDirectory() as tmp:
            for item in json.loads((root / "motion/index.json").read_text("utf-8")):
                if item["id"] == "moon":
                    self.assertEqual(motion.url(item, ""), motion.MOON)
                    continue
                name = item["id"] + ".mp4"
                data = (root.parent / "motion" / name).read_bytes()
                dest = Path(tmp) / name
                motion.store(item, data, dest)
                self.assertEqual(dest.read_bytes(), data)
                with self.assertRaises(FileExistsError):
                    motion.store(item, data, dest)
                dest.unlink()
                with self.assertRaises(ValueError):
                    motion.store(item, data[:-1], dest)
                with self.assertRaises(ValueError):
                    motion.store(item, bytes(len(data)), dest)
                self.assertFalse(dest.exists())


if __name__ == "__main__":
    unittest.main()
