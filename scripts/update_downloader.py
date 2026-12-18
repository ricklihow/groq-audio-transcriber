"""Update only the portable yt-dlp, with official checksums and notices."""
import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'GroqAudio-Updater'}),timeout=120) as response:
        return response.read()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    release=json.loads(fetch('https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest'))
    assets={a['name']:a for a in release['assets']}
    sums=fetch(assets['SHA2-256SUMS']['browser_download_url']).decode()
    expected=next(line.split()[0] for line in sums.splitlines() if line.split()[-1].lstrip('*')=='yt-dlp.exe')
    package=ROOT/'dist/GroqAudio-v0.2-beta'
    binary=package/'bin/yt-dlp.exe'
    current=hashlib.sha256(binary.read_bytes()).hexdigest()
    print(json.dumps({'latest':release['tag_name'],'already_current':current==expected}),flush=True)
    if not args.apply or current==expected: return
    data=fetch(assets['yt-dlp.exe']['browser_download_url'])
    if hashlib.sha256(data).hexdigest()!=expected: raise RuntimeError('Official yt-dlp checksum mismatch')
    tag=release['tag_name']
    notices={name:fetch(f'https://raw.githubusercontent.com/yt-dlp/yt-dlp/{tag}/{name}') for name in ('LICENSE','THIRD_PARTY_LICENSES.txt')}
    temporary=binary.with_suffix('.exe.download')
    temporary.write_bytes(data)
    temporary.replace(binary)
    for name,content in notices.items():
        (package/'third-party'/('yt-dlp-'+name+'.txt')).write_bytes(content)
    manifest=package/'third-party/manifest.json'
    info=json.loads(manifest.read_text(encoding='utf-8'))
    old=info['yt-dlp']
    info.update({'yt-dlp':tag,'yt-dlp-source':f'https://github.com/yt-dlp/yt-dlp/tree/{tag}'})
    info['binaries']['yt-dlp.exe']=expected
    manifest.write_text(json.dumps(info,indent=2),encoding='utf-8')
    for path in (ROOT/'docs/SOURCE_LINKS.md',package/'third-party/SOURCE_LINKS.md'):
        if path.exists(): path.write_text(path.read_text(encoding='utf-8').replace(old,tag),encoding='utf-8')
    print('Updated portable yt-dlp; SHA-256 verified; user outputs untouched.')


if __name__=='__main__': main()
