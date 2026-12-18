import json
import queue
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import groq_audio as app
from text_output import traditional


class TraditionalTests(unittest.TestCase):
    def test_conversion_preserves_latin_numbers_and_timestamps(self):
        self.assertEqual(traditional('这是简体中文，OpenAI API 123。[1.20–3.40 秒]'),
                         '這是簡體中文，OpenAI API 123。[1.20–3.40 秒]')
        self.assertEqual(traditional('頭髮發展，乾淨乾燥。'),'頭髮發展，乾淨乾燥。')

    def test_cached_chinese_exports_traditional_without_api_or_raw_cache_changes(self):
        self.check_cached('中文：僅擷取逐字稿','这是简体中文。','這是簡體中文。')

    def test_foreign_original_unchanged_and_translation_normalized(self):
        self.check_cached('日文：原文＋繁中翻譯','この国の図書館です。','この国の図書館です。',
                          {'segments':[{'id':0,'text':'这是图书馆。','uncertain':'请核对'}],'usage':{}})

    def check_cached(self,mode,source,expected_original,revision=None):
        with tempfile.TemporaryDirectory() as folder,patch.object(app,'BASE',Path(folder)):
            audio=Path(folder)/'sample.mp3';audio.write_bytes(b'fake')
            output=Path(str(app.output_directory(audio,app.file_digest(audio),'whisper-large-v3',mode))+'-'+app.PIPELINE)
            output.mkdir(parents=True)
            raw={'text':source,'duration':5,'segments':[{'id':0,'start':1.2,'end':3.4,'text':source}]}
            app.save_json(output/'transcription.json',raw)
            if revision: app.save_json(output/'revision_batch_000.json',revision)
            cache_names=['transcription.json']+(['revision_batch_000.json'] if revision else [])
            before={name:(output/name).read_bytes() for name in cache_names}
            events=queue.Queue()
            with patch.object(app,'request',side_effect=AssertionError('Cached exports must not call API')):
                app.run_job(audio,'fake',events,'whisper-large-v3',mode)
            self.assertEqual(list(events.queue)[-1][0],'done')
            original=(output/'original.txt').read_text(encoding='utf-8')
            self.assertIn(expected_original,original)
            self.assertIn('[1.20–3.40 秒]',original)
            if revision:
                bilingual=(output/'bilingual.txt').read_text(encoding='utf-8')
                self.assertIn('原文：'+source,bilingual)
                self.assertIn('繁中：這是圖書館。',bilingual)
                self.assertIn('請核對',(output/'review_flags.json').read_text(encoding='utf-8'))
                self.assertIn('這是圖書館。',(output/'transcript_zh-TW.txt').read_text(encoding='utf-8'))
            else:
                self.assertIn(expected_original,(output/'transcript.txt').read_text(encoding='utf-8'))
            for name in cache_names: self.assertEqual((output/name).read_bytes(),before[name])
