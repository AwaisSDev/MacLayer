# Contributing to MacLayer

Thank you for helping! You do not need a Mac, and you do not need to know macOS well. If this is your first contribution to any project,
you are welcome here, too: ask when something is unclear, in an issue or in your pull request.

## Ways to help

| | What | You need |
|---|---|---|
| 1 | **Try a Mac app on Windows** and [tell us how it went](https://github.com/AwaisSDev/MacLayer/issues/new?template=app_report.yml). "It works" is useful, too | a Windows PC |
| 2 | **Improve the documentation**: say what confused you, or fix it | a browser |
| 3 | **Add something small that is missing** (see below) | Python |
| 4 | **Fix a bug** from the [issues](https://github.com/AwaisSDev/MacLayer/issues) | Python |

For something big, please open an issue first, so that nobody works for nothing.

Some things that are missing and make a good start, because each stands on its own:

- `NSLengthFormatter`, `NSMassFormatter` and `NSEnergyFormatter`: numbers with units as text (`maclayer/macrun/foundation_units.py` has much of
  what they need).
- `NSDataAsset`: data out of an app's asset catalog (`assets_car.py` reads the catalogs).
- `NSItemProvider`, and `NSFilePromiseProvider` for dragging files that do not exist yet (harder).
- [What does not work yet](README.md#what-does-not-work-yet) in the README has bigger ones.

## Your first change, step by step

1. **Fork** the repository (the button at the top right on GitHub), then get your copy and make a branch:

   ```bash
   git clone https://github.com/YOUR-NAME/MacLayer
   cd MacLayer
   git checkout -b my-change
   ```

2. **Set it up** (Python 3.9 or newer):

   ```bash
   python -m venv .venv
   .venv\Scripts\activate            # Windows
   source .venv/bin/activate         # Linux, macOS
   pip install -e ".[dev,run]" pefile pytest-xdist
   maclayer run brew:figlet Hello    # does it work?
   ```

3. **Change something**, and add a test for it.

4. **Run the tests.** They take a few minutes, and need no Mac:

   ```bash
   pytest -n auto                          # all of them
   pytest tests/test_macrun.py -k gui      # only some: those with "gui" in their name
   ```

   Some are skipped when a program they need is not installed. That is fine: GitHub runs them for your pull request.

5. **Send it:**

   ```bash
   git add -A
   git commit -m "Say what changed"
   git push -u origin my-change
   ```

   GitHub then shows a button to open a **pull request**. The tests run there on Windows and Linux; for a first contribution, a maintainer has
   to start them. If one fails and you do not see why, just ask. You can push more commits to the same branch at any time.

A pull request does not have to be perfect. A small one that does one thing is easier to look at than a large one.

## How it fits together

`maclayer run` (`maclayer/macrun/`) is most of the project. The program's own machine code runs in an emulator, and its calls into macOS end
in Python functions. `maclayer convert` and `maclayer port` are separate, and much smaller.

```text
maclayer/
  macrun/                 maclayer run and maclayer wrap: macOS programs as they are
    loader.py, runtime.py   Mach-O files, the emulator, calls from and to the program
    libsystem.py, posix*.py C functions of macOS
    objc.py                 the Objective-C runtime
    foundation*.py          Foundation            appkit*.py    AppKit (windows, buttons, text...)
    core*.py, metal*.py     the other frameworks  swift*.py     Swift and SwiftUI
    gui/win32.py            real windows          gui/image.py  windows drawn into pictures, for tests
  converters/             maclayer convert: one module per framework; core.py, bundle.py, asar.py, npm.py, pe.py... serve it
  swiftport/              maclayer port
  launcher/               C source of the small .exe files (build: make -C maclayer/launcher)
tests/
  test_*.py               the tests
  data/macrun/            macOS test programs, as source and compiled
  real_apps.py            opens well-known Mac apps on a real Windows desktop (runs on GitHub after a merge)
```

## Adding something an app misses

When an app asks for something that is not there, MacLayer says so:

```text
[maclayer] missing: getpagesize()
```

A C function is a Python function with `@libc`. `L.arg(0)` is its first argument, `L.ret` gives the answer:

```python
@libc("getpagesize")
def _getpagesize(L):
    L.ret(L.m.PAGE)
```

A method of an Objective-C class has `@method`. `R.x(2)` is its first argument (0 and 1 are the object and the method's name):

```python
@method("NSString", "hasPrefix:")
def _string_prefix(R, obj, sel):
    R.ret(1 if py_str(R, obj).startswith(py_str(R, R.x(2))) else 0)
```

Apple's [documentation](https://developer.apple.com/documentation) says what a function has to do. Please:

- Make it do what it does on a Mac, for every program. Nothing that asks which app is running.
- If it cannot work on Windows, give the answer a Mac gives when the thing is not there (no camera, no such file).
- Test it. Plain Python code is easiest to test directly, as `tests/test_regexes.py` does. What a program sees is tested with a small macOS
  program from `tests/data/macrun/`, such as `foundation/oddstest.m`.

After changing one of those programs, compile it with `sh tests/data/macrun/build.sh` (those with windows: `gui/build.sh`). That needs Linux
(or WSL) with `clang-18` and `lld-18`, no Mac. If you cannot, say so in the pull request, and someone will do it.

To look at an app without a screen, or to use it by a script, or to see what it calls: [docs/SETTINGS.md](docs/SETTINGS.md).

## Supporting another framework in `maclayer convert`

1. Create `maclayer/converters/<name>.py` with a `Converter` subclass.
   - `detect(bundle)` returns a `Detection` or `None`. Keep it cheap: check files and plists
     first, and pass `max_bytes` to `scan_strings` when scanning binaries.
   - Set `support` to `FULL`, `PARTIAL` or `NONE`, and explain caveats in `notes`.
   - `convert(bundle, det, ctx)` writes the Windows app into `ctx.out_dir` and returns a
     `ConvertResult`. Use `download()` (with a checksum when one is published),
     `pe.edit_executable()` for branding and `make_launcher()` when the runtime needs a
     command line.
2. Register it in `maclayer/converters/__init__.py`. Order matters: specific detectors go first.
3. Add a fixture builder to `tests/fixtures.py`, detection tests to `tests/test_detection.py`
   and an end-to-end test to `tests/test_e2e.py` that **runs** the converted app and checks its
   output.
4. Add it to the tables in `README.md` and `maclayer/cli.py` (`FRAMEWORK_TABLE`).

These tests are not part of a plain `pytest`. `pytest --e2e` downloads the runtimes and runs the converted programs, on Windows as they are, on
Linux with Wine (`wine64`, and `xvfb-run` for those with windows).

## Rules

- **Never change an app** to make it work. MacLayer runs software as its makers published it.
- **Only code that may be here.** MacLayer has the MIT licence, and what you contribute gets it, too. Code under MIT, BSD, ISC or Apache 2.0 may be
  used if its notice goes into `maclayer/macrun/NOTICES.md`. Code under GPL, LGPL or Apple's APSL may not be copied, nor may anything out of
  macOS or its SDK: no files, no headers, no decompiled code. Public documentation, and trying things out, are fine.
- **No paid or private apps** in issues or pull requests: name the app and its version, and where to get it.
- `maclayer convert` and `analyze` work without other Python packages, and never run code of the app they look at.
- Verify what is downloaded, and prefer official sources.
- Be honest: if something does not work, MacLayer says so.
- Be kind: see the [code of conduct](CODE_OF_CONDUCT.md). Security problems: see [SECURITY.md](SECURITY.md).
