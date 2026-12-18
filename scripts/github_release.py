"""Publish an explicitly authorized GitHub prerelease with existing Git credentials.

Never print credentials; only explicit asset paths are uploaded. Draft first,
verify asset sizes/SHA-256, then publish. Existing assets are never overwritten.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--repo',required=True)
    parser.add_argument('--tag',required=True)
    parser.add_argument('--title',required=True)
    parser.add_argument('--notes',required=True,type=Path)
    parser.add_argument('--asset',action='append',required=True,help='LOCAL_PATH=REMOTE_NAME')
    parser.add_argument('--allow-public',action='store_true',help='Explicit authorization to publish to a public repository')
    args=parser.parse_args()
    commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    if subprocess.check_output(['git','status','--porcelain','--untracked-files=no'],text=True).strip():
        raise RuntimeError('Working tree must be clean before publishing')
    credentials=subprocess.run(['git','credential','fill'],input='protocol=https\nhost=github.com\n\n',
        capture_output=True,text=True,check=True)
    fields=dict(line.split('=',1) for line in credentials.stdout.splitlines() if '=' in line)
    token=fields.get('password')
    if not token: raise RuntimeError('Git credential unavailable')
    def api(url,method='GET',data=None,content_type='application/json',length=None):
        if not url.startswith(('https://api.github.com/','https://uploads.github.com/')):
            raise RuntimeError('Unexpected GitHub API host')
        headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json',
            'X-GitHub-Api-Version':'2022-11-28','Content-Type':content_type,'User-Agent':'GroqAudio-Release'}
        if length is not None: headers['Content-Length']=str(length)
        with urllib.request.urlopen(urllib.request.Request(url,data=data,method=method,headers=headers),timeout=600) as response:
            return json.load(response)
    base='https://api.github.com/repos/'+args.repo
    repo=api(base)
    if not repo['private'] and not args.allow_public: raise RuntimeError('Public repository requires explicit --allow-public authorization')
    remote=api(base+'/git/ref/heads/main')['object']['sha']
    if remote!=commit: raise RuntimeError('Remote main does not match local HEAD')
    try:
        release=api(base+'/releases/tags/'+urllib.parse.quote(args.tag,safe=''))
    except urllib.error.HTTPError as exc:
        if exc.code!=404: raise
        release=api(base+'/releases','POST',json.dumps({'tag_name':args.tag,'target_commitish':commit,
            'name':args.title,'body':args.notes.read_text(encoding='utf-8'),'draft':True,
            'prerelease':True}).encode())
    existing={a['name']:a for a in api(base+f"/releases/{release['id']}/assets")}
    expected={}
    for value in args.asset:
        local,name=value.rsplit('=',1)
        path=Path(local)
        hasher=hashlib.sha256()
        with path.open('rb') as stream:
            for chunk in iter(lambda:stream.read(1024*1024),b''): hasher.update(chunk)
        digest=hasher.hexdigest()
        expected[name]=(path.stat().st_size,'sha256:'+digest)
        if name in existing:
            asset=existing[name]
            if (asset['size'],asset.get('digest'))!=expected[name]:
                raise RuntimeError('Existing release asset differs: '+name)
            continue
        print('Uploading '+name,flush=True)
        url=release['upload_url'].split('{',1)[0]+'?name='+urllib.parse.quote(name)
        content_type='application/zip' if name.endswith('.zip') else 'text/plain'
        with path.open('rb') as stream:
            api(url,'POST',stream,content_type,path.stat().st_size)
    verified={a['name']:a for a in api(base+f"/releases/{release['id']}/assets")}
    for name,pair in expected.items():
        if name not in verified or (verified[name]['size'],verified[name].get('digest'))!=pair:
            raise RuntimeError('Asset verification failed: '+name)
    release=api(base+f"/releases/{release['id']}",'PATCH',json.dumps({'draft':False,'prerelease':True,
        'name':args.title,'body':args.notes.read_text(encoding='utf-8'),'make_latest':'false'}).encode())
    print(json.dumps({'release':release['html_url'],'private':repo['private'],'draft':release['draft'],
        'assets':[{'name':name,'size':pair[0],'download':verified[name]['browser_download_url']} for name,pair in expected.items()]},ensure_ascii=False))


if __name__=='__main__':
    try: main()
    except urllib.error.HTTPError as exc:
        print('GitHub API HTTP '+str(exc.code)+'; credentials omitted',file=sys.stderr);sys.exit(1)
    except Exception as exc:
        print('Release operation failed: '+type(exc).__name__+' '+str(exc),file=sys.stderr);sys.exit(1)
