import json
import queue
import re
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import groq_audio as app
import media_pipeline as media


class PipelineTests(unittest.TestCase):
    def test_five_languages_and_correct_request_language(self):
        self.assertEqual([v[2] for v in app.PROFILES.values()],['zh','en','ja','ko','es'])
        self.assertFalse(any('義大利' in mode for mode in app.PROFILES))
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'sample.mp3'; source.write_bytes(b'fake')
            for mode,(_,context,language) in app.PROFILES.items():
                with self.subTest(language=language),patch.object(app,'request',return_value={}) as request:
                    app.transcribe(source,'fake','whisper-large-v3',mode)
                    self.assertIn(('name="language"\r\n\r\n'+language+'\r\n').encode(),request.call_args.args[2])
                    self.assertEqual(context,'')
                if language!='zh':
                    payload,_=app.revision_payload([{'id':0,'text':'sample'}],mode)
                    name={'en':'English','ja':'Japanese','ko':'Korean','es':'Spanish'}[language]
                    self.assertIn('Translate '+name,payload['messages'][0]['content'])

    def test_original_and_bilingual_same_timestamps_using_existing_cache(self):
        for mode in ('韓文：原文＋繁中翻譯','西班牙文：原文＋繁中翻譯'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as folder,patch.object(app,'BASE',Path(folder)):
                audio=Path(folder)/'sample.mp3';audio.write_bytes(b'fake')
                digest=media.file_digest(audio)
                output=Path(str(app.output_directory(audio,digest,'whisper-large-v3',mode))+'-'+media.PIPELINE)
                output.mkdir(parents=True)
                segments=[{'id':0,'start':65.25,'end':69.5,'text':'원문 原文'},
                          {'id':1,'start':601.125,'end':605.875,'text':'Hola, mundo.'}]
                transcription={'duration':610,'text':'raw joined text','segments':segments}
                app.save_json(output/'transcription.json',transcription)
                app.save_json(output/'revision_batch_000.json',{'segments':[
                    {'id':0,'text':'第一段譯文','uncertain':''},{'id':1,'text':'第二段譯文','uncertain':''}],'usage':{}})
                before=(output/'transcription.json').read_bytes()
                events=queue.Queue()
                with patch.object(app,'request',side_effect=AssertionError('Cached job must not call API')):
                    app.run_job(audio,'fake',events,'whisper-large-v3',mode)
                self.assertEqual(list(events.queue)[-1][0],'done')
                original=(output/'original.txt').read_text(encoding='utf-8')
                bilingual=(output/'bilingual.txt').read_text(encoding='utf-8')
                stamps=lambda text:re.findall(r'^\[[^\]]+\]',text,re.M)
                self.assertEqual(stamps(original),['[65.25–69.50 秒]','[601.12–605.88 秒]'])
                self.assertEqual(stamps(original),stamps(bilingual))
                self.assertIn(segments[0]['text'],original)
                self.assertIn(segments[1]['text'],original)
                self.assertEqual((output/'transcription.json').read_bytes(),before)

    def test_missing_timestamps_are_not_invented(self):
        with self.assertRaises(RuntimeError): app.original_transcript({'text':'raw','duration':3})
        for start,end in ((None,3),(-1,3),(3,2),(float('nan'),4)):
            with self.assertRaises(RuntimeError): app.segment_stamp({'start':start,'end':end})

    def test_economy_payload_keeps_strict_ids_and_uses_low_reasoning(self):
        source=[{'id':i,'text':'これは翻訳テストです。'} for i in range(20)]
        payload,estimate=app.revision_payload(source,'日文：原文＋繁中翻譯')
        self.assertEqual(payload['reasoning_effort'],'low')
        self.assertLess(payload['max_completion_tokens'],16000)
        self.assertLessEqual(estimate,6000)
        schema=payload['response_format']['json_schema']['schema']
        self.assertEqual(schema['properties']['segments']['required'],[str(i) for i in range(20)])
        self.assertEqual(schema['properties']['segments']['properties']['0'],{'$ref':'#/$defs/segment'})
        repeated=json.loads(json.dumps(schema))
        repeated['properties']['segments']['properties']={str(i):schema['$defs']['segment'] for i in range(20)}
        repeated.pop('$defs')
        self.assertLess(len(json.dumps(schema)),len(json.dumps(repeated)))

    def test_adaptive_parts_keep_every_id_and_old_batch_cache_boundaries(self):
        source=[{'id':i,'text':'日本語の長い文章。'*25} for i in range(20)]
        parts=app.revision_parts(source,'日文：原文＋繁中翻譯')
        self.assertGreater(len(parts),1)
        self.assertEqual([s['id'] for part in parts for s in part],list(range(20)))
        self.assertTrue(all(app.revision_payload(part,'日文：原文＋繁中翻譯')[1]<=6000 for part in parts))
        with self.assertRaises(RuntimeError):
            app.revision_parts([{'id':0,'text':'長'*10000}],'日文：原文＋繁中翻譯')

    def test_adaptive_subrequest_resume_does_not_repeat_finished_ids(self):
        mode='日文：原文＋繁中翻譯'
        source=[{'id':i,'text':'日本語の長い文章。'*25} for i in range(20)]
        calls=[]
        def respond(*args,**kwargs):
            payload=json.loads(args[2])
            ids=[s['id'] for s in json.loads(payload['messages'][1]['content'])['segments']]
            calls.append(ids)
            if len(calls)==2:
                raise RuntimeError('Simulated quota stop')
            content={'segments':{str(i):{'text':'翻譯','uncertain':''} for i in ids}}
            return {'choices':[{'finish_reason':'stop','message':{'content':json.dumps(content)}}],'usage':{}}
        with tempfile.TemporaryDirectory() as folder,patch.object(app,'request',side_effect=respond):
            cache=Path(folder)/'revision_reply_000.json'
            with self.assertRaises(RuntimeError): app.revise_segments(source,'fake',mode,cache)
            finished=set(calls[0])
            result,_=app.revise_segments(source,'fake',mode,cache)
            self.assertEqual([s['id'] for s in result],list(range(20)))
            self.assertTrue(all(finished.isdisjoint(ids) for ids in calls[2:]))

    def test_broken_tail_salvages_19_and_requests_only_missing_id(self):
        mode='日文：原文＋繁中翻譯'
        source=[{'id':i,'text':'日本語'} for i in range(40,60)]
        good=[{'id':i,'text':f'翻譯{i}','uncertain':''} for i in range(40,59)]
        broken=good+['id',':59','text',':','damaged string','uncertain',':','']
        repaired={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(
            {'segments':{'59':{'text':'補翻59','uncertain':''}}})}}],'usage':{'total_tokens':10}}
        with tempfile.TemporaryDirectory() as folder:
            cache=Path(folder)/'revision_reply_002.json'
            app.save_json(cache,{'finish_reason':'stop','content':json.dumps({'segments':broken}),
                                 'usage':{'total_tokens':100}})
            with patch.object(app,'request',return_value=repaired) as request:
                result,usage=app.revise_segments(source,'fake',mode,cache)
                payload=json.loads(request.call_args.args[2])
                self.assertEqual(json.loads(payload['messages'][1]['content'])['segments'],[source[-1]])
                schema=payload['response_format']['json_schema']
                self.assertTrue(schema['strict'])
                self.assertEqual(schema['schema']['properties']['segments']['required'],['59'])
                self.assertFalse(schema['schema']['additionalProperties'])
                self.assertEqual(result[:19],good)
                self.assertEqual(result[-1]['text'],'補翻59')
                self.assertEqual(usage['total_tokens'],110)
            with patch.object(app,'request',side_effect=AssertionError('Completed partial must be reusable')):
                again,usage_again=app.revise_segments(source,'fake',mode,cache)
                self.assertEqual(again,result)
                self.assertEqual(usage_again['total_tokens'],110)

    def test_partial_recovery_does_not_guess_or_accept_duplicate_ids(self):
        source=[{'id':0,'text':'a'},{'id':1,'text':'b'}]
        value={'segments':[{'id':0,'text':'甲'},{'id':0,'text':'另甲'},'id',':1','text',':乙']}
        self.assertEqual(app.recover_valid_segments(value,source,'日文：原文＋繁中翻譯'),[])

    def test_list_root_translation_and_invalid_shapes(self):
        source=[{'id':40,'text':'テスト'}]
        translated=[{'id':40,'text':'測試。','uncertain':''}]
        with self.assertRaisesRegex(TypeError, 'list indices'):
            json.loads(json.dumps(translated))['segments']
        response={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(translated)}}]}
        with patch.object(app,'request',return_value=response):
            self.assertEqual(app.revise_segments(source,'fake','日文：原文＋繁中翻譯')[0],translated)
        for invalid in (None, 'text', {'segments':{}}, [[translated[0]]], {'segments':[None]}):
            with self.assertRaises(RuntimeError):
                app.normalize_revision(invalid,source,'日文：原文＋繁中翻譯')

    def test_raw_reply_preserved_before_parse_and_can_resume(self):
        source=[{'id':0,'text':'test'}]
        with tempfile.TemporaryDirectory() as folder:
            cache=Path(folder)/'reply.json'
            reply={'choices':[{'finish_reason':'stop','message':{'content':'not JSON'}}]}
            with patch.object(app,'request',return_value=reply):
                with self.assertRaises(RuntimeError):
                    app.revise_segments(source,'fake','英文：原文＋繁中翻譯',cache)
            self.assertEqual(json.loads(cache.read_text())['content'],'not JSON')
            app.save_json(cache,{'finish_reason':'stop','content':json.dumps([
                {'id':0,'text':'測試。','uncertain':''}]),'usage':{}})
            with patch.object(app,'request',side_effect=AssertionError('Valid saved reply should not resubmit')):
                self.assertEqual(app.revise_segments(source,'fake','英文：原文＋繁中翻譯',cache)[0][0]['text'],'測試。')

    def test_resume_after_two_translation_batches(self):
        mode='日文：原文＋繁中翻譯'
        with tempfile.TemporaryDirectory() as folder, patch.object(app,'BASE',Path(folder)):
            root=Path(folder); audio=root/'sample.mp3'; audio.write_bytes(b'fake')
            digest=media.file_digest(audio)
            output=Path(str(app.output_directory(audio,digest,'whisper-large-v3',mode))+'-'+media.PIPELINE)
            output.mkdir(parents=True)
            segments=[{'id':i,'text':'日本語','start':i,'end':i+1} for i in range(45)]
            app.save_json(output/'transcription.json',{'text':'日本語','duration':45,'segments':segments})
            for index in range(2):
                app.save_json(output/f'revision_batch_{index:03d}.json',{'segments':[
                    {'id':i,'text':'已完成翻譯','uncertain':''} for i in range(index*20,index*20+20)],'usage':{}})
            last=[{'id':i,'text':'新增翻譯','uncertain':''} for i in range(40,45)]
            reply={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(last)}}]}
            events=queue.Queue()
            with patch.object(app,'request',return_value=reply) as request, \
                 patch.object(app,'transcribe',side_effect=AssertionError('Do not retranscribe')):
                app.run_job(audio,'fake',events,'whisper-large-v3',mode)
                self.assertEqual(request.call_count,1)
                payload=json.loads(request.call_args.args[2])
                self.assertEqual(json.loads(payload['messages'][1]['content'])['segments'][0]['id'],40)
            self.assertEqual(list(events.queue)[-1][0],'done')
            text=(output/'transcript_zh-TW.txt').read_text(encoding='utf-8')
            self.assertEqual(text.count('已完成翻譯'),40)
            self.assertEqual(text.count('新增翻譯'),5)

    def test_youtube_url_restrictions(self):
        for url in ('https://youtu.be/BaW_jenozKc?t=2',
                    'https://www.youtube.com/watch?v=BaW_jenozKc&list=unwanted',
                    'https://www.youtube.com/shorts/BaW_jenozKc'):
            self.assertEqual(media.youtube_url(url), 'https://www.youtube.com/watch?v=BaW_jenozKc')
        for url in ('file:///example', 'https://youtube.com.evil.test/watch?v=BaW_jenozKc',
                    'https://youtube.com/playlist?list=123', 'https://youtube.com/@channel',
                    'https://user:password@youtube.com/watch?v=BaW_jenozKc'):
            with self.assertRaises(ValueError):
                media.youtube_url(url)

    def test_private_and_live_rejected(self):
        for extra in ({'availability':'private'}, {'live_status':'is_live'}, {'duration':None}):
            info = {'id':'BaW_jenozKc','duration':10,'availability':'public',**extra}
            with patch.object(media,'command',return_value=json.dumps(info)), patch.object(media,'tool',return_value='tool'):
                with self.assertRaises(RuntimeError):
                    media.inspect_youtube(Path('.'),'https://youtu.be/BaW_jenozKc')

    def test_boundary_ownership_offsets(self):
        chunks = [
            {'read_start':0,'start':0,'end':600,'transcription':{'text':'a','segments':[
                {'id':0,'start':598,'end':600,'text':'a'},
                {'id':1,'start':600,'end':601,'text':'not owned'}]}},
            {'read_start':599,'start':600,'end':610,'transcription':{'text':'b','segments':[
                {'id':0,'start':0,'end':1,'text':'not owned'},
                {'id':1,'start':1,'end':3,'text':'b'}]}}]
        result = media.merge_chunks(chunks,610)
        self.assertEqual([s['text'] for s in result['segments']],['a','b'])
        self.assertEqual(result['segments'][1]['start'],600)
        self.assertEqual([s['id'] for s in result['segments']],[0,1])

    def test_cancel_before_submitting(self):
        cancel=threading.Event(); cancel.set()
        with tempfile.TemporaryDirectory() as folder, patch.object(app,'transcribe') as asr:
            p=Path(folder)/'sample.mp3'; p.write_bytes(b'fake')
            events=queue.Queue()
            app.run_job(p,'fake',events,'whisper-large-v3',cancel=cancel)
            asr.assert_not_called()
            self.assertEqual(list(events.queue)[-1][0],'cancelled')

    def test_real_audio_chunk_resume_and_chinese_only(self):
        # Real ffmpeg/ffprobe, synthetic tone only. Groq responses are mocked.
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder); source=base/'測試 sample.wav'
            media.command([media.tool(app.BASE,'ffmpeg'),'-nostdin','-v','error','-y',
                '-f','lavfi','-i','sine=frequency=440:duration=7.2','-ar','16000','-ac','1',str(source)])
            calls=[]
            def asr(path,*args):
                index=int(path.stem.split('_')[-1]); calls.append(index)
                if calls==[0,1]:
                    raise RuntimeError('Simulated quota limit')
                return {'duration':3,'language':'Chinese','text':str(index),'segments':[
                    {'id':0,'start':1,'end':2,'text':str(index),'avg_logprob':-.1}]}
            with patch.object(app,'BASE',base), patch.object(app,'CHUNK_SECONDS',3), patch.object(media,'CHUNK_SECONDS',3), \
                 patch.object(app,'transcribe',side_effect=asr), \
                 patch.object(app,'revise_segments',side_effect=AssertionError('Chinese-only must not translate')):
                events=queue.Queue()
                app.run_job(source,'fake',events,'whisper-large-v3')
                self.assertEqual(list(events.queue)[-1][0],'error')
                app.run_job(source,'fake',events,'whisper-large-v3')
                self.assertEqual(list(events.queue)[-1][0],'done')
                self.assertEqual(calls,[0,1,1,2])
                output=next((base/'outputs').iterdir())
                result=json.loads((output/'transcription.json').read_text(encoding='utf-8'))
                self.assertEqual([s['start'] for s in result['segments']],[1,3,6])
                self.assertTrue((output/'transcript.txt').is_file())
                self.assertFalse(list((output/'chunks').glob('*.mp3')))
                app.run_job(source,'fake',events,'whisper-large-v3')
                self.assertEqual(calls,[0,1,1,2])

    def test_existing_translation_modes_and_missing_segment(self):
        for mode in ('日文：原文＋繁中翻譯','英文：原文＋繁中翻譯'):
            response={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(
                {'segments':[{'id':1,'text':'測試。','uncertain':''}]})}}]}
            with patch.object(app,'request',return_value=response):
                self.assertEqual(app.revise_segments([{'id':1,'text':'Test'}],'fake',mode)[0][0]['text'],'測試。')
            response['choices'][0]['message']['content']='{"segments":[]}'
            with patch.object(app,'request',return_value=response):
                with self.assertRaises(RuntimeError):
                    app.revise_segments([{'id':1,'text':'Test'}],'fake',mode)


if __name__=='__main__':
    unittest.main()
