"""Remove old releases only after verifying the requested retained ZIP."""
import argparse
import hashlib
import json
import subprocess
import urllib.request
from pathlib import Path


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--keep',required=True)
    parser.add_argument('--zip',required=True,type=Path)
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--allow-public',action='store_true')
    args=parser.parse_args()
    credential=subprocess.run(['git','credential','fill'],input='protocol=https\nhost=github.com\n\n',capture_output=True,text=True,check=True)
    token=dict(line.split('=',1) for line in credential.stdout.splitlines() if '=' in line)['password']
    base='https://api.github.com/repos/ricklihow/groq-audio-transcriber'
    def api(path,method='GET'):
        request=urllib.request.Request(base+path,method=method,headers={'Authorization':'Bearer '+token,
            'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','User-Agent':'GroqAudio-Release-Cleanup'})
        with urllib.request.urlopen(request,timeout=90) as response:
            data=response.read()
            return json.loads(data) if data else None
    if not api('')['private'] and not args.allow_public: raise RuntimeError('Public repository requires explicit authorization')
    keep=api('/releases/tags/'+args.keep)
    if keep['draft']: raise RuntimeError('Retained release must be published')
    expected='GroqAudio-'+args.keep+'-windows-x64.zip'
    asset=next(a for a in keep['assets'] if a['name']==expected)
    if asset['size']!=args.zip.stat().st_size or asset.get('digest')!='sha256:'+hashlib.sha256(args.zip.read_bytes()).hexdigest():
        raise RuntimeError('Retained asset checksum mismatch')
    if '/'+args.keep+'/' not in asset['browser_download_url']: raise RuntimeError('Download URL not finalized')
    releases=[];page=1
    while True:
        items=api(f'/releases?per_page=100&page={page}');releases.extend(items)
        if len(items)<100: break
        page+=1
    old=[r for r in releases if r['id']!=keep['id']]
    if any(r['created_at']>keep['created_at'] for r in old): raise RuntimeError('Unexpected newer release; refusing cleanup')
    removed=[]
    for release in old:
        if args.apply: api('/releases/'+str(release['id']),'DELETE')
        removed.append(release['tag_name'])
    remaining=api('/releases?per_page=100')
    if args.apply and [r['id'] for r in remaining]!=[keep['id']]: raise RuntimeError('Release cleanup verification failed')
    print(json.dumps({'applied':args.apply,'removed_releases':removed,'remaining':[r['tag_name'] for r in remaining],
        'release':keep['html_url'],'download':asset['browser_download_url'],'sha256':asset['digest']},ensure_ascii=True))


if __name__=='__main__':
    try: main()
    except Exception as exc:
        print('Release cleanup failed: '+type(exc).__name__+'; no credentials printed')
        raise SystemExit(1)
