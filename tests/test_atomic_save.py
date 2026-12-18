import errno
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import groq_audio as app
import media_pipeline as media


class AtomicSaveTests(unittest.TestCase):
    def test_transient_windows_lock_retries_and_replaces_valid_json(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/'progress.json';target.write_text('{"old":true}')
            replace=Path.replace;calls=[]
            def retry(path,destination):
                calls.append(path)
                if len(calls)<3: raise PermissionError('locked')
                return replace(path,destination)
            with patch.object(Path,'replace',retry),patch.object(media.time,'sleep') as sleep:
                media.save_json(target,{'text':'繁體中文'})
            self.assertEqual(json.loads(target.read_text(encoding='utf-8')),{'text':'繁體中文'})
            self.assertEqual(len(calls),3);self.assertEqual(sleep.call_count,2)
            self.assertEqual(list(Path(folder).glob('*.tmp')),[])

    def test_persistent_lock_preserves_original_and_unique_recovery_files(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/'progress.json';target.write_bytes(b'{"old":true}')
            with patch.object(Path,'replace',side_effect=PermissionError('locked')),patch.object(media.time,'sleep'):
                for value in (1,2):
                    with self.assertRaisesRegex(PermissionError,'已重試並保留原檔'):
                        media.save_json(target,{'new':value})
            self.assertEqual(target.read_bytes(),b'{"old":true}')
            files=list(Path(folder).glob('progress.json.*.tmp'))
            self.assertEqual(len(files),2)
            self.assertEqual(sorted(json.loads(p.read_text())['new'] for p in files),[1,2])

    def test_disk_full_does_not_retry_replacement(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(Path,'replace',side_effect=OSError(errno.ENOSPC,'full')) as replace,patch.object(media.time,'sleep') as sleep:
            with self.assertRaises(OSError): media.save_json(Path(folder)/'progress.json',{'test':1})
            self.assertEqual(replace.call_count,1);sleep.assert_not_called()

    def test_orphan_partial_and_reply_are_recovered_without_api(self):
        for kind in ('legacy_partial','unique_partial','unique_reply'):
            with self.subTest(kind=kind),tempfile.TemporaryDirectory() as folder:
                reply=Path(folder)/'revision_reply_008.json'
                partial=Path(folder)/'revision_partial_008.json'
                media.save_json(partial,{'segments':[],'usage_records':{}})
                segments=[{'id':160,'text':'日本語'}]
                records=[{'id':160,'text':'已完成翻譯','uncertain':''}]
                if kind=='unique_reply':
                    orphan=Path(str(reply)+'.abc.tmp')
                    data={'finish_reason':'stop','content':json.dumps({'segments':records}),'usage':{'total_tokens':12}}
                else:
                    orphan=Path(str(partial)+('.tmp' if kind=='legacy_partial' else '.abc.tmp'))
                    data={'segments':records,'usage_records':{'known':{'total_tokens':12}}}
                orphan.write_text(json.dumps(data),encoding='utf-8')
                with patch.object(app,'request',side_effect=AssertionError('Must not resend completed translation')):
                    result,usage=app.revise_segments(segments,'fake','日文：原文＋繁中翻譯',reply)
                self.assertEqual(result,records);self.assertEqual(usage['total_tokens'],12)

    def test_committed_partial_takes_precedence_over_orphan(self):
        with tempfile.TemporaryDirectory() as folder:
            reply=Path(folder)/'revision_reply_000.json';partial=Path(folder)/'revision_partial_000.json'
            media.save_json(partial,{'segments':[{'id':0,'text':'正式版本','uncertain':''}]})
            Path(str(partial)+'.tmp').write_text(json.dumps({'segments':[{'id':0,'text':'舊版本','uncertain':''}]}))
            with patch.object(app,'request',side_effect=AssertionError('No API')):
                result,_=app.revise_segments([{'id':0,'text':'source'}],'fake','英文：原文＋繁中翻譯',reply)
            self.assertEqual(result[0]['text'],'正式版本')
