"""Readable YouTube output names with stable cache identity."""
import hashlib
import json
import re
from pathlib import Path


def safe_title(title, fallback='YouTube'):
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', ' ', str(title))
    text = re.sub(r'\s+', ' ', text).strip(' .') or fallback
    # Windows counts UTF-16 code units, including two for most emoji.
    text = text.encode('utf-16-le')[:120].decode('utf-16-le',errors='ignore').rstrip(' .')
    if re.fullmatch(r'(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?',text):
        text = '_' + text
    return text or fallback


def titled_output(legacy, title, language, model_label, usage_label):
    legacy = Path(legacy)
    token = hashlib.sha256(legacy.name.encode()).hexdigest()[:10]
    suffix = f'【{language}_{model_label}_{usage_label}_{token}】'
    # Retain the first chosen title even if the video is later renamed.
    existing = list(legacy.parent.glob('*' + suffix)) if legacy.parent.exists() else []
    if len(existing)>1:
        raise RuntimeError('相同影片快取有多個輸出資料夾，請先整理重複項目。')
    return existing[0] if existing else legacy.parent/(safe_title(title)+suffix)


def playlist_folder(base, title, token):
    root = Path(base)/'outputs'/'playlists'
    suffix = '【'+token+'】'
    existing = list(root.glob('*'+suffix)) if root.exists() else []
    if len(existing)>1:
        raise RuntimeError('播放清單進度資料夾重複，請先整理。')
    target = existing[0] if existing else root/(safe_title(title)+suffix)
    rename_output(root/token,target,root)
    return target


def rename_output(old, new, root):
    """Rename only direct children of outputs; never overwrite a directory."""
    root = Path(root).resolve()
    old,new = Path(old),Path(new)
    if old.parent.resolve()!=root or new.parent.resolve()!=root or old.is_symlink() or new.is_symlink():
        raise RuntimeError('輸出資料夾位置不符，未重新命名。')
    if old==new or not old.exists():
        return
    if new.exists():
        raise RuntimeError('新舊輸出資料夾同時存在，未覆寫；請先整理重複項目。')
    old.rename(new)
    # Playlist reports reference paths relative to outputs. Update exact records.
    for manifest in (root/'playlists').glob('*/playlist_progress.json'):
        state = json.loads(manifest.read_text(encoding='utf-8'))
        changed = False
        for item in state.get('items',[]):
            if item.get('output') == old.name:
                item['output'] = new.name
                changed = True
        if changed:
            from media_pipeline import save_json
            save_json(manifest,state)
            report = manifest.with_name('playlist_report.txt')
            if report.exists():
                lines=report.read_text(encoding='utf-8').splitlines()
                report.write_text('\n'.join(new.name if line==old.name else line for line in lines)+'\n',encoding='utf-8')
