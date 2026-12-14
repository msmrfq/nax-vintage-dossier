#!/usr/bin/env python3
"""
Tests for Mux Duration Contract and Validation
"""

import os
import sys
import json
import tempfile
import unittest
from unittest.mock import patch, MagicMock, call
from pathlib import Path
from fractions import Fraction

# Dynamic project root: tests/ lives directly under the repository root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from system.rendering.mux_utils import (
    validate_video_input,
    validate_audio_input,
    validate_duration_contract,
    validate_mux_inputs,
    get_media_info,
    get_media_duration,
    get_video_stream_info,
    get_audio_stream_info,
    parse_fps,
    get_video_duration_frames,
    get_audio_duration_samples,
    validate_duration_contract,
    validate_mux_inputs,
    DEFAULT_FRAME_TOLERANCE,
    run_cmd,
    MuxValidationError,
    MuxContractError,
)


class TestMuxValidation(unittest.TestCase):
    """Test mux validation functions."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.addCleanup(lambda: os.system(f'rmdir /s /q "{self.temp_dir}"') if os.name == 'nt' else f'rm -rf "{self.temp_dir}"')

    def create_mock_video(self, duration=10.0, width=1920, height=1080, fps="30/1"):
        """Create a mock video file info dict."""
        return {
            "streams": [
                {
                    "codec_type": "video",
                    "width": width,
                    "height": height,
                    "r_frame_rate": fps,
                    "duration": str(duration),
                    "codec_name": "h264"
                },
                {
                    "codec_type": "audio",
                    "sample_rate": "48000",
                    "duration": str(duration),
                    "codec_name": "aac"
                }
            ],
            "format": {
                "duration": str(duration),
                "size": "1000000"
            }
        }

    def create_mock_audio(self, duration=10.0, sample_rate=48000):
        """Create a mock audio file info dict."""
        return {
            "streams": [
                {
                    "codec_type": "audio",
                    "sample_rate": str(sample_rate),
                    "duration": str(duration),
                    "codec_name": "aac",
                    "channels": 2
                }
            ],
            "format": {
                "duration": str(duration),
                "size": "100000"
            }
        }

    def test_parse_fps(self):
        """Test FPS parsing."""
        self.assertEqual(parse_fps("30/1"), Fraction(30, 1))
        self.assertEqual(parse_fps("30000/1001"), Fraction(30000, 1001))
        self.assertEqual(parse_fps("24/1"), Fraction(24, 1))
        self.assertEqual(parse_fps("25/1"), Fraction(25, 1))

    def test_parse_fps_invalid(self):
        """Test invalid FPS strings."""
        self.assertEqual(parse_fps("invalid"), Fraction(30, 1))  # fallback
        self.assertEqual(parse_fps("30/0"), Fraction(30, 1))  # division by zero fallback

    def test_get_video_stream_info(self):
        """Test video stream extraction."""
        info = {
            "streams": [
                {"codec_type": "audio", "codec_name": "aac"},
                {"codec_type": "video", "width": 1920, "height": 1080, "r_frame_rate": "30/1", "duration": "10.0"}
            ]
        }
        stream = get_video_stream_info(info)
        self.assertIsNotNone(stream)
        self.assertEqual(stream["width"], 1920)
        self.assertEqual(stream["height"], 1080)
        self.assertEqual(stream["r_frame_rate"], "30/1")

    def test_get_video_stream_info_none(self):
        """Test no video stream."""
        info = {"streams": [{"codec_type": "audio"}]}
        self.assertIsNone(get_video_stream_info({}))
        self.assertIsNone(get_video_stream_info({"streams": []}))

    def test_get_audio_stream_info(self):
        """Test audio stream extraction."""
        info = {
            "streams": [
                {"codec_type": "video"},
                {"codec_type": "audio", "sample_rate": "48000", "duration": "10.0"}
            ]
        }
        stream = get_audio_stream_info(info)
        self.assertIsNotNone(stream)
        self.assertEqual(stream["sample_rate"], "48000")

    def test_parse_fps_edge_cases(self):
        """Test FPS parsing edge cases."""
        # Valid fractions
        self.assertEqual(parse_fps("30000/1001"), Fraction(30000, 1001))
        self.assertEqual(parse_fps("24000/1001"), Fraction(24000, 1001))
        self.assertEqual(parse_fps("60/1"), Fraction(60, 1))
        
        # Edge cases
        self.assertEqual(parse_fps(""), Fraction(30, 1))  # empty string
        self.assertEqual(parse_fps("not_a_number"), Fraction(30, 1))

    def test_get_video_duration_frames(self):
        """Test video frame count calculation."""
        # With stream duration
        info = {
            "streams": [
                {"codec_type": "video", "r_frame_rate": "30/1", "duration": "10.0"}
            ],
            "format": {"duration": "10.0"}
        }
        frames = get_video_duration_frames(info)
        self.assertEqual(frames, 300)  # 10s * 30fps = 300 frames

        # With format duration only
        info2 = {
            "streams": [{"codec_type": "video", "r_frame_rate": "30/1"}],
            "format": {"duration": "5.0"}
        }
        frames2 = get_video_duration_frames(info2)
        self.assertEqual(frames2, 150)  # 5s * 30fps = 150 frames

    def test_get_video_duration_frames_fallback(self):
        """Test fallback when stream duration missing."""
        info = {
            "streams": [{"codec_type": "video", "r_frame_rate": "30/1"}],
            "format": {"duration": "5.5"}
        }
        frames = get_video_duration_frames({"streams": [{"codec_type": "video", "r_frame_rate": "30/1"}], "format": {"duration": "5.5"}})
        self.assertEqual(frames, 165)  # 5.5s * 30fps = 165 frames

    def test_get_audio_duration_samples(self):
        """Test audio sample count calculation."""
        info = {
            "streams": [
                {"codec_type": "audio", "sample_rate": "48000", "duration": "10.0"}
            ]
        }
        samples = get_audio_duration_samples(info)
        self.assertEqual(samples, 480000)  # 10s * 48000 = 480000 samples

    def test_get_audio_duration_samples_no_stream(self):
        """Test audio samples with no audio stream."""
        self.assertIsNone(get_audio_duration_samples({"streams": [{"codec_type": "video"}]}))
        self.assertIsNone(get_audio_duration_samples({}))

    def test_parse_fps_fraction(self):
        """Test FPS fraction parsing."""
        self.assertEqual(parse_fps("30/1"), Fraction(30, 1))
        self.assertEqual(parse_fps("30000/1001"), Fraction(30000, 1001))
        self.assertEqual(parse_fps("24000/1001"), Fraction(24000, 1001))

    @patch('system.rendering.mux_utils.run_cmd')
    def test_get_media_info(self, mock_run_cmd):
        """Test get_media_info with mocked ffprobe."""
        mock_result = {
            "streams": [
                {"codec_type": "video", "width": 1920, "height": 1080, "r_frame_rate": "30/1", "duration": "10.0"}
            ],
            "format": {"duration": "10.0", "size": "1000000"}
        }
        mock_run_cmd.return_value = (0, json.dumps({"streams": [{"codec_type": "video", "width": 1920, "height": 1080, "r_frame_rate": "30/1", "duration": "10.0"}], "format": {"duration": "10.0", "size": "1000000"}}), "")
        
        info = get_media_info("test.mp4")
        self.assertIsNotNone(info)
        self.assertEqual(info["streams"][0]["width"], 1920)
        self.assertEqual(info["format"]["duration"], "10.0")

    @patch('system.rendering.mux_utils.run_cmd')
    def test_get_media_duration(self, mock_run_cmd):
        """Test get_media_duration."""
        mock_run_cmd.return_value = (0, json.dumps({"format": {"duration": "10.5"}}), "")
        dur = get_media_duration("test.mp4")
        self.assertEqual(dur, 10.5)
        
        mock_run_cmd.return_value = (1, "", "error")
        dur = get_media_duration("bad.mp4")
        self.assertIsNone(dur)

    def test_validate_video_input_valid(self):
        """Test valid video input."""
        info = {
            "streams": [
                {"codec_type": "video", "width": 1920, "height": 1080, "r_frame_rate": "30/1", "duration": "10.0"}
            ],
            "format": {"duration": "10.0"}
        }
        with patch('system.rendering.mux_utils.get_media_info', return_value=info):
            with patch('system.rendering.mux_utils.os.path.exists', return_value=True):
                with patch('system.rendering.mux_utils.os.path.getsize', return_value=1000):
                    valid, msg, info = validate_video_input("test.mp4")
                    self.assertTrue(valid)
                    self.assertEqual(msg, "OK")

    def test_validate_video_input_missing_file(self):
        """Test missing video file."""
        with patch('system.rendering.mux_utils.os.path.exists', return_value=False):
            valid, msg, info = validate_video_input("missing.mp4")
            self.assertFalse(valid)
            self.assertIn("not found", msg)

    def test_validate_video_input_empty(self):
        """Test empty video file."""
        with patch('system.rendering.mux_utils.os.path.exists', return_value=True):
            with patch('system.rendering.mux_utils.os.path.getsize', return_value=0):
                valid, msg, info = validate_video_input("empty.mp4")
                self.assertFalse(valid)
                self.assertIn("empty", msg)

    def test_validate_video_input_no_video_stream(self):
        """Test video with no video stream."""
        info = {"streams": [{"codec_type": "audio"}]}
        with patch('system.rendering.mux_utils.get_media_info', return_value=info):
            with patch('system.rendering.mux_utils.os.path.exists', return_value=True):
                with patch('system.rendering.mux_utils.os.path.getsize', return_value=1000):
                    valid, msg, info = validate_video_input("novideo.mp4")
                    self.assertFalse(valid)
                    self.assertIn("No video stream", msg)

    def test_validate_video_input_invalid_resolution(self):
        """Test invalid resolution."""
        info = {
            "streams": [{"codec_type": "video", "width": 0, "height": 1080, "r_frame_rate": "30/1", "duration": "10.0"}],
            "format": {"duration": "10.0"}
        }
        with patch('system.rendering.mux_utils.get_media_info', return_value=info):
            with patch('system.rendering.mux_utils.os.path.exists', return_value=True):
                with patch('system.rendering.mux_utils.os.path.getsize', return_value=1000):
                    valid, msg, info = validate_video_input("badres.mp4")
                    self.assertFalse(valid)
                    self.assertIn("resolution", msg.lower())

    def test_validate_video_input_invalid_fps(self):
        """Test invalid FPS."""
        info = {
            "streams": [{"codec_type": "video", "width": 1920, "height": 1080, "r_frame_rate": "0/1", "duration": "10.0"}],
            "format": {"duration": "10.0"}
        }
        with patch('system.rendering.mux_utils.get_media_info', return_value=info):
            with patch('system.rendering.mux_utils.os.path.exists', return_value=True):
                with patch('system.rendering.mux_utils.os.path.getsize', return_value=1000):
                    valid, msg, info = validate_video_input("badfps.mp4")
                    self.assertFalse(valid)
                    self.assertIn("fps", msg.lower())

    def test_validate_audio_input_valid(self):
        """Test valid audio input."""
        info = {
            "streams": [{"codec_type": "audio", "sample_rate": "48000", "duration": "10.0", "codec_name": "aac", "channels": 2}],
            "format": {"duration": "10.0"}
        }
        with patch('system.rendering.mux_utils.get_media_info', return_value=info):
            with patch('system.rendering.mux_utils.os.path.exists', return_value=True):
                with patch('system.rendering.mux_utils.os.path.getsize', return_value=1000):
                    valid, msg, info = validate_audio_input("good.wav")
                    self.assertTrue(valid)
                    self.assertEqual(msg, "OK")

    def test_validate_audio_input_missing(self):
        """Test missing audio file."""
        with patch('system.rendering.mux_utils.os.path.exists', return_value=False):
            valid, msg, info = validate_audio_input("missing.wav")
            self.assertFalse(valid)
            self.assertIn("not found", msg)

    def test_validate_audio_input_empty(self):
        """Test empty audio file."""
        with patch('system.rendering.mux_utils.os.path.exists', return_value=True):
            with patch('system.rendering.mux_utils.os.path.getsize', return_value=0):
                valid, msg, info = validate_audio_input("empty.wav")
                self.assertFalse(valid)
                self.assertIn("empty", msg)

    def test_validate_audio_input_no_stream(self):
        """Test audio with no audio stream."""
        info = {"streams": [{"codec_type": "video"}]}
        with patch('system.rendering.mux_utils.get_media_info', return_value=info):
            with patch('system.rendering.mux_utils.os.path.exists', return_value=True):
                with patch('system.rendering.mux_utils.os.path.getsize', return_value=1000):
                    valid, msg, info = validate_audio_input("noaudio.wav")
                    self.assertFalse(valid)
                    self.assertIn("audio stream", msg.lower())

    def test_validate_audio_input_invalid_sample_rate(self):
        """Test invalid sample rate."""
        info = {
            "streams": [{"codec_type": "audio", "sample_rate": "0", "duration": "10.0"}],
            "format": {"duration": "10.0"}
        }
        with patch('system.rendering.mux_utils.get_media_info', return_value=info):
            with patch('system.rendering.mux_utils.os.path.exists', return_value=True):
                with patch('system.rendering.mux_utils.os.path.getsize', return_value=1000):
                    valid, msg, info = validate_audio_input("badsr.wav")
                    self.assertFalse(valid)
                    self.assertIn("sample rate", msg.lower())

    def test_validate_duration_contract_match(self):
        """Test matching durations pass."""
        video_info = {
            "streams": [{"codec_type": "video", "r_frame_rate": "30/1", "duration": "10.0"}],
            "format": {"duration": "10.0"}
        }
        audio_info = {
            "streams": [{"codec_type": "audio", "sample_rate": "48000", "duration": "10.0"}],
            "format": {"duration": "10.0"}
        }
        valid, msg, details = validate_duration_contract(
            video_info, audio_info, Fraction(30, 1), 48000, Fraction(1, 30)
        )
        self.assertTrue(valid)
        self.assertEqual(msg, "OK")
        self.assertIn("video_frames", details)
        self.assertIn("audio_samples", details)

    def test_validate_duration_contract_mismatch_beyond_tolerance(self):
        """Test duration mismatch beyond tolerance."""
        video_info = {
            "streams": [{"codec_type": "video", "r_frame_rate": "30/1", "duration": "10.0"}],
            "format": {"duration": "10.0"}
        }
        audio_info = {
            "streams": [{"codec_type": "audio", "sample_rate": "48000", "duration": "11.0"}],  # 1 second longer
            "format": {"duration": "11.0"}
        }
        valid, msg, details = validate_duration_contract(
            video_info, audio_info, Fraction(30, 1), 48000, Fraction(1, 30)
        )
        self.assertFalse(valid)
        self.assertIn("mismatch", msg.lower())

    def test_validate_duration_contract_video_longer(self):
        """Test video longer than audio."""
        video_info = {
            "streams": [{"codec_type": "video", "r_frame_rate": "30/1", "duration": "11.0"}],
            "format": {"duration": "11.0"}
        }
        audio_info = {
            "streams": [{"codec_type": "audio", "sample_rate": "48000", "duration": "10.0"}],
            "format": {"duration": "10.0"}
        }
        valid, msg, details = validate_duration_contract(
            video_info, audio_info, Fraction(30, 1), 48000, Fraction(1, 30)
        )
        self.assertFalse(valid)
        self.assertIn("mismatch", msg.lower())

    def test_validate_duration_contract_audio_longer(self):
        """Test audio longer than video."""
        video_info = {
            "streams": [{"codec_type": "video", "r_frame_rate": "30/1", "duration": "10.0"}],
            "format": {"duration": "10.0"}
        }
        audio_info = {
            "streams": [{"codec_type": "audio", "sample_rate": "48000", "duration": "11.0"}],
            "format": {"duration": "11.0"}
        }
        valid, msg, details = validate_duration_contract(
            video_info, audio_info, Fraction(30, 1), 48000, Fraction(1, 30)
        )
        self.assertFalse(valid)
        self.assertIn("mismatch", msg.lower())

    def test_validate_duration_contract_no_video_frames(self):
        """Test when video frames can't be determined."""
        video_info = {
            "streams": [{"codec_type": "video", "r_frame_rate": "30/1"}],  # no duration
            "format": {}
        }
        audio_info = {
            "streams": [{"codec_type": "audio", "sample_rate": "48000", "duration": "10.0"}],
            "format": {"duration": "10.0"}
        }
        valid, msg, details = validate_duration_contract(
            video_info, audio_info, Fraction(30, 1), 48000, Fraction(1, 30)
        )
        self.assertFalse(valid)
        self.assertIn("duration mismatch", msg.lower())

    def test_validate_duration_contract_no_audio_samples(self):
        """Test when audio samples can't be determined."""
        video_info = {
            "streams": [{"codec_type": "video", "r_frame_rate": "30/1", "duration": "10.0"}],
            "format": {"duration": "10.0"}
        }
        audio_info = {
            "streams": [{"codec_type": "audio", "sample_rate": "48000"}],  # no duration
            "format": {}
        }
        valid, msg, details = validate_duration_contract(
            video_info, audio_info, Fraction(30, 1), 48000, Fraction(1, 30)
        )
        self.assertFalse(valid)
        self.assertIn("audio sample", msg.lower())

    def test_validate_mux_inputs_valid(self):
        """Test valid mux inputs."""
        with patch('system.rendering.mux_utils.validate_video_input') as mock_v:
            with patch('system.rendering.mux_utils.validate_audio_input') as mock_a:
                with patch('system.rendering.mux_utils.validate_duration_contract') as mock_d:
                    mock_v.return_value = (True, "OK", {})
                    mock_a.return_value = (True, "OK", {})
                    mock_d.return_value = (True, "OK", {})
                    
                    valid, msg, details = validate_mux_inputs("video.mp4", "audio.wav")
                    self.assertTrue(valid)
                    self.assertEqual(msg, "OK")

    def test_validate_mux_inputs_invalid_video(self):
        """Test invalid video rejects."""
        with patch('system.rendering.mux_utils.validate_video_input', return_value=(False, "bad video", {})):
            valid, msg, details = validate_mux_inputs("bad.mp4", "audio.wav")
            self.assertFalse(valid)
            self.assertIn("Video validation failed", msg)

    def test_validate_mux_inputs_invalid_audio(self):
        """Test invalid audio rejects."""
        with patch('system.rendering.mux_utils.validate_video_input', return_value=(True, "OK", {})):
            with patch('system.rendering.mux_utils.validate_audio_input', return_value=(False, "bad audio", {})):
                valid, msg, details = validate_mux_inputs("video.mp4", "bad.wav")
                self.assertFalse(valid)
                self.assertIn("Audio validation failed", msg)

    def test_validate_mux_inputs_duration_mismatch(self):
        """Test duration mismatch rejects."""
        with patch('system.rendering.mux_utils.validate_video_input', return_value=(True, "OK", {})):
            with patch('system.rendering.mux_utils.validate_audio_input', return_value=(True, "OK", {})):
                with patch('system.rendering.mux_utils.validate_duration_contract', return_value=(False, "mismatch", {})):
                    valid, msg, details = validate_mux_inputs("video.mp4", "audio.wav")
                    self.assertFalse(valid)
                    self.assertIn("Duration contract violated", msg)


if __name__ == "__main__":
    unittest.main()