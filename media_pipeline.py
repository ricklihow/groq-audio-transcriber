"""YouTube-only ingestion and bounded local audio preparation; no API credentials."""
import hashlib
import json
import math
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

CHUNK_SECONDS = 600
PIPELINE = 'media-v02'


class Cancelled(RuntimeError):
    pass


def check_cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise Cancelled('已取消。已完成的轉錄批次會保留；傳送中的 API 請求可能仍計入額度。')


def tool(base, name):
    candidate = Path(base) / 'bin' / (name + '.exe')
    if candidate.is_file():
        return str(candidate)
    resolved = shutil.which(name)
    if resolved:
        return resolved
    raise RuntimeError(f'缺少 {name}。請解壓完整 v0.2 ZIP，保留 bin 資料夾。')


def command(args, cancel=None, timeout=900):
    # Lists only, never shell=True. Temporary output avoids pipe deadlocks.
    import time
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        process = subprocess.Popen(args, stdout=stdout, stderr=stderr,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        started = time.monotonic()
        try:
            while process.poll() is None:
                check_cancel(cancel)
                if time.monotonic() - started > timeout:
                    raise RuntimeError('媒體處理逾時；已完成資料保留，可稍後重試。')
                threading.Event().wait(0.15)
            stdout.seek(0)
            result = stdout.read().decode('utf-8', errors='replace')
            if process.returncode:
                stderr.seek(0)
                detail = stderr.read().decode('utf-8', errors='replace')[-1800:]
                raise RuntimeError('媒體工具失敗：' + detail)
            return result
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


def youtube_url(value):
    parsed = urlparse(value.strip())
    if parsed.scheme not in ('https', 'http') or parsed.username or parsed.password or parsed.port:
        raise ValueError('請輸入有效的 YouTube 公開單支影片網址。')
    host = (parsed.hostname or '').lower()
    if host == 'youtu.be':
        video_id = parsed.path.strip('/')
    elif host in ('youtube.com', 'www.youtube.com', 'm.youtube.com', 'music.youtube.com'):
        parts = parsed.path.strip('/').split('/')
        if parsed.path == '/watch':
            video_id = parse_qs(parsed.query).get('v', [''])[0]
        elif len(parts) == 2 and parts[0] in ('shorts', 'live', 'embed'):
            video_id = parts[1]
        else:
            video_id = ''
    else:
        raise ValueError('v0.2 只支援 YouTube 單支影片，不支援其他網站。')
    import re
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}', video_id):
        raise ValueError('網址需包含一支影片；不支援純播放清單、頻道或搜尋頁。')
    return 'https://www.youtube.com/watch?v=' + video_id


def downloader_args(base):
    return [tool(base, 'yt-dlp'), '--ignore-config', '--no-playlist', '--no-plugin-dirs',
            '--encoding', 'utf-8', '--socket-timeout', '30', '--retries', '2',
            '--js-runtimes', 'node:' + tool(base, 'node')]


def playlist_url(value):
    import re
    parsed = urlparse(value.strip())
    if (parsed.scheme not in ('http', 'https') or parsed.username or parsed.password or parsed.port
            or (parsed.hostname or '').lower() not in ('youtube.com','www.youtube.com','m.youtube.com','music.youtube.com')
            or parsed.path not in ('/playlist','/watch')):
        raise ValueError('請輸入 YouTube 播放清單網址（需包含 list=）。')
    playlist_id = parse_qs(parsed.query).get('list', [''])[0]
    if not re.fullmatch(r'[A-Za-z0-9_-]{10,128}', playlist_id) or playlist_id.startswith('RD'):
        raise ValueError('請使用固定的公開播放清單，不支援動態 Mix、頻道或搜尋頁。')
    return 'https://www.youtube.com/playlist?list=' + playlist_id


