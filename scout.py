"""ClaimCheck: a local, read-only GitHub bounty triage agent for Sprites 2."""
import datetime as dt, html, json, os, re, subprocess, sys
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def connect():
    cfg=json.loads(subprocess.check_output(['sprite-env','connectors','find','github'],timeout=12))
    if cfg.get('match')!='connected':
        raise RuntimeError('GitHub connector not connected')
    root=cfg['connector']['gateway_base_url'].rstrip('/')
    if urlsplit(root).scheme not in ('https','http'):
        raise ValueError('Invalid gateway')
    def get(path, **params):
        req=Request(root+path+'?'+urlencode(params), headers={'Accept':'application/vnd.github+json','User-Agent':'ClaimCheck'})
        with build_opener(NoRedirect()).open(req,timeout=15) as f:
            return json.loads(f.read(8000000))
    return get

def parse(url):
    m=re.fullmatch(r'https://github.com/([\w.-]+/[\w.-]+)/issues/(\d+)',url)
    if not m or any(x in ('.','..') for x in m[1].split('/')):
        raise ValueError('Not a GitHub issue')
    return m[1],int(m[2])

def eligible_source(url):
    repo,_=parse(url)
    return repo.lower().split('/')[-1] not in {
        'bounty-bot','bounty-board','bounty-plaza','sn-monetization-runtime',
        'floky-board','awesome-agent-bounties','oss-bot-trap-benchmark'}

def inspect(get,url,user):
    repo,num=parse(url)
    path=f'/repos/{repo}/issues/{num}'
    if get('/repos/'+repo).get('private', True):raise ValueError('Not public')
    i=get(path)
    if i.get('repository',{}).get('private') or i.get('pull_request'):
        raise ValueError('Unsupported issue')
    count=i['comments']
    comments=get(path+'/comments',per_page=100) if count else []
    bodies='\n'.join(c.get('body') or '' for c in comments)
    title=i['title']
    body=title+'\n'+(i.get('body') or '')
    money=re.search(r'(?:USD\s*|\$)(\d[\d,]*(?:\.\d+)?)\b',body,re.I)
    amount=float(money[1].replace(',','')) if money else None
    search=get('/search/issues',q=f'repo:{repo} is:pr "#{num}" in:title,body',per_page=10)
    pr=next((p['number'] for p in search['items'] if re.search(rf'#{num}\b',p['title']+' '+(p.get('body') or ''))),None)
    return dict(url=url,title=title,state=i['state'],comments=count,assigned=bool(i.get('assignees')),
        mine=any(c['user']['login'].lower()==user.lower() for c in comments),
        claim=bool(re.search(r'claim|take this|assign|submitted|taking this|working on',bodies+' '+title,re.I)),
        cancel=bool(re.search(r'cancelled funding|not funded|not yet funded|unfunded|withdrawn|already paid',body+' '+bodies,re.I)),
        pr=pr,amount=amount,source='Unverified text',note='',
        uncertain=count!=len(comments) or search.get('incomplete_results') or search['total_count']>len(search['items']),
        proposal=bool(re.search(r'proposal|request for bounty|bounty request|deposit required|entry fee|pay to enter',title+' '+body[:600],re.I)))
def status(r):
    if r.get('cancel') or r['state']!='open':return 'Skip','Closed or funding unavailable'
    if r['mine']:return 'Watch','Your account commented'
    if not eligible_source(r['url']):return 'Skip','Reposted listing'
    if r['assigned'] or r['claim'] or r['pr']:return 'Skip','Assignment, claim or PR found'
    if r.get('proposal') or r.get('uncertain') or r['comments']:return 'Review','Check discussion and funding'
    if (r['amount'] or 0)<50:return 'Skip','Below $50 or amount missing'
    return 'Check first','Verify owner, funding, fee and eligibility'
