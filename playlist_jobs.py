"""Sequential playlist processing with durable progress, no credentials on disk."""
import hashlib
import json
from pathlib import Path

from groq_limits import RateLimitController
from media_pipeline import Cancelled, check_cancel, save_json
from text_output import OUTPUT_FORMAT
from output_names import playlist_folder


class VideoEvents:
    def __init__(self, events):
        self.events, self.terminal = events, None

    def put(self, value):
        if isinstance(value,tuple) and value[0] in ('done','error','cancelled'):
            self.terminal = value
        else:
            self.events.put(value)


def run_playlist(base, playlist, key, events, model, mode, cancel, usage_mode,
                 inspect_video, download_video, process_video):
    folder = None
    state = None
    try:
        settings = {'model':model,'mode':mode,'usage_mode':usage_mode,'output_format':OUTPUT_FORMAT}
        identity = json.dumps([playlist['url'],settings],ensure_ascii=False,sort_keys=True)
        folder = playlist_folder(base,playlist['title'],hashlib.sha256(identity.encode()).hexdigest()[:20])
        folder.mkdir(parents=True,exist_ok=True)
        manifest = folder/'playlist_progress.json'
        previous = json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else {}
        previous_items = {item['id']:item for item in previous.get('items',[])
                          if item.get('id') and item.get('status')=='done'}
        state = {'playlist':{k:v for k,v in playlist.items() if k!='entries'},
                 'settings':settings,'status':'running','items':[]}
        for entry in playlist['entries']:
            item = dict(entry,status='pending')
            old = previous_items.get(entry['id'])
            if old:
                output = (Path(base)/'outputs'/old.get('output','')).resolve()
                root = (Path(base)/'outputs').resolve()
                required = ['original.txt','transcript.txt' if mode.startswith('中文') else 'bilingual.txt']
                if root in output.parents and all((output/name).is_file() and (output/name).stat().st_size for name in required):
                    item.update(status='done',output=old['output'])
            state['items'].append(item)
        def persist():
            save_json(manifest,state)
            lines = [playlist['title'],f"狀態：{state['status']}",
                     f"原清單 {playlist['listed_count']} 項；重複影片合併 {playlist['duplicates']} 項。",
                     '同一批次採相同語言與模型；各影片時間戳從該影片起點計算。','']
            for item in state['items']:
                lines.append(f"{item['index']}. [{item['status']}] {item['title']}\n{item.get('url') or ''}\n{item.get('output') or item.get('error') or item.get('skip_reason') or ''}\n")
            (folder/'playlist_report.txt').write_text('\n'.join(lines),encoding='utf-8')
        persist()
        controller = RateLimitController(events,cancel,usage_mode=usage_mode)
        for position,item in enumerate(state['items'],1):
            check_cancel(cancel)
            if item['status']=='done':
                events.put(f"播放清單 {position}/{len(state['items'])}｜已完成，略過：{item['title']}")
                continue
            if item['skip_reason']:
                item['status']='skipped'; persist(); continue
            item['status']='running'; persist()
            events.put(f"播放清單 {position}/{len(state['items'])}｜{item['title']}")
            try:
                info = inspect_video(base,item['url'],cancel)
                path = download_video(base,info,events,cancel)
            except Cancelled:
                raise
            except Exception as exc:
                item.update(status='skipped',error=str(exc).replace(key,'[REDACTED]'))
                persist()
                continue
            sink = VideoEvents(events)
            process_video(path,key,sink,model,mode,cancel,info,usage_mode,controller)
            if not sink.terminal:
                raise RuntimeError('影片處理未回報完成狀態，已保留進度。')
            kind,value = sink.terminal
            if kind=='cancelled': raise Cancelled(value)
            if kind!='done':
                item.update(status='failed',error=str(value).replace(key,'[REDACTED]'))
                raise RuntimeError('轉錄／翻譯未完成，已停止清單並保留進度：'+value)
            output = Path(value).resolve().relative_to((Path(base)/'outputs').resolve())
            item.update(status='done',output=str(output))
            persist()
        check_cancel(cancel)
        state['status']='completed_with_skips' if any(i['status']=='skipped' for i in state['items']) else 'completed'
        persist()
        done = sum(i['status']=='done' for i in state['items'])
        skipped = sum(i['status']=='skipped' for i in state['items'])
        events.put(('playlist_done',{'folder':str(folder),'done':done,'skipped':skipped}))
    except Exception as exc:
        if state is not None and 'persist' in locals():
            state['status']='cancelled' if isinstance(exc,Cancelled) else 'stopped'
            try: persist()
            except OSError: pass
        message = str(exc).replace(key,'[REDACTED]')
        if folder: message += '\n清單進度與報告：'+str(folder)
        events.put(('cancelled' if isinstance(exc,Cancelled) else 'error',message))
