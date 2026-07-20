import importlib.util
import io
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "skills/download-wechat-channels/scripts/wx_channels.py"
SPEC = importlib.util.spec_from_file_location("wx_channels", SCRIPT)
wx_channels = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(wx_channels)


class WxChannelsTests(unittest.TestCase):
    def test_selects_safe_windows_asset(self):
        assets = [
            {"name": "wx_video_download_v1_windows_x86_64.zip"},
            {"name": "wx_video_download_safe_v1_windows_x86_64.zip"},
        ]
        selected = wx_channels.select_asset(assets, "windows", "x86_64")
        self.assertIn("_safe_", selected["name"])

    def test_reads_checksum_for_exact_filename(self):
        digest = "a" * 64
        self.assertEqual(wx_channels.expected_checksum(f"{digest}  file.zip\n", "file.zip"), digest)

    def test_rejects_unsafe_archive_path(self):
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "bad.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("../outside", "bad")
            with self.assertRaises(SystemExit):
                wx_channels.safe_extract(archive, Path(temp) / "out")

    def test_rejects_tar_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "bad.tar.gz"
            with tarfile.open(archive, "w:gz") as bundle:
                regular = tarfile.TarInfo("binary")
                regular.size = 2
                bundle.addfile(regular, io.BytesIO(b"ok"))
                link = tarfile.TarInfo("link")
                link.type = tarfile.SYMTYPE
                link.linkname = "/tmp/outside"
                bundle.addfile(link)
            with self.assertRaises(SystemExit):
                wx_channels.safe_extract(archive, Path(temp) / "out")


if __name__ == "__main__":
    unittest.main()
