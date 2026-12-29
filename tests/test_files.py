"""Reading files, the command line, and the promise to change nothing."""
import ast
from pathlib import Path

import pytest

from twostreams.__main__ import main
from twostreams.config import Unreadable, read, read_streams, redact, source

ROOT = Path(__file__).parents[1]
CONFIG, STREAMS = str(ROOT / "examples/frigate.yml"), str(ROOT / "examples/streams.yml")


def test_command_line(capsys):
    assert main([CONFIG, "--streams", STREAMS]) == 1
    out = capsys.readouterr().out
    assert "decoded 92.2 -> 2.3 million pixels per second (estimate)" in out
    assert "Total for 3 of 3 cameras: 157.4 -> 9.4" in out


def test_a_clean_config_returns_zero(tmp_path, capsys):
    f = tmp_path / "ok.yml"
    f.write_text("cameras:\n  cam_a:\n    ffmpeg:\n      inputs:\n"
                 "        - {path: 'rtsp://192.0.2.11/main', roles: [record]}\n"
                 "        - {path: 'rtsp://192.0.2.11/sub', roles: [detect]}\n")
    assert main([str(f)]) == 0
    assert "ok" in capsys.readouterr().out


@pytest.mark.parametrize("text", ["", "- a\n- b\n", "cameras: [", "cameras:\n", "cameras: {cam_a: {enabled: false}}\n"])
def test_useless_files_give_a_message(tmp_path, capsys, text):
    f = tmp_path / "bad.yml"
    f.write_text(text)
    assert main([str(f)]) == 2
    assert capsys.readouterr().err


def test_a_name_that_is_not_in_the_config_is_mentioned(tmp_path, capsys):
    s = tmp_path / "s.yml"
    s.write_text("cam_z: {main: 1920x1080@25}\n")
    main([CONFIG, "--streams", str(s)])
    assert "cam_z is in" in capsys.readouterr().out


@pytest.mark.parametrize("entry", ["1920x1080", "0x0@25", "big", "1920x1080@0"])
def test_bad_stream_size(tmp_path, entry):
    s = tmp_path / "s.yml"
    s.write_text(f"cam_a: {{main: {entry}}}\n")
    with pytest.raises(Unreadable, match="cam_a.main"):
        read_streams(s)


@pytest.mark.parametrize("path, shown", [
    ("rtsp://u:secret@192.0.2.1/a", "rtsp://u:***@192.0.2.1/a"),
    ("rtsp://u:se@cr/et@192.0.2.1/a", "rtsp://u:***@192.0.2.1/a"),
    ("rtsp://u:{FRIGATE_CAM_PASSWORD}@192.0.2.1/a", "rtsp://u:{FRIGATE_CAM_PASSWORD}@192.0.2.1/a"),
    ("http://192.0.2.1/flv?user=u&password=secret&n=1", "http://192.0.2.1/flv?user=u&password=***&n=1"),
    ("rtsp://192.0.2.1:554/a", "rtsp://192.0.2.1:554/a"),
])
def test_passwords_are_hidden(path, shown):
    assert redact(path) == shown


def test_source_ignores_the_login():
    assert source("rtsp://a:b@192.0.2.1/m", {}) == source("rtsp://192.0.2.1/m", {})


def test_the_input_files_are_not_touched():
    before = [Path(p).read_bytes() for p in (CONFIG, STREAMS)]
    main([CONFIG, "--streams", STREAMS])
    assert [Path(p).read_bytes() for p in (CONFIG, STREAMS)] == before


def test_the_tool_imports_nothing_that_could_reach_a_server():
    allowed = {"argparse", "sys", "re", "dataclasses", "yaml", "", "config", "check"}
    for f in (ROOT / "twostreams").glob("*.py"):
        for node in ast.walk(ast.parse(f.read_text())):
            if isinstance(node, ast.Import):
                assert {n.name for n in node.names} <= allowed, f.name
            elif isinstance(node, ast.ImportFrom):
                assert (node.module or "") in allowed, f.name
