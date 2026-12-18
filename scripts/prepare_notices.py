import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path
from prepare_text_notices import main as prepare_text_notices

root=Path(__file__).resolve().parent.parent
prepare_text_notices()
package=root/'dist/GroqAudio-v0.2-beta'
notices=package/'third-party'
python_root=Path(sys.base_prefix)
shutil.copy2(python_root/'LICENSE.txt',notices/'Python-LICENSE.txt')
shutil.copy2(python_root/'tcl/tk8.6/license.terms',notices/'Tk-license.terms.txt')
for name,url in {
    'Tcl-license.terms.txt':'https://raw.githubusercontent.com/tcltk/tcl/core-8-6-12/license.terms',
    'PyInstaller-COPYING.txt':'https://raw.githubusercontent.com/pyinstaller/pyinstaller/v6.22.3/COPYING.txt',
}.items():
    with urllib.request.urlopen(url,timeout=60) as response:
        (notices/name).write_bytes(response.read())
build_info=subprocess.check_output([str(package/'bin/ffmpeg.exe'),'-buildconf'],stderr=subprocess.STDOUT)
(notices/'FFmpeg-build-configuration.txt').write_bytes(build_info)
manifest=json.loads((notices/'manifest.json').read_text(encoding='utf-8'))
manifest['purpose']='Private GitHub prerelease testing; third-party licenses apply'
(notices/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
shutil.copy2(root/'THIRD_PARTY.md',package/'THIRD_PARTY.md')
shutil.copy2(root/'V02_LOCAL_TEST.md',package/'READ_ME.md')
shutil.copy2(root/'docs/SOURCE_LINKS.md',notices/'SOURCE_LINKS.md')
print('Release notices and runtime licenses prepared; no API credentials used.')
