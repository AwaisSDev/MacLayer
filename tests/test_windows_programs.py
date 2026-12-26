"""The programs of Windows' Start menu as stand-ins in /Applications."""

import json
import os
import plistlib
import types

import pytest

from maclayer.macrun import applications, windows_programs


@pytest.fixture
def menu(tmp_path, monkeypatch):
    listed = [["Notepad", r"C:\Windows\notepad.exe"], ["Paint: 3D/2", r"shell:AppsFolder\Paint_8wekyb!App"], ["Uninstall Foo", r"C:\foo.lnk"],
              ["Foo Manual", r"C:\foo\manual.pdf"], ["Read me", "x"], ["Foo Online", "https://example.org/"], ["Notepad", "second"]]
    (tmp_path / "menu.json").write_text(json.dumps(listed))
    monkeypatch.setenv("MACLAYER_CACHE", str(tmp_path / "cache"))
    monkeypatch.setenv("MACLAYER_WINDOWS_APPS", str(tmp_path / "menu.json"))
    monkeypatch.setenv("MACLAYER_NO_OPEN", "1")
    monkeypatch.setattr(windows_programs, "_known", {})
    monkeypatch.setattr(applications, "_known", {})
    return tmp_path


def test_stand_ins(menu, capsys):
    """Programs only, each once, under a name that a file can have; opening one starts what Windows has for it."""
    apps = windows_programs.stand_ins()
    assert sorted(apps) == ["Notepad.app", "Paint- 3D-2.app"]
    info = plistlib.loads(open(os.path.join(apps["Paint- 3D-2.app"], "Contents", "Info.plist"), "rb").read())
    assert (info["CFBundleDisplayName"], info["CFBundleIdentifier"]) == ("Paint: 3D/2", "windows.paint-3d-2")
    assert applications.launch(apps["Notepad.app"]) and applications.launch(apps["Paint- 3D-2.app"])
    said = capsys.readouterr().err.splitlines()
    assert said[1] == r"[appkit] start shell:AppsFolder\Paint_8wekyb!App" and said[0] == r"[appkit] start C:\Windows\notepad.exe"


@pytest.mark.skipif(os.path.isdir(applications.FOLDER), reason="a Mac has /Applications")
def test_stand_ins_are_applications(menu, monkeypatch):
    from maclayer.macrun import libsystem

    monkeypatch.setattr(libsystem, "GUEST_ALIASES", [])
    m = types.SimpleNamespace(path_map={}, map_path=applications.host_path)
    assert applications.names(m) == ["Notepad.app", "Paint- 3D-2.app"]
    assert applications.with_identifier(m, "windows.notepad") == "/Applications/Notepad.app"
    assert applications.app_of(m, "/Applications/Notepad.app") == windows_programs.stand_ins()["Notepad.app"]
    monkeypatch.setenv("MACLAYER_WINDOWS_APPS", "0")
    assert applications.names(m) == []


@pytest.mark.skipif(os.name != "nt", reason="needs Windows")
def test_the_start_menu(capsys):
    """What Windows itself says is there, with the icons it shows."""
    found = windows_programs._apps_folder()
    with capsys.disabled():
        print("\nStart menu:", len(found), found[:12])
    assert len(found) > 5 and all(name and starts for name, starts in found)
    pictures = [windows_programs.picture(starts, 64) for _name, starts in found[:12]]
    good = [p for p in pictures if p is not None]
    assert len(good) > len(pictures) // 2
    assert all(p[:2] == (64, 64) and len(p[2]) == 64 * 64 * 4 and any(p[2][3::4]) for p in good)
    assert windows_programs._start_menu()
