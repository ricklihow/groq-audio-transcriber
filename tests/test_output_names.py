import json
import queue
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import groq_audio as app
from output_names import safe_title,titled_output,rename_output


class OutputNameTests(unittest.TestCase):
    def test_safe_windows_names_and_title_changes(self):
        self.assertEqual(safe_title('  影片: A/B?*<>|"  . '),'影片 A B')
        self.assertTrue(safe_title('CON').startswith('_'))
        self.assertLessEqual(len(safe_title('😀'*100).encode('utf-16-le')),120)
        with tempfile.TemporaryDirectory() as folder:
            legacy=Path(folder)/'legacy'
            target=titled_output(legacy,'影片名稱','中文','完整','轉錄');target.mkdir()
            self.assertEqual(titled_output(legacy,'新的影片名稱','中文','完整','轉錄'),target)
            other=titled_output(Path(folder)/'another','影片名稱','中文','完整','轉錄')
            self.assertNotEqual(other,target)

    def test_rename_retains_cache_and_updates_playlist_references(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);old=root/'old';old.mkdir();(old/'transcription.json').write_bytes(b'raw bytes')
            progress=root/'playlists/list';progress.mkdir(parents=True)
            (progress/'playlist_progress.json').write_text(json.dumps({'items':[{'output':'old'}]}))
            (progress/'playlist_report.txt').write_text('title\nold\n')
            new=root/'影片';rename_output(old,new,root)
            self.assertEqual((new/'transcription.json').read_bytes(),b'raw bytes')
            self.assertEqual(json.loads((progress/'playlist_progress.json').read_text(encoding='utf-8'))['items'][0]['output'],'影片')
            self.assertIn('影片',(progress/'playlist_report.txt').read_text(encoding='utf-8'))
            old.mkdir()
            with self.assertRaises(RuntimeError): rename_output(old,new,root)
            with self.assertRaises(RuntimeError): rename_output(old,root.parent/'outside',root)

    def test_youtube_job_renames_legacy_cache_without_api(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(app,'BASE',Path(folder)):
            source=Path(folder)/'audio.mp3';source.write_bytes(b'fake')
            info={'id':'BaW_jenozKc','title':'影片名稱：第一集','url':'https://www.youtube.com/watch?v=BaW_jenozKc'}
            mode=app.DEFAULT_MODE
            legacy=Path(str(app.output_directory(Path('YouTube-'+info['id']),app.file_digest(source),'whisper-large-v3',mode))+'-'+app.PIPELINE)
            legacy.mkdir(parents=True)
            app.save_json(legacy/'transcription.json',{'text':'測試','duration':2,'segments':[{'id':0,'start':0,'end':2,'text':'測試'}]})
            events=queue.Queue()
            with patch.object(app,'request',side_effect=AssertionError('Must reuse cache')):
                app.run_job(source,'fake',events,'whisper-large-v3',mode,source_info=info)
            self.assertEqual(list(events.queue)[-1][0],'done')
            output=Path(list(events.queue)[-1][1])
            self.assertTrue(output.name.startswith('影片名稱：第一集'))
            self.assertFalse(legacy.exists())
            self.assertTrue((output/'transcript.txt').is_file())
