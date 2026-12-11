"""Prepare portable tools and record upstream versions, licenses and checksums."""
import hashlib
import json
import shutil
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / 'dist/GroqAudio-v0.2-beta'
BIN = PACKAGE / 'bin'
NOTICES = PACKAGE / 'third-party'


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent':'GroqAudio-local-build'}), timeout=120) as response:
        return response.read()


def main():
    BIN.mkdir(parents=True, exist_ok=True)
    NOTICES.mkdir(parents=True, exist_ok=True)
    release = json.loads(fetch('https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest'))
    assets = {a['name']:a for a in release['assets']}
    binary = fetch(assets['yt-dlp.exe']['browser_download_url'])
    checksums = fetch(assets['SHA2-256SUMS']['browser_download_url']).decode()
    expected = next(line.split()[0] for line in checksums.splitlines() if line.split()[-1].lstrip('*')=='yt-dlp.exe')
    if hashlib.sha256(binary).hexdigest() != expected:
        raise RuntimeError('yt-dlp checksum mismatch')
    (BIN/'yt-dlp.exe').write_bytes(binary)
    tag = release['tag_name']
    for filename in ('LICENSE','THIRD_PARTY_LICENSES.txt'):
        (NOTICES/('yt-dlp-'+filename+'.txt')).write_bytes(fetch(f'https://raw.githubusercontent.com/yt-dlp/yt-dlp/{tag}/{filename}'))
    for name in ('ffmpeg','ffprobe','node'):
        source = shutil.which(name)
        if not source:
            raise RuntimeError('Build machine missing '+name)
        shutil.copy2(source, BIN/(name+'.exe'))
    (NOTICES/'node-LICENSE.txt').write_bytes(fetch('https://raw.githubusercontent.com/nodejs/node/v24.22.1/LICENSE'))
    (NOTICES/'GPL-3.0.txt').write_bytes(fetch('https://raw.githubusercontent.com/FFmpeg/FFmpeg/n8.1.1/COPYING.GPLv3'))
    manifest = {'purpose':'Private GitHub prerelease testing; third-party licenses apply',
                'yt-dlp':tag,'yt-dlp-source':f'https://github.com/yt-dlp/yt-dlp/tree/{tag}',
                'ffmpeg-source':'https://github.com/FFmpeg/FFmpeg/tree/n8.1.1',
                'ffmpeg-build':'https://www.gyan.dev/ffmpeg/builds/',
                'node-source':'https://github.com/nodejs/node/tree/v24.22.1',
                'binaries':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in BIN.glob('*.exe')}}
    (NOTICES/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print('Prepared portable binaries; yt-dlp '+tag)


if __name__=='__main__':
    main()
