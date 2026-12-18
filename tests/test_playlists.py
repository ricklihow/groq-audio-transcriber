import json
import queue
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import media_pipeline as media
from playlist_jobs import run_playlist
from usage_modes import DEFAULT_USAGE

URL='https://www.youtube.com/playlist?list=PL1234567890abcd'
IDS=['BaW_jenozKc','abcdefghijk','12345678901']


def playlist():
    return {'kind':'playlist','url':URL,'id':'PL1234567890abcd','title':'測試清單',
        'duplicates':0,'listed_count':3,'entries':[
            {'index':i+1,'id':vid,'title':vid,'url':'https://www.youtube.com/watch?v='+vid,'skip_reason':''}
            for i,vid in enumerate(IDS)]}


class PlaylistTests(unittest.TestCase):
    def test_playlist_urls_and_single_video_are_distinct(self):
        self.assertEqual(media.playlist_url(URL),URL)
        self.assertEqual(media.playlist_url('https://www.youtube.com/watch?v=BaW_jenozKc&list=PL1234567890abcd'),URL)
        for value in ('https://youtube.com.evil.test/playlist?list=PL1234567890abcd',
                      'https://user:pass@youtube.com/playlist?list=PL1234567890abcd',
                      'https://youtube.com/@channel?list=PL1234567890abcd',
                      'https://youtube.com/watch?v=BaW_jenozKc',
                      'https://youtube.com/playlist?list=RDBaW_jenozKc'):
            with self.assertRaises(ValueError): media.playlist_url(value)
        self.assertNotIn('list=',media.youtube_url('https://youtube.com/watch?v=BaW_jenozKc&list=PL1234567890abcd'))

    def test_flat_listing_preserves_order_skips_unavailable_and_deduplicates(self):
        data={'title':'test','entries':[{'id':IDS[0]},None,{'id':IDS[0]},
              {'id':IDS[1],'availability':'private'},{'id':IDS[2],'is_live':True}]}
        with patch.object(media,'command',return_value=json.dumps(data)) as command,patch.object(media,'tool',return_value='tool'):
            result=media.inspect_playlist(Path('.'),URL)
        self.assertEqual(result['listed_count'],5)
        self.assertEqual(result['duplicates'],1)
        self.assertEqual([x['index'] for x in result['entries']],[1,2,4,5])
        self.assertTrue(all(x['skip_reason'] for x in result['entries'][1:]))
        args=command.call_args.args[0]
        self.assertIn('--flat-playlist',args); self.assertIn('--yes-playlist',args)
        self.assertNotIn('--no-playlist',args)

    def test_invalid_or_empty_listing_fails(self):
        for data in ({'entries':[]},{'entries':None},[]):
            with patch.object(media,'command',return_value=json.dumps(data)),patch.object(media,'tool',return_value='tool'):
                with self.assertRaises(RuntimeError): media.inspect_playlist(Path('.'),URL)

    def setup_runner(self,base,fail=None,cancel=None):
        order=[]; controllers=[]
        def inspect(base,url,stop):
            vid=url.split('v=')[1];order.append(('inspect',vid));return {'id':vid,'url':url}
        def download(base,info,events,stop):
            order.append(('download',info['id']));return Path(base)/'fake.mp3'
        def process(path,key,events,model,mode,stop,info,usage,controller):
            vid=info['id'];order.append(('process',vid));controllers.append(controller)
            if vid==fail:
                events.put(('error','Groq HTTP 429 quota exhausted'))
                return
            folder=Path(base)/'outputs'/vid;folder.mkdir(parents=True,exist_ok=True)
            for name in ('original.txt','transcript.txt','bilingual.txt'): (folder/name).write_text('test')
            events.put(('done',str(folder)))
            if cancel is not None: cancel.set()
        return inspect,download,process,order,controllers

    def run_batch(self,base,callbacks,cancel=None,usage=DEFAULT_USAGE,data=None):
        events=queue.Queue()
        run_playlist(base,data or playlist(),'fake-secret',events,'whisper-large-v3',
                     '中文：僅擷取逐字稿',cancel or threading.Event(),usage,*callbacks[:3])
        return list(events.queue)

    def test_sequential_order_single_final_event_and_resume_without_download(self):
        with tempfile.TemporaryDirectory() as base:
            callbacks=self.setup_runner(base)
            events=self.run_batch(base,callbacks)
            self.assertEqual(callbacks[3],[(step,vid) for vid in IDS for step in ('inspect','download','process')])
            self.assertEqual(len({id(x) for x in callbacks[4]}),1)
            terminal=[x for x in events if isinstance(x,tuple)]
            self.assertEqual(len(terminal),1);self.assertEqual(terminal[0][0],'playlist_done')
            callbacks[3].clear()
            self.run_batch(base,callbacks)
            self.assertEqual(callbacks[3],[])
            manifest=next((Path(base)/'outputs/playlists').rglob('playlist_progress.json'))
            self.assertNotIn('fake-secret',manifest.read_text(encoding='utf-8'))

    def test_quota_stops_remaining_videos_and_retry_only_processes_remaining(self):
        with tempfile.TemporaryDirectory() as base:
            callbacks=self.setup_runner(base,fail=IDS[1])
            events=self.run_batch(base,callbacks)
            self.assertEqual(events[-1][0],'error')
            self.assertFalse(any(vid==IDS[2] for _,vid in callbacks[3]))
            resumed=self.setup_runner(base)
            self.run_batch(base,resumed)
            self.assertEqual([vid for step,vid in resumed[3] if step=='process'],IDS[1:])

    def test_cancel_stops_next_video_and_keeps_completed_progress(self):
        with tempfile.TemporaryDirectory() as base:
            cancel=threading.Event();callbacks=self.setup_runner(base,cancel=cancel)
            events=self.run_batch(base,callbacks,cancel=cancel)
            self.assertEqual(events[-1][0],'cancelled')
            self.assertEqual([vid for step,vid in callbacks[3] if step=='process'],IDS[:1])
            resumed=self.setup_runner(base);self.run_batch(base,resumed)
            self.assertEqual([vid for step,vid in resumed[3] if step=='process'],IDS[1:])

    def test_unavailable_video_skipped_and_following_video_runs(self):
        with tempfile.TemporaryDirectory() as base:
            callbacks=list(self.setup_runner(base));original=callbacks[0]
            def inspect(base,url,stop):
                if IDS[1] in url: raise RuntimeError('private fake-secret')
                return original(base,url,stop)
            callbacks[0]=inspect
            events=self.run_batch(base,callbacks)
            self.assertEqual(events[-1][1]['done'],2)
            self.assertEqual(events[-1][1]['skipped'],1)
            manifest=next((Path(base)/'outputs/playlists').rglob('playlist_progress.json'))
            self.assertNotIn('fake-secret',manifest.read_text(encoding='utf-8'))

    def test_missing_output_is_processed_again_and_modes_are_independent(self):
        with tempfile.TemporaryDirectory() as base:
            callbacks=self.setup_runner(base);self.run_batch(base,callbacks)
            (Path(base)/'outputs'/IDS[0]/'transcript.txt').unlink()
            callbacks[3].clear();self.run_batch(base,callbacks)
            self.assertEqual([vid for step,vid in callbacks[3] if step=='process'],IDS[:1])
            callbacks[3].clear();self.run_batch(base,callbacks,usage='均衡')
            self.assertEqual([vid for step,vid in callbacks[3] if step=='process'],IDS)