def dashboard(rows,stamp,errors=0):
    esc=html.escape
    order=['Check first','Watch','Review','Skip']
    cards=[]
    for r in sorted(rows,key=lambda r:(order.index(status(r)[0]),-(r['amount'] or 0))):
        repo,num=parse(r['url'])
        label,why=status(r)
        pr=(' · PR #'+str(int(r['pr']))) if r['pr'] else ''
        price=('$'+format(r['amount'],'g')) if r['amount'] is not None else '—'
        link=esc(r['title']) if repo=='example/tasks' else f'<a href="{esc(r["url"])}" rel="noreferrer">{esc(r["title"])}</a>'
        cards.append(f"""<article data-state="{label}"><div><b class="s{order.index(label)}">{label}</b> {esc(repo)} · #{num}</div>
        <strong>{price}</strong><h2>{link}</h2>
        <p>{esc(r.get('note') or why)} · {r['comments']} comments{pr} · {esc(r['source'])}</p></article>""")
    counts=''.join(f'<button type="button" data-state="{k}">{sum(status(r)[0]==k for r in rows)} {k}</button>' for k in order)
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ClaimCheck • GitHub field notes</title><style>
body{{margin:5vh auto;background:#faf8f1;color:#142c32;max-width:850px;padding:0 5vw;font:16px/1.45 system-ui}}
h1{{font: bold 46px Georgia;margin:.3em 0}}h2{{font-size:18px;margin:.6em 0;overflow-wrap:anywhere}}a{{color:#143b48;text-decoration-thickness:1px;text-underline-offset:4px}}
article{{border-top:1px solid #bdc8c4;padding:18px 0}}strong{{float:right;font-size:23px;padding-left:15px}}
div,p,small{{font-size:13px;color:#4b6161}}b{{color:#873a20;margin-right:8px}}.s0,.s1{{color:#006856}}
nav{{display:flex;gap:1em;flex-wrap:wrap;background:#123941;color:white;padding:14px;margin:18px 0}}
button{{background:transparent;border:1px solid #b1dcd9;color:white;padding:7px;cursor:pointer}}button:hover,button[aria-pressed=true]{{background:#d9fff2;color:#153d42}}</style><main><small>OPEN SOURCE / PERSONAL AGENT &nbsp; · &nbsp; {esc(stamp)}</small><h1>ClaimCheck</h1>
Scan for competition before writing code. Amounts are leads, never income. <nav><button data-state="">All</button>{counts}</nav>
{errors} checks failed or incomplete. No automatic claims. Verify live details before acting.
{''.join(cards)}</main><script>
for(const b of document.querySelectorAll('button'))b.onclick=()=>{{
 for(const item of document.querySelectorAll('article'))item.hidden=!!b.dataset.state&&item.dataset.state!==b.dataset.state;
 for(const x of document.querySelectorAll('button'))x.setAttribute('aria-pressed',String(x===b));
}};
</script></html>"""
def main():
    sample='--sample' in sys.argv
    failed=0
    if sample:
        rows=json.loads(Path('sample.json').read_text())
        stamp='Demo • fictional examples'
    else:
        get=connect()
        user=os.environ.get('GH_HANDLE','')
        hits=get('/search/issues',q='is:public is:issue is:open archived:false no:assignee comments:0..1 label:bounty',sort='created',order='desc',per_page=100)
        watch=json.loads(Path('watch.json').read_text()) if Path('watch.json').exists() else []
        urls=[r['url'] for r in watch if r['mine']]+[i['html_url'] for i in hits['items'] if eligible_source(i['html_url'])][:12]
        rows=[]
        for url in dict.fromkeys(urls):
            try:rows.append(inspect(get,url,user))
            except Exception as e:
                failed+=1
                print('Skipped',url,type(e).__name__,file=sys.stderr)
        if not rows:raise RuntimeError('No verified response, preserving previous output')
        stamp=dt.datetime.now(dt.timezone.utc).isoformat(timespec='minutes')
    target=Path('demo.html' if sample else 'report.html')
    target.write_text(dashboard(rows,stamp,failed+sum(bool(r.get('uncertain')) for r in rows)))
    print(target,len(rows),'issues')
if __name__=='__main__':main()
