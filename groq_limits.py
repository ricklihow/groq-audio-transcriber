"""Bounded, cancellable HTTP 429 handling. No credentials or request payloads logged."""
import json
import math
import re
import threading
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from media_pipeline import check_cancel, save_json

SAFE_HEADERS = ('retry-after', 'x-ratelimit-limit-requests', 'x-ratelimit-limit-tokens',
    'x-ratelimit-remaining-requests', 'x-ratelimit-remaining-tokens',
    'x-ratelimit-reset-requests', 'x-ratelimit-reset-tokens')


def seconds(value):
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip().lower()
    try:
        number = float(value)
        return max(0,number) if math.isfinite(number) else None
    except ValueError:
        pass
    matches = list(re.finditer(r'(\d+(?:\.\d+)?)\s*(ms|d|h|m|s)',value))
    if not matches or re.sub(r'(\d+(?:\.\d+)?)\s*(ms|d|h|m|s)', '', value).strip():
        return None
    factors={'ms':.001,'s':1,'m':60,'h':3600,'d':86400}
    number=sum(float(m[1])*factors[m[2]] for m in matches)
    return number if math.isfinite(number) else None


def retry_seconds(headers, message, now=None):
    retry=headers.get('retry-after')
    parsed=seconds(retry)
    if parsed is not None:
        return parsed,'Retry-After'
    if retry:
        try:
            date=parsedate_to_datetime(retry)
            if date.tzinfo is None:
                date=date.replace(tzinfo=timezone.utc)
            return max(0,date.timestamp()-(time.time() if now is None else now)),'Retry-After date'
        except (ValueError,TypeError,OverflowError):
            pass
    match=re.search(r'try again in\s+([\d.]+\s*(?:ms|[dhms])(?:\s*[\d.]+\s*(?:ms|[dhms]))*)', message,re.I)
    if match:
        parsed=seconds(match[1])
        if parsed is not None:
            return parsed,'Groq error message'
    if re.search(r'\bTPM\b|tokens per minute',message,re.I) or headers.get('x-ratelimit-remaining-tokens')=='0':
        return seconds(headers.get('x-ratelimit-reset-tokens')),'token reset header'
    if headers.get('x-ratelimit-remaining-requests')=='0':
        return seconds(headers.get('x-ratelimit-reset-requests')),'daily request reset header'
    return None,'not provided'


def limit_info(error, key, model):
    headers={str(k).lower():str(v) for k,v in error.headers.items() if str(k).lower() in SAFE_HEADERS} if error.headers else {}
    try:
        body=json.loads(error.read(65536).decode('utf-8',errors='replace'))
    except (ValueError,OSError):
        body={}
    value=body.get('error',{}) if isinstance(body,dict) else {}
    if not isinstance(value,dict):
        value={}
    def clean(item):
        text=str(item or '')
        if key:
            text=text.replace(key,'[REDACTED]')
        return re.sub(r'\bgsk_[A-Za-z0-9_-]+','[REDACTED]',text)[:1500]
    message=clean(value.get('message'))
    code=clean(value.get('code'))
    wait,source=retry_seconds(headers,message)
    daily=bool(re.search(r'\b(?:TPD|RPD|ASD)\b|per day|daily|每日|一天',message,re.I))
    # Groq appends an upgrade URL ending in /settings/billing even to ordinary
    # temporary TPM errors. A URL or the word "billing" is not a billing failure.
    classification_text=re.sub(r'https?://\S+','',message)
    blocked_codes={'insufficient_quota','billing_hard_limit_reached','billing_not_active','account_deactivated'}
    impossible=(code.lower() in blocked_codes or bool(re.search(
        r'request too large|reduce (?:your|the) message|insufficient[_ ]quota|'
        r'billing (?:hard )?limit (?:reached|exceeded)|payment required|billing is not active',
        classification_text,re.I)))
    return {'time_utc':datetime.now(timezone.utc).isoformat(),'status':429,'model':model,
            'message':message or 'Groq 未提供詳細限流原因。', 'code':code,
            'headers':{k:clean(v) for k,v in headers.items()},'retry_seconds':wait,
            'retry_source':source,'daily_limit':daily,'request_cannot_fit':impossible}


