import unittest, tempfile
from pathlib import Path
from unittest.mock import patch
import reader


class NativeTest(unittest.TestCase):
    def test_local_only(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            reader, "root", Path(tmp)
        ), patch.object(reader.os, "startfile", create=True) as launch:
            folder = Path(tmp) / "sample"
            folder.mkdir()
            for f in ["photo.jpg", "document.PDF", "program.exe"]:
                (folder / f).touch()
            row = ["", "", "", "", "", 1, None]
            with patch.object(reader, "chats", [dict(rows=[row], folder=folder)]):
                for f in ["photo.jpg", "document.PDF"]:
                    row[4] = f
                    reader.open_native(0, 0)
                    launch.assert_called_with((folder / f).resolve())
                for f in [
                    "program.exe",
                    "../sample/photo.jpg",
                    "missing.jpg",
                    str(folder / "photo.jpg"),
                ]:
                    row[4] = f
                    with self.assertRaises(ValueError):
                        reader.open_native(0, 0)
                self.assertEqual(launch.call_count, 2)
