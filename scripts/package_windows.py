"""ZIP only the portable application and notices, never caches or user data."""
import hashlib
import argparse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / 'dist/GroqAudio-v0.2-beta'


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--main-exe',default='GroqAudio.exe')
    args=parser.parse_args()
    main_exe=PACKAGE/args.main_exe
    if main_exe.resolve().parent != PACKAGE.resolve():
        raise RuntimeError('Main exe must be inside package folder')
    files = [main_exe, PACKAGE/'READ_ME.md', PACKAGE/'THIRD_PARTY.md']
    files += [PACKAGE/'bin'/(name+'.exe') for name in ('yt-dlp','ffmpeg','ffprobe','node')]
    files += sorted((PACKAGE/'third-party').glob('*'))
    if not all(p.is_file() for p in files) or len(files)<10:
        raise RuntimeError('Portable package incomplete')
    sums = PACKAGE/'SHA256SUMS.txt'
    hashes={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    sums.write_text(''.join(hashes[p]+'  '+p.relative_to(PACKAGE).as_posix()+'\n' for p in files),encoding='utf-8')
    def archive_name(path):
        return 'GroqAudio.exe' if path==main_exe else path.relative_to(PACKAGE).as_posix()
    archive = ROOT/'dist/GroqAudio-v0.2-beta-windows-x64.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as output:
        for path in files:
            output.write(path, Path(PACKAGE.name)/archive_name(path))
        output.writestr(PACKAGE.name+'/SHA256SUMS.txt',
            ''.join(hashes[p]+'  '+archive_name(p)+'\n' for p in files))
    with zipfile.ZipFile(archive) as check:
        if check.testzip() is not None:
            raise RuntimeError('ZIP verification failed')
        assert not any('/outputs/' in p or '/downloads/' in p for p in check.namelist())
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix('.zip.sha256').write_text(digest+'  '+archive.name+'\n',encoding='utf-8')
    print(f'ZIP verified: {archive.name}; {archive.stat().st_size} bytes; SHA256 {digest}')


if __name__=='__main__':
    main()
