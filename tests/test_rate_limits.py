import io
import json
import queue
import tempfile
import threading
import unittest
import urllib.error
from datetime import datetime, timezone
from email.message import Message
from pathlib import Path
from unittest.mock import patch

import groq_audio as app
from groq_limits import RateLimitController, limit_info, retry_seconds, seconds
from media_pipeline import Cancelled


def limited(message='Tokens per minute (TPM) reached. Please try again in 2s.',headers=None):
    values=Message()
    for key,value in (headers or {}).items(): values[key]=value
    return urllib.error.HTTPError('https://api.groq.com/openai/v1/chat/completions',429,'limited',values,
        io.BytesIO(json.dumps({'error':{'message':message,'code':'rate_limit_exceeded'}}).encode()))


class Response(io.BytesIO):
    def __init__(self):
        super().__init__(b'{"ok":true}')
        self.headers={'x-ratelimit-remaining-tokens':'2000','Authorization':'must-not-log'}


class LimitTests(unittest.TestCase):
    def test_preflight_waits_before_request_when_token_header_is_low(self):
        events=queue.Queue(); controller,clock=self.clock_controller(events=events)
        model='openai/gpt-oss-120b'
        controller.last_estimate[model]=2500
        controller.success({'x-ratelimit-limit-tokens':'8000','x-ratelimit-remaining-tokens':'300',
                            'x-ratelimit-reset-tokens':'30s'},model,{'total_tokens':1000})
        with patch.object(app.REQUEST_STATE,'controller',controller,create=True), \
             patch.object(app.urllib.request,'urlopen',return_value=Response()) as opener:
            self.assertTrue(app.request('chat/completions','fake',b'{}','application/json',
                model=model,estimated_tokens=2500)['ok'])
        self.assertEqual(opener.call_count,1)
        self.assertEqual(clock[0],31)
        self.assertTrue(any(isinstance(e,str) and '預先節流' in e for e in events.queue))

    def test_spacing_uses_usage_without_cached_tokens(self):
        controller,clock=self.clock_controller(); model='openai/gpt-oss-120b'
        controller.before(model,2500)
        controller.success({'x-ratelimit-limit-tokens':'8000','x-ratelimit-remaining-tokens':'7000'},model,
                           {'total_tokens':2000,'prompt_tokens_details':{'cached_tokens':1000}})
        controller.before(model,2500)
        self.assertAlmostEqual(clock[0],1000*60/5600)

    def test_cancel_during_proactive_wait_does_not_send_request(self):
        cancel=threading.Event(); model='openai/gpt-oss-120b'
        controller=RateLimitController(cancel=cancel,clock=lambda:0,wait=lambda _:cancel.set())
        controller.not_before[model]=30
        with patch.object(app.REQUEST_STATE,'controller',controller,create=True), \
             patch.object(app.urllib.request,'urlopen') as opener:
            with self.assertRaises(Cancelled):
                app.request('chat/completions','fake',b'{}','application/json',model=model,estimated_tokens=2000)
        opener.assert_not_called()

    def test_tpm_upgrade_billing_link_is_not_billing_failure(self):
        message=("Rate limit reached for model 'openai/gpt-oss-120b' in organization 'test-org' "
                 "service tier 'on_demand' on tokens per minute (TPM): Limit 8000, Used 6589, "
                 "Requested 1957. Please try again in 4.095s. Need more tokens? Upgrade to Dev Tier "
                 "today at https://console.groq.com/settings/billing")
        info=limit_info(limited(message),'fake','openai/gpt-oss-120b')
        self.assertFalse(info['request_cannot_fit'])
        self.assertFalse(info['daily_limit'])
        self.assertAlmostEqual(info['retry_seconds'],4.095)
        controller,clock=self.clock_controller()
        with patch.object(app.REQUEST_STATE,'controller',controller,create=True), \
             patch.object(app.urllib.request,'urlopen',side_effect=[limited(message),Response()]) as opener:
            self.assertTrue(app.request('chat/completions','fake',b'{}','application/json')['ok'])
        self.assertEqual(opener.call_count,2)
        self.assertEqual(clock[0],6)

    def test_actual_billing_failure_still_stops(self):
        for message in ('Billing hard limit reached. Please try again in 4s.',
                        'Payment required. Please try again in 4s.'):
            info=limit_info(limited(message),'fake','model')
            self.assertTrue(info['request_cannot_fit'])
            controller,clock=self.clock_controller()
            with self.assertRaises(RuntimeError): controller.limited(info,0)
            self.assertEqual(clock[0],0)

    def clock_controller(self,**kwargs):
        clock=[0.0]
        def wait(delay): clock[0]+=delay
        return RateLimitController(clock=lambda:clock[0],wait=wait,**kwargs),clock

    def test_duration_and_http_date(self):
        self.assertAlmostEqual(seconds('1m2.5s'),62.5)
        self.assertEqual(seconds('250ms'),.25)
        self.assertIsNone(seconds('nan'))
        self.assertIsNone(seconds('forever'))
        self.assertEqual(retry_seconds({'retry-after':'3'},'')[0],3)
        date='Wed, 09 Dec 2026 00:00:05 GMT'
        epoch=datetime(2026,12,9,tzinfo=timezone.utc).timestamp()
        self.assertEqual(retry_seconds({'retry-after':date},'',epoch)[0],5)

    def test_429_countdown_retries_only_failed_request(self):
        events=queue.Queue()
        with tempfile.TemporaryDirectory() as folder:
            controller,clock=self.clock_controller(events=events,folder=Path(folder))
            with patch.object(app.REQUEST_STATE,'controller',controller,create=True), \
                 patch.object(app.urllib.request,'urlopen',side_effect=[limited(headers={'Retry-After':'2'}),Response()]) as opener:
                result=app.request('chat/completions','fake',b'{}','application/json',model='test-model')
            self.assertTrue(result['ok']); self.assertEqual(opener.call_count,2)
            self.assertEqual(clock[0],3)
            self.assertTrue(any(isinstance(e,str) and '00:03' in e for e in events.queue))
            record=json.loads((Path(folder)/'rate_limit_events.jsonl').read_text())
            self.assertEqual(record['decision'],'auto_retry')
            quota=json.loads((Path(folder)/'last_rate_limits.json').read_text())
            self.assertNotIn('Authorization',str(quota))

    def test_daily_unknown_and_large_request_do_not_wait(self):
        for error in (limited('Tokens per day (TPD) limit reached',{'Retry-After':'2'}),
                      limited('Unknown rate limit'), limited('Request too large for model',{'Retry-After':'2'})):
            controller,clock=self.clock_controller()
            with patch.object(app.REQUEST_STATE,'controller',controller,create=True), \
                 patch.object(app.urllib.request,'urlopen',side_effect=error) as opener:
                with self.assertRaises(RuntimeError):
                    app.request('chat/completions','fake',b'{}','application/json')
            self.assertEqual(opener.call_count,1); self.assertEqual(clock[0],0)

    def test_cancel_during_countdown(self):
        cancel=threading.Event()
        def wait(_): cancel.set()
        controller=RateLimitController(cancel=cancel,clock=lambda:0,wait=wait)
        with patch.object(app.REQUEST_STATE,'controller',controller,create=True), \
             patch.object(app.urllib.request,'urlopen',side_effect=limited()) as opener:
            with self.assertRaises(Cancelled):
                app.request('chat/completions','fake',b'{}','application/json')
        self.assertEqual(opener.call_count,1)

    def test_limits_and_redaction(self):
        info=limit_info(limited('TPM reached for gsk_secret123. Please try again in 1s.',
            {'Retry-After':'1','Authorization':'secret'}),'gsk_secret123','model')
        self.assertNotIn('gsk_secret123',json.dumps(info))
        self.assertNotIn('authorization',info['headers'])
        controller,clock=self.clock_controller(max_retries=1,max_total_wait=3)
        controller.limited(info,0)
        with self.assertRaises(RuntimeError): controller.limited(info,1)
        self.assertEqual(clock[0],2)
        controller,clock=self.clock_controller(max_single_wait=1)
        info['retry_seconds']=2
        with self.assertRaises(RuntimeError): controller.limited(info,0)
        self.assertEqual(clock[0],0)

    def test_reset_header_is_used_for_matching_limit(self):
        self.assertEqual(retry_seconds({'x-ratelimit-reset-tokens':'7.66s'},'TPM exceeded')[0],7.66)
        self.assertEqual(retry_seconds({'x-ratelimit-remaining-requests':'0',
            'x-ratelimit-reset-requests':'2h'},'')[0],7200)

    def test_timeout_not_retried(self):
        controller,clock=self.clock_controller()
        with patch.object(app.REQUEST_STATE,'controller',controller,create=True), \
             patch.object(app.urllib.request,'urlopen',side_effect=TimeoutError()) as opener:
            with self.assertRaises(RuntimeError):
                app.request('chat/completions','fake',b'{}','application/json')
        self.assertEqual(opener.call_count,1)


if __name__=='__main__': unittest.main()
