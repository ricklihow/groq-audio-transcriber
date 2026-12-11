# Third-party source locations

These independently executed components are not owned by Groq Audio. Their licenses and source-code rights are unaffected by the main project's No License status. The binaries are unmodified upstream builds; version and checksum information is in `manifest.json`.

| Component | Version | Upstream source / build information |
| --- | --- | --- |
| FFmpeg / FFprobe | Gyan full build 8.1.1 | [FFmpeg source tag](https://github.com/FFmpeg/FFmpeg/tree/n8.1.1), [source archive](https://ffmpeg.org/releases/ffmpeg-8.1.1.tar.xz), [binary vendor and external-library information](https://www.gyan.dev/ffmpeg/builds/), [vendor mirror](https://github.com/GyanD/codexffmpeg). See `FFmpeg-build-configuration.txt` for enabled libraries. |
| yt-dlp standalone | 2026.12.06 | [Source and build recipes](https://github.com/yt-dlp/yt-dlp/tree/2026.12.06), [source tarball](https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.06/yt-dlp.tar.gz). See `yt-dlp-THIRD_PARTY_LICENSES.txt.txt` for bundled components and their individual source locations. |
| Node.js | 24.22.1 | [Source](https://github.com/nodejs/node/tree/v24.22.1), [source archive](https://nodejs.org/dist/v24.22.1/node-v24.22.1.tar.xz). Third-party dependencies and notices are included in `node-LICENSE.txt`. |
| Python runtime | 3.10.11 | [Source](https://www.python.org/ftp/python/3.10.11/Python-3.10.11.tar.xz), license in `Python-LICENSE.txt`. |
| Tcl / Tk | 8.6.12 | [Tcl source](https://github.com/tcltk/tcl/tree/core-8-6-12), [Tk source](https://github.com/tcltk/tk/tree/core-8-6-12), license files included here. |
| PyInstaller | 6.22.3 | [Source/build instructions](https://github.com/pyinstaller/pyinstaller/tree/v6.22.3). See `PyInstaller-COPYING.txt`, including the bootloader exception. |

This is a prerelease testing bundle, not a certification of commercial distribution readiness. Upstream notices describe additional dependencies; consult their licenses and the binary vendors' corresponding build/source materials before repackaging or commercial redistribution.
