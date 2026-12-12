import json
import queue
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import groq_audio as app
from groq_limits import RateLimitController
from usage_modes import USAGE_MODES, DEFAULT_USAGE


class UsageModeTests(unittest.TestCase):
    def test_effort_caps_and_recorded_pacing_follow_selection(self):
        caps=[]
        for name,policy in USAGE_MODES.items():
            with tempfile.TemporaryDirectory() as folder:
                controller=RateLimitController(folder=Path(folder),usage_mode=name,clock=lambda:0)
                with patch.object(app.REQUEST_STATE,'controller',controller,create=True):
                    payload,estimate=app.revision_payload([{'id':0,'text':'Hello world'}],'英文：原文＋繁中翻譯')
                    self.assertEqual(payload['reasoning_effort'],policy['reasoning'])
                    self.assertTrue(payload['response_format']['json_schema']['strict'])
                    caps.append(payload['max_completion_tokens'])
                    controller.last_estimate['openai/gpt-oss-120b']=estimate
                    controller.success({'x-ratelimit-limit-tokens':'10000'},'openai/gpt-oss-120b',{'total_tokens':1000})
                    self.assertAlmostEqual(controller.not_before['openai/gpt-oss-120b'],6/policy['fraction'])
                    record=json.loads((Path(folder)/'token_efficiency.json').read_text(encoding='utf-8'))
                    self.assertEqual(record['reasoning_effort'],policy['reasoning'])
                    self.assertEqual(record['usage_mode'],name)
        self.assertEqual(caps,sorted(set(caps)))

    def test_modes_share_asr_but_do_not_reuse_other_translation(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(app,'BASE',Path(folder)):
            audio=Path(folder)/'test.mp3';audio.write_bytes(b'fake')
            mode='英文：原文＋繁中翻譯'
            base=Path(str(app.output_directory(audio,app.file_digest(audio),'whisper-large-v3',mode))+'-'+app.PIPELINE)
            transcript={'text':'Hello','duration':2,'segments':[{'id':0,'start':0,'end':2,'text':'Hello'}]}
            translated=[{'id':0,'text':'你好','uncertain':''}]
            choices=list(USAGE_MODES)
            for name in (choices[1],choices[2],DEFAULT_USAGE):
                events=queue.Queue()
                with patch.object(app,'transcribe_media',return_value=transcript) as transcribe,patch.object(app,'revise_segments',return_value=(translated,{})) as revise:
                    app.run_job(audio,'fake',events,'whisper-large-v3',mode,usage_mode=name)
                self.assertEqual(list(events.queue)[-1][0],'done')
                self.assertEqual(transcribe.call_count,1 if name==choices[1] else 0)
                self.assertEqual(revise.call_count,1)
                output=base if name==DEFAULT_USAGE else Path(str(base)+'-'+USAGE_MODES[name]['id'])
                self.assertTrue((output/'bilingual.txt').is_file())
            with patch.object(app,'request',side_effect=AssertionError('No API call for completed cache')):
                app.run_job(audio,'fake',queue.Queue(),'whisper-large-v3',mode,usage_mode=choices[1])
