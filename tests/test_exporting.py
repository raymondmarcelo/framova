import unittest
from types import SimpleNamespace
from unittest.mock import patch

from sclip import encoding, exporting
from sclip.util import Stopped


VIDEO = {"codec_type": "video", "codec_name": "h264", "width": 1080, "height": 1400, "avg_frame_rate": "60/1"}
AUDIO = {"codec_type": "audio", "codec_name": "aac"}
OPTIONS = dict(format="mp4", codec="h264", width="source", fps="source", rate="auto", audio=True)


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.info = patch.object(exporting, "media_info", return_value=(VIDEO, AUDIO)).start()
        self.select = patch.object(encoding, "select_encoder", return_value="h264_nvenc").start()
        self.run = patch.object(exporting, "run").start()
        patch.object(exporting.config, "need", side_effect=lambda name: name).start()
        self.addCleanup(patch.stopall)

    def export(self, **options):
        return exporting.export_movie("source.mp4", "output." + options.get("format", "mp4"), OPTIONS | options)

    def test_container_change_reuses_video_and_audio(self):
        result = self.export(format="mov")
        self.assertEqual(result["mode"], "copy")
        self.select.assert_not_called()
        cmd = self.run.call_args.args[0]
        self.assertEqual(cmd[cmd.index("-c:v") + 1], "copy")
        self.assertEqual(cmd[cmd.index("-c:a") + 1], "copy")

    def test_explicit_unchanged_resolution_and_fps_also_copy(self):
        self.assertEqual(self.export(width="1080", fps="60")["mode"], "copy")
        self.assertNotIn("-vf", self.run.call_args.args[0])

    def test_removing_audio_keeps_original_video(self):
        self.assertEqual(self.export(audio=False)["mode"], "copy")
        self.assertIn("-an", self.run.call_args.args[0])
        self.assertNotIn("-c:a", self.run.call_args.args[0])

    def test_changed_resolution_and_fps_use_hardware(self):
        result = self.export(width="720", fps="30")
        self.assertEqual(result["encoder"], "h264_nvenc")
        cmd = self.run.call_args.args[0]
        self.assertEqual(cmd[cmd.index("-vf") + 1], "scale=720:-2,fps=30")
        self.assertEqual(cmd[cmd.index("-c:a") + 1], "copy")

    def test_fractional_fps_is_not_mistaken_for_60(self):
        self.info.return_value = (VIDEO | {"avg_frame_rate": "60000/1001"}, AUDIO)
        self.assertEqual(self.export(fps="60")["mode"], "encode")

    def test_requested_bitrate_forces_encode(self):
        self.assertEqual(self.export(rate="8")["mode"], "encode")
        cmd = self.run.call_args.args[0]
        self.assertEqual(cmd[cmd.index("-b:v") + 1], "8M")

    def test_hardware_failure_falls_back_and_overwrites_partial_file(self):
        self.run.side_effect = [RuntimeError("device busy"), None]
        self.assertEqual(self.export(width="720")["encoder"], "libx264")
        fallback = self.run.call_args.args[0]
        self.assertIn("-y", fallback)
        self.assertEqual(fallback[fallback.index("-c:v") + 1], "libx264")

    def test_stop_never_restarts_on_cpu(self):
        self.run.side_effect = Stopped("stopped by you")
        with self.assertRaises(Stopped):
            self.export(width="720")
        self.assertEqual(self.run.call_count, 1)

    def test_cpu_failure_is_reported(self):
        self.select.return_value = "libx264"
        self.run.side_effect = RuntimeError("disk full")
        with self.assertRaisesRegex(RuntimeError, "disk full"):
            self.export(width="720")
        self.assertEqual(self.run.call_count, 1)

    def test_hevc_is_selected_and_tagged_for_playback(self):
        self.select.return_value = "hevc_nvenc"
        self.export(codec="hevc")
        self.select.assert_called_once_with("hevc")
        cmd = self.run.call_args.args[0]
        self.assertEqual(cmd[cmd.index("-tag:v") + 1], "hvc1")

    def test_missing_audio_is_optional_for_video_but_required_for_mp3(self):
        self.info.return_value = (VIDEO, {})
        self.export()
        self.assertIn("-an", self.run.call_args.args[0])
        with self.assertRaisesRegex(ValueError, "no audio"):
            self.export(format="mp3")

    def test_invalid_settings_fail_before_media_processing(self):
        for change in ({"width": "999"}, {"fps": "0"}, {"codec": "bogus"}, {"rate": "-1"}, {"format": "exe"}):
            with self.assertRaises(ValueError):
                self.export(**change)
        self.info.assert_not_called()
        self.run.assert_not_called()


class EncoderTests(unittest.TestCase):
    def setUp(self):
        encoding._select.cache_clear()
        self.addCleanup(encoding._select.cache_clear)

    def test_listed_but_unavailable_gpu_uses_cpu(self):
        with patch.object(encoding, "run", side_effect=[
            SimpleNamespace(stdout="h264_nvenc h264_qsv"), SimpleNamespace(returncode=1), SimpleNamespace(returncode=1)
        ]):
            self.assertEqual(encoding._select("ffmpeg", "h264"), "libx264")

    def test_working_encoder_is_cached(self):
        with patch.object(encoding, "run", side_effect=[
            SimpleNamespace(stdout="hevc_nvenc"), SimpleNamespace(returncode=0)
        ]) as run:
            self.assertEqual(encoding._select("ffmpeg", "hevc"), "hevc_nvenc")
            self.assertEqual(encoding._select("ffmpeg", "hevc"), "hevc_nvenc")
            self.assertEqual(run.call_count, 2)

    def test_probe_stop_is_not_treated_as_unsupported_hardware(self):
        with patch.object(encoding, "run", side_effect=[SimpleNamespace(stdout="h264_nvenc"), Stopped("stopped")]):
            with self.assertRaises(Stopped):
                encoding._select("ffmpeg", "h264")


if __name__ == "__main__":
    unittest.main()
