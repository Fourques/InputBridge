# Contributing to InputBridge

[English setup](docs/Quickstart.md) · [中文安装](docs/Installation.md) · [Security](SECURITY.md)

A reproducible two-computer example is especially useful. In a [bug report](https://github.com/Fourques/InputBridge/issues/new), include the version, OS and desktop session at both ends, controller, screen positions, source and destination apps, and what happened on release. For a drop, note where each file ended up, whether the original remains, and whether the pointer returned. Use made-up device names and disposable files. Reports in English or Chinese are welcome.

## Run locally

Use Python 3.11 and run the following from a clean checkout on macOS or Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/smoke_two_nodes.py
.venv/bin/python -m inputbridge --preview local/preview.png
```

The tests use temporary profiles. The smoke test pairs two real processes over loopback. Record physical desktop tests separately. Native drag acceptance includes a return trip, a mixed batch with a name conflict, a large file, release and immediate pointer return.

## Where to work

| Area | Code |
| --- | --- |
| Desktop, tray and screen arrangement | [desktop](inputbridge/desktop.py), [workspace](inputbridge/input_settings.py), [canvas](inputbridge/layout_canvas.py) |
| Pairing, file and image clipboard | [service](inputbridge/service.py), [clipboard](inputbridge/clipboard.py), [cache](inputbridge/cache.py) |
| Drag gestures and per-file receipts | [routing](inputbridge/routes.py), [bridge](inputbridge/drag_bridge.py), [transfer](inputbridge/drag_transfer.py) |
| Native integration | [input core patches](native/engine/prepare.py), [macOS helper](native/drag/macos), [X11 source](inputbridge/drag_native.py) |
| Source archives | [packaging](docs/Packaging.md), [source manifest](packaging/build.py) |

Keep the original whenever delivery cannot be confirmed. Include a regression test for changed behavior. If you add public documentation or assets, include them in the source manifest and check the extracted package. Generate the three-screen illustration and sharing cards with `python scripts/site_art.py` (PySide6). Generate the drag-and-drop animation with `python scripts/render_demo.py` (PySide6 and ffmpeg).

Never attach a profile, invitation, device identity or real desktop capture with private information. Identify any third-party code and include its upstream version and applicable license.