def inspect_playlist(base, url, cancel=None):
    import re
    url = playlist_url(url)
    args = [arg for arg in downloader_args(base) if arg != '--no-playlist']
    data = json.loads(command(args + ['--yes-playlist','--flat-playlist','--dump-single-json',
        '--skip-download', url], cancel, 600))
    if not isinstance(data,dict) or not isinstance(data.get('entries'),list) or not data['entries']:
        raise RuntimeError('播放清單為空、無法讀取，或需要登入。')
    entries, seen, duplicates = [], set(), 0
    for index, raw in enumerate(data['entries'],1):
        check_cancel(cancel)
        raw = raw if isinstance(raw,dict) else {}
        video_id = raw.get('id','')
        valid = isinstance(video_id,str) and re.fullmatch(r'[A-Za-z0-9_-]{11}',video_id)
        if valid and video_id in seen:
            duplicates += 1
            continue
        if valid: seen.add(video_id)
        reason = ''
        if not valid or raw.get('availability') not in (None,'public'):
            reason = '影片無法公開存取、已刪除或缺少影片識別碼。'
        if raw.get('is_live') or raw.get('live_status') in ('is_live','is_upcoming','post_live'):
            reason = '不支援直播、預定直播或尚在處理的直播回放。'
        entries.append({'index':index,'id':video_id if valid else None,
            'title':str(raw.get('title') or video_id or '無法存取的影片'),
            'url':'https://www.youtube.com/watch?v='+video_id if valid else None,
            'skip_reason':reason})
    return {'kind':'playlist','url':url,'id':parse_qs(urlparse(url).query)['list'][0],
            'title':str(data.get('title') or 'YouTube 播放清單'), 'entries':entries,
            'duplicates':duplicates, 'listed_count':len(data['entries'])}


def inspect_youtube(base, url, cancel=None):
    url = youtube_url(url)
    info = json.loads(command(downloader_args(base) + ['--dump-single-json', '--skip-download', url], cancel, 120))
    if info.get('is_live') or info.get('live_status') in ('is_live', 'is_upcoming', 'post_live'):
        raise RuntimeError('本版不支援直播、預定直播或尚在處理的直播回放。')
    if info.get('availability') not in (None, 'public'):
        raise RuntimeError('本版只處理公開影片，不使用帳號、cookies 或會員權限。')
    duration = info.get('duration')
    if not isinstance(duration, (int, float)) or duration <= 0:
        raise RuntimeError('無法確認影片長度，未開始下載。')
    return {'url': url, 'id': info['id'], 'title': info.get('title', info['id']),
            'duration': duration, 'chunks': math.ceil(duration / CHUNK_SECONDS)}


def save_json(path, value):
    path = Path(path)
    data = json.dumps(value, ensure_ascii=False, indent=2)
    # Unique names avoid two writers sharing one .tmp file. Close before replace
    # on Windows, and leave the completed recovery file if replacement fails.
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,
            prefix=path.name+'.',suffix='.tmp',delete=False) as stream:
        temporary=Path(stream.name)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    for attempt in range(6):
        try:
            temporary.replace(path)
            return
        except OSError as exc:
            if not isinstance(exc,PermissionError) and getattr(exc,'winerror',None) not in (5,32,33):
                raise
            if attempt==5:
                raise PermissionError(f'Windows 無法更新進度檔 {path.name}（檔案可能被占用或沒有寫入權限）。'
                    f'已重試並保留原檔；本次資料另存於 {temporary.name}。'
                    '請關閉會占用此資料夾的程式，再用相同設定重試，勿刪除暫存檔。') from exc
            time.sleep(min(.1*2**attempt,1))


def json_recovery_files(path):
    path=Path(path)
    # Prefer committed data. Orphans may fill missing records only.
    candidates=[path,path.with_suffix(path.suffix+'.tmp')]
    candidates.extend(sorted(path.parent.glob(path.name+'.*.tmp'),key=lambda p:p.stat().st_mtime,reverse=True))
    return [p for p in candidates if p.is_file()]