class RateLimitController:
    def __init__(self,events=None,cancel=None,folder=None,max_retries=5,max_single_wait=300,
                 max_total_wait=600,clock=None,wait=None,usage_mode=None):
        from usage_modes import USAGE_MODES, DEFAULT_USAGE
        self.usage_mode = usage_mode or DEFAULT_USAGE
        self.policy = USAGE_MODES[self.usage_mode]
        self.events,self.cancel,self.folder=events,cancel,folder
        self.max_retries,self.max_single_wait,self.max_total_wait=max_retries,max_single_wait,max_total_wait
        self.total_wait=0
        self.clock=clock or time.monotonic
        self.wait=wait or ((cancel or threading.Event()).wait)
        self.latest={}
        self.observed_at={}
        self.not_before={}
        self.last_estimate={}
        self.efficiency={}

    def before(self,model,estimate=0):
        """Conservative preflight pacing, not a claim of exact account quota."""
        if estimate<=0 or not model.startswith('openai/gpt-oss-'):
            return
        check_cancel(self.cancel)
        self.last_estimate[model]=estimate
        headers=self.latest.get(model,{}).get('headers',{})
        if headers.get('x-ratelimit-remaining-requests')=='0':
            raise RuntimeError('最近回應的每日請求剩餘數為0，已保留進度。請查看 Groq Limits／Usage。')
        delay=max(0,self.not_before.get(model,0)-self.clock())
        try:
            limit=float(headers['x-ratelimit-limit-tokens'])
            remaining=float(headers['x-ratelimit-remaining-tokens'])
            reset=seconds(headers.get('x-ratelimit-reset-tokens'))
            observed=self.observed_at[model]
            # Do not guess the token bucket's refill algorithm: when insufficient,
            # wait to the reported reset instead of assuming continuous refill.
            if remaining < estimate + max(256,limit*.1) and reset is not None:
                delay=max(delay,observed+reset+1-self.clock())
        except (KeyError,ValueError,TypeError):
            pass
        if delay>self.max_single_wait:
            raise RuntimeError('預估需等待超過5分鐘，已保留進度；請查看 Groq 額度後再開始。')
        if delay<=0:
            return
        deadline=self.clock()+delay
        while True:
            check_cancel(self.cancel)
            remaining=deadline-self.clock()
            if remaining<=0:
                break
            n=math.ceil(remaining)
            self.emit(f'{self.usage_mode}｜預先節流 {n//60:02d}:{n%60:02d}，下一批預估預算 {estimate} tokens；等待後自動繼續。可取消。')
            self.wait(min(1,remaining))
        check_cancel(self.cancel)

    def emit(self,value):
        if self.events is not None:
            self.events.put(value)

    def success(self,headers,model,usage=None):
        values={str(k).lower():str(v) for k,v in headers.items() if str(k).lower() in SAFE_HEADERS} if headers else {}
        if model.startswith('openai/gpt-oss-') and model in self.last_estimate:
            usage=usage if isinstance(usage,dict) else {}
            def number(value,default=0):
                return value if type(value) in (int,float) and math.isfinite(value) and value>=0 else default
            total=number(usage.get('total_tokens'),self.last_estimate[model])
            details=usage.get('prompt_tokens_details') or {}
            cached=number(details.get('cached_tokens')) if isinstance(details,dict) else 0
            try:
                limit=float(values.get('x-ratelimit-limit-tokens','8000'))
                if not math.isfinite(limit) or limit<=0: limit=8000
            except ValueError:
                limit=8000
            # Target 70% of reported TPM; fallback 8000 is conservative for the
            # original free-account test, not a provider-wide guarantee.
            self.not_before[model]=self.clock()+max(2,max(0,total-cached)*60/(limit*self.policy['fraction']))
            summary=self.efficiency.setdefault(model,{'new_requests':0,'prompt_tokens':0,
                'completion_tokens':0,'reasoning_tokens':0,'cached_tokens':0})
            summary['new_requests']+=1
            summary['prompt_tokens']+=number(usage.get('prompt_tokens'))
            summary['completion_tokens']+=number(usage.get('completion_tokens'))
            completion=usage.get('completion_tokens_details') or {}
            summary['reasoning_tokens']+=number(completion.get('reasoning_tokens')) if isinstance(completion,dict) else 0
            summary['cached_tokens']+=cached
            if self.folder:
                try:
                    save_json(self.folder/'token_efficiency.json',{'scope':'new successful requests in this run only',
                        'usage_mode':self.usage_mode, 'reasoning_effort':self.policy['reasoning'],
                        'tpm_target_fraction':self.policy['fraction'],'models':self.efficiency})
                except OSError:
                    pass
        if not values:
            return
        record={'time_utc':datetime.now(timezone.utc).isoformat(),'model':model,'headers':values}
        self.latest[model]=record
        self.observed_at[model]=self.clock()
        if self.folder:
            try:
                save_json(self.folder/'last_rate_limits.json',self.latest)
            except OSError:
                self.emit('限流標頭無法寫入，但本次 API 已成功，繼續處理。')
        self.emit(('quota',record))

    def limited(self,info,attempt):
        wait=info['retry_seconds']
        if info['daily_limit']:
            decision='偵測到每日額度限制，保留進度，請額度重置後再開始。'
        elif info['request_cannot_fit']:
            decision='請求大小或帳務限制不能靠等待解決，已停止並保留進度。'
        elif wait is None:
            decision='Groq 未提供可判定的等待時間，不盲目重試；請查看 Limits／Usage。'
        elif wait>self.max_single_wait:
            decision=f'需要等待超過 {self.max_single_wait} 秒，已停止並保留進度。'
        elif attempt>=self.max_retries:
            decision='已達本次請求的自動重試上限，已停止並保留進度。'
        elif self.total_wait+math.ceil(wait)+1>self.max_total_wait:
            decision='已達這次工作的自動等待總上限，已停止並保留進度。'
        else:
            decision='auto_retry'
        record=dict(info,decision=decision,retry_attempt=attempt+1)
        if self.folder:
            try:
                with (self.folder/'rate_limit_events.jsonl').open('a',encoding='utf-8') as stream:
                    stream.write(json.dumps(record,ensure_ascii=False)+'\n')
            except OSError:
                self.emit('無法寫入限流紀錄，詳細資訊仍可由視窗查看。')
        self.emit(('rate_limit',record))
        if decision!='auto_retry':
            raise RuntimeError(f"Groq HTTP 429｜{info['model']}\n{info['message']}\n{decision}")
        delay=math.ceil(wait)+1
        self.total_wait+=delay
        deadline=self.clock()+delay
        while True:
            check_cancel(self.cancel)
            remaining=deadline-self.clock()
            if remaining<=0:
                break
            n=math.ceil(remaining)
            self.emit(f"Groq 短期限流｜{info['model']}｜剩 {n//60:02d}:{n%60:02d} 後自動續跑（重試 {attempt+1}/{self.max_retries}）。可按取消。")
            self.wait(min(1,remaining))
        check_cancel(self.cancel)
        self.emit('等待結束，正在重送受限的請求；已完成批次不重送。')
