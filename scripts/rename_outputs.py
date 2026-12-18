"""Rename legacy YouTube results; dry-run unless --apply is supplied."""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from output_names import titled_output, rename_output, playlist_folder, safe_title


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--base',required=True,type=Path)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    root=(args.base/'outputs').resolve()
    sources={}
    for folder in root.iterdir():
        source=folder/'source.json'
        if folder.is_dir() and not folder.is_symlink() and source.is_file():
            info=json.loads(source.read_text(encoding='utf-8'))
            if info.get('id') and info.get('title'): sources[info['id']]=info['title']
    pattern=re.compile(r'YouTube-([A-Za-z0-9_-]{11})-[a-f0-9]{10}-(whisper-large-v3(?:-turbo)?)-(chinese-only-v1|english-zh-v1|japanese-zh-v1|korean-zh-v1|spanish-zh-v1)-media-v02(?:-(balanced|thorough))?')
    changes=[]
    for folder in list(root.iterdir()):
        match=pattern.fullmatch(folder.name)
        if not match or match[1] not in sources: continue
        language={'chinese-only-v1':'中文逐字稿','english-zh-v1':'英翻中','japanese-zh-v1':'日翻中','korean-zh-v1':'韓翻中','spanish-zh-v1':'西翻中'}[match[3]]
        usage='轉錄' if match[3]=='chinese-only-v1' else {None:'節省','balanced':'均衡','thorough':'深入'}[match[4]]
        target=titled_output(folder,sources[match[1]],language,'完整版' if match[2]=='whisper-large-v3' else 'Turbo',usage)
        if args.apply: rename_output(folder,target,root)
        changes.append({'old':folder.name,'new':target.name})
    for folder in (root/'playlists').glob('*'):
        manifest=folder/'playlist_progress.json'
        if not re.fullmatch('[a-f0-9]{20}',folder.name) or not manifest.is_file(): continue
        state=json.loads(manifest.read_text(encoding='utf-8'))
        title=state.get('playlist',{}).get('title')
        if not title: continue
        target=folder.parent/(safe_title(title)+'【'+folder.name+'】')
        if args.apply: target=playlist_folder(args.base,title,folder.name)
        changes.append({'old':'playlists/'+folder.name,'new':'playlists/'+target.name})
    print(json.dumps({'applied':args.apply,'renamed':len(changes),'changes':changes},ensure_ascii=True))


if __name__=='__main__': main()