def download_youtube(base, info, events, cancel=None):
    cache = Path(base) / 'downloads' / info['id']
    cache.mkdir(parents=True, exist_ok=True)
    marker = cache / 'source.json'
    if marker.exists():
        saved = json.loads(marker.read_text(encoding='utf-8'))
        audio = cache / saved['filename']
        if audio.is_file() and audio.stat().st_size:
            events.put('使用已下載音訊，不重複下載。')
            return audio
    check_cancel(cancel)
    events.put('正在下載音訊（不下載高畫質影片），請稍候…')
    # Prefer audio-only. A combined low-resolution stream is a fallback only.
    args = downloader_args(base) + ['--no-progress', '--restrict-filenames',
        '--max-filesize', '2G', '--match-filters', '!is_live & !is_upcoming',
        '-f', 'bestaudio/best', '-o', str(cache / 'audio.%(ext)s')]
    try:
        command(args + [info['url']], cancel, 3600)
    except Cancelled:
        raise
    except RuntimeError as exc:
        import re
        if not re.search(r'HTTP(?: Error)?\s+403\b',str(exc),re.I):
            raise
        check_cancel(cancel)
        events.put('YouTube 回傳 403；正在重新取得音訊連結並檢查可下載格式（僅重試一次，尚未呼叫 Groq）。')
        try:
            command(args + ['--check-formats','--no-continue',info['url']], cancel, 3600)
        except Cancelled:
            raise
        except RuntimeError as retry_error:
            save_json(cache/'download_error.json',{'video_id':info['id'],
                'stage':'youtube_audio_download','first_error':'HTTP 403',
                'format_check_retry':'failed','groq_called':False})
            raise RuntimeError('YouTube 音訊下載仍失敗（首次回傳 HTTP 403，已重新取得連結並檢查格式）。\n'
                '這是 YouTube 下載階段的拒絕或連線問題，尚未送往 Groq，並非 Groq API Key／額度錯誤。\n'
                '請稍後重試，或使用你有權取得的本機音檔。若持續失敗，請提供影片網址以便檢查。\n'
                '重試結果：'+str(retry_error)) from None
    files = [p for p in cache.glob('audio.*') if p.suffix not in ('.part', '.ytdl', '.tmp')]
    if len(files) != 1 or not files[0].stat().st_size:
        raise RuntimeError('音訊下載未完整完成。請確認影片可公開存取，或改用本機檔案。')
    save_json(marker, dict(info, filename=files[0].name))
    return files[0]


def media_duration(base, path, cancel=None):
    result = json.loads(command([tool(base, 'ffprobe'), '-v', 'error', '-show_entries',
        'format=duration', '-of', 'json', str(path)], cancel, 60))
    duration = float(result['format']['duration'])
    if not math.isfinite(duration) or duration <= 0:
        raise RuntimeError('無法讀取音檔長度。')
    return duration


def file_digest(path, cancel=None):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            check_cancel(cancel)
            digest.update(block)
    return digest.hexdigest()


def prepare_chunk(base, source, folder, index, duration, cancel=None):
    """Use one-second context overlap; keep segments by midpoint ownership."""
    start = index * CHUNK_SECONDS
    end = min(start + CHUNK_SECONDS, duration)
    read_start = max(0, start - 1)
    read_end = min(duration, end + 1)
    target = Path(folder) / f'audio_{index:04d}.mp3'
    if not target.exists():
        partial = target.with_suffix('.partial.mp3')
        try:
            command([tool(base, 'ffmpeg'), '-nostdin', '-hide_banner', '-loglevel', 'error',
                '-y', '-ss', str(read_start), '-i', str(source), '-t', str(read_end-read_start),
                '-map', '0:a:0', '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'libmp3lame',
                '-b:a', '64k', str(partial)], cancel, 600)
            if not partial.is_file() or not 0 < partial.stat().st_size < 24_000_000:
                raise RuntimeError('分段音檔大小異常，未上傳。')
            partial.replace(target)
        finally:
            if partial.exists():
                partial.unlink()
    return target, read_start, start, end


def merge_chunks(chunks, duration):
    merged = []
    texts = []
    for index, chunk in enumerate(chunks):
        read_start = chunk['read_start']
        start, end = chunk['start'], chunk['end']
        data = chunk['transcription']
        segments = data.get('segments', [])
        if data.get('text', '').strip() and not segments:
            raise RuntimeError('分段缺少時間戳，無法安全合併；已保存資料。')
        for segment in segments:
            absolute_start = float(segment['start']) + read_start
            absolute_end = float(segment['end']) + read_start
            midpoint = (absolute_start + absolute_end) / 2
            if not start <= midpoint < end:
                continue
            record = dict(segment, id=len(merged), start=absolute_start, end=absolute_end,
                          source_chunk=index)
            merged.append(record)
            texts.append(record['text'])
    return {'task': 'transcribe', 'duration': duration, 'text': '\n'.join(texts),
            'language': chunks[0]['transcription'].get('language', '') if chunks else '',
            'segments': merged, '_pipeline': PIPELINE,
            '_boundary_note': '分段含1秒上下文；依段落中點歸屬合併，交界仍需回聽。'}
