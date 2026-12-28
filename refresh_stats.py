"""Refresh the Atlas passport from public sources only. No personal access token."""
from datetime import date, timedelta, datetime, timezone
import html
import re
from pathlib import Path
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET
import argparse
import hashlib

ROOT=Path(__file__).resolve().parent
USER="faridahassanali"
RANK_URL=f"https://github-stats-extended.vercel.app/api?username={USER}&include_all_commits=true&show_icons=true"
GRAPH_URL=f"https://github.com/users/{USER}/contributions"
TROPHY_URL=f"https://github.com/{USER}?tab=achievements"
def get(url):
    with urlopen(Request(url,headers={"User-Agent":"CuriosityAtlas/1.0 (public profile stats)"}),timeout=25) as r:
        return r.read().decode("utf-8")
def parse_rank(s):
    root=ET.fromstring(s)
    result={}
    for e in root.iter():
        key=e.attrib.get("data-testid","")
        if key in {"level-rank-icon","commits","prs","contribs","stars","issues"}:
            result[key]="".join(e.itertext()).strip()
    if not re.fullmatch(r"[A-Z][+\-]?",result.get("level-rank-icon","")):
        raise ValueError("Rank is missing or invalid; existing badge retained")
    for k in ("commits","prs","contribs"):
        if not re.fullmatch(r"[0-9,.]+[kKmMbB]?",result.get(k,"")):
            raise ValueError(f"Missing public statistic {k}")
    return result
def parse_graph(s):
    tags=re.findall(r'<td\b[^>]*data-date="([^"]+)"[^>]*id="(contribution-day-component-[^"]+)"[^>]*data-level="([^"]+)"[^>]*>',s)
    tips=dict(re.findall(r'<tool-tip\b[^>]*for="(contribution-day-component-[^"]+)"[^>]*>(.*?)</tool-tip>',s,re.S))
    data={}
    for dt,key,level in tags:
        m=re.match(r'([\d,]+|No) contribution',html.unescape(tips.get(key,'')).strip())
        if not m:raise ValueError(f"Missing public count for {dt}")
        data[date.fromisoformat(dt)]=(0 if m[1]=='No' else int(m[1].replace(',','')),int(level))
    if len(data)<350:
        raise ValueError("Incomplete contribution graph")
    return dict(sorted(data.items()))
def parse_achievements(s):
    out={}
    # Each achievement anchor contains a public name and optional tier label.
    for match in re.finditer(r'<a\b[^>]*href="[^"]*achievement=([^"&]+)[^"]*"[^>]*>(.*?)</a>',s,re.S):
        key,body=match.groups()
        alt=re.search(r'alt="Achievement: ([^"]+)"',body)
        if not alt:continue
        tier=re.search(r'class="[^"]*achievement-tier-label[^"]*"[^>]*>\s*(x\d+)\s*<',body)
        out[key]=(html.unescape(alt[1]),tier[1].replace('x','×') if tier else '')
    if not out:
        raise ValueError("No verified public achievement badges found")
    return list(out.items())
INK='#24222C';PAPER='#FFF5DF';TEAL='#69DCC7';VIO='#BCA4F7';OR='#FF795B';YEL='#FFD568';BLUE='#8DBBFC';PINK='#FFB8C6'
def esc(v):return html.escape(str(v),quote=True)
def rect(x,y,w,h,fill=PAPER,r=9,stroke=INK,sw=2):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
def text(x,y,v,size=16,weight=700,anchor='start',fill=INK,mono=False):
    fam='ui-monospace,Consolas,monospace' if mono else 'Arial,Helvetica,sans-serif'
    return f'<text x="{x}" y="{y}" font-family="{fam}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}">{esc(v)}</text>'
def stamp(x,y,w,h,fill):
    return rect(x+4,y+4,w,h,INK,11)+rect(x,y,w,h,fill,11,INK,2.5)
def star(x,y,r,fill):
    return f'<path d="M{x} {y-r} L{x+r*.27} {y-r*.27} L{x+r} {y} L{x+r*.27} {y+r*.27} L{x} {y+r} L{x-r*.27} {y+r*.27} L{x-r} {y} L{x-r*.27} {y-r*.27}Z" fill="{fill}" stroke="{INK}" stroke-width="1.5"/>'
def generate(stats,graph,ach):
    dates=list(graph); first,last=dates[0],dates[-1]
    total=sum(n for n,l in graph.values());active=sum(n>0 for n,l in graph.values())
    longest=run=0
    for dt in dates:
        run=run+1 if graph[dt][0]>0 else 0
        longest=max(longest,run)
    # Current streak may continue through yesterday when today has no contribution.
    look=last
    if graph[last][0]==0:look-=timedelta(days=1)
    current=0
    while look in graph and graph[look][0]>0:current+=1;look-=timedelta(days=1)
    nbadges=len(ach)
    H=472+max(0,nbadges-2)*58
    a=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 {H}" width="1120" height="{H}" role="img" aria-labelledby="title desc"><title id="title">Explorer passport: public GitHub activity</title><desc id="desc">{esc(stats["level-rank-icon"])} third-party rank estimate, {total} visible contributions in the last year, {active} active days, {nbadges} public GitHub achievements.</desc>']
    a.append(rect(2,2,1116,H-4,PAPER,20,INK,4))
    a.append(text(27,33,'EXPLORER PASSPORT  /  ACTIVITY LOG',17,700,mono=True))
    a.append(text(1090,33,'PUBLIC DATA  •  '+last.isoformat(),13,400,'end',mono=True))
    a.append('<path d="M26 46 H1094" stroke="#24222C" stroke-width="2"/>')
    # paper stamp left, numeric cards right
    a.append(stamp(28,63,216,144,YEL));a.append(text(45,87,'RANK ESTIMATE',15,700,mono=True))
    a.append(text(136,145,stats['level-rank-icon'],55,700,'middle'));a.append(text(136,177,'GitHub Stats Extended',15,400,'middle'))
    a.append(text(136,194,'Not an official GitHub rank',11,400,'middle'))
    for x,w,c,value,label in [(262,186,TEAL,stats['commits'],'Public commits'),(467,186,VIO,stats['prs'],'Pull requests'),(672,186,OR,str(total),'Visible contributions'),(877,214,BLUE,str(active),'Active days')]:
        a.append(stamp(x,63,w,144,c));a.append(text(x+w/2,135,value,43,700,'middle'));a.append(text(x+w/2,164,label,15,700,'middle'))
        if label in ('Visible contributions','Active days'):a.append(text(x+w/2,185,'Last 12 months',12,400,'middle'))
        else:a.append(text(x+w/2,185,'Public stats provider',12,400,'middle'))
    a.append(text(28,237,'TRAIL MAP / LAST 12 MONTHS',18,700,mono=True))
    a.append(text(760,237,'PUBLIC ACHIEVEMENTS',18,700,mono=True))
    # graph columns by Sunday-based calendar weeks. Dynamic spacing scaled to actual date range.
    start=first-timedelta(days=(first.weekday()+1)%7)
    cols=((last-start).days//7)+1;step=min(13,688/cols)
    x0=30;y0=272; pal=['#EADFCC','#BCA4F7','#8DBBFC','#69DCC7','#FF795B']
    prev=None
    for dt,(count,lev) in graph.items():
        offset=(dt-start).days;col,row=divmod(offset,7);x=x0+col*step;y=y0+row*step
        a.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{step-2:.2f}" height="{step-2:.2f}" rx="2" fill="{pal[max(0,min(4,lev))]}"><title>{esc(dt)}: {count} contributions</title></rect>')
        if dt.month!=prev and row==0 and not (dt.month==first.month and dt==first and first.day>20):
            a.append(text(x,262,dt.strftime('%b'),10,400));prev=dt.month
    a.append(text(30,381,'Less',12,400))
    for j,c in enumerate(pal):a.append(rect(64+j*16,370,12,12,c,2,INK,0))
    a.append(text(148,381,'More',12,400))
    a.append(text(30,413,f'{current} day current streak',15,700))
    a.append(text(260,413,f'{longest} day longest streak',15,700))
    a.append(text(30,437,'Graph and streaks use the public profile calendar, not private repository details.',12,400))
    # Actual native achievements, represented as original map stamps, not invented awards.
    for i,(key,(name,tier)) in enumerate(ach):
        yy=254+58*i;w=330
        a.append(stamp(759,yy,w,48, [PINK,TEAL,YEL,VIO,BLUE,OR][i%6]))
        a.append(star(784,yy+24,13,YEL))
        a.append(text(807,yy+29,name+('  '+tier if tier else ''),19,700))
    a.append(text(762,254+58*nbadges+14,'Verified on GitHub profile',12,400))
    a.append('</svg>');return '\n'.join(a)
def main():
    p=argparse.ArgumentParser();p.add_argument('--local-dir',type=Path,help='Read captured public responses for preview; default refreshes live.')
    args=p.parse_args()
    if args.local_dir:
        s=(args.local_dir/'rank.svg').read_text();g=(args.local_dir/'contributions.html').read_text();a=(args.local_dir/'achievements.html').read_text()
    else:
        s=get(RANK_URL);g=get(GRAPH_URL);a=get(TROPHY_URL)
    stats=parse_rank(s);graph=parse_graph(g);ach=parse_achievements(a)
    out=generate(stats,graph,ach)
    ET.fromstring(out)
    # Give each generated image a content-addressed URL so browsers and GitHub's
    # image caches never reuse an old passport after a data change.
    data=out.encode('utf-8')
    key=hashlib.sha1(b'blob '+str(len(data)).encode('ascii')+b'\x00'+data).hexdigest()[:12]
    assets=ROOT/'assets'
    dest=assets/'passport.svg'
    versioned=assets/f'passport-{key}.svg'
    readme=ROOT/'README.md'
    text=readme.read_text(encoding='utf-8')
    updated,count=re.subn(r'src="assets/passport(?:-[0-9a-f]{12})?\.svg"',
                          f'src="assets/{versioned.name}"',text)
    if count!=1:
        raise ValueError("Expected exactly one passport image in README; old version retained")
    for target in (dest,versioned):
        tmp=target.with_suffix('.tmp');tmp.write_bytes(data);tmp.replace(target)
    tmp=readme.with_suffix('.tmp');tmp.write_text(updated,encoding='utf-8');tmp.replace(readme)
    for stale in assets.glob('passport-*.svg'):
        if stale!=versioned and re.fullmatch(r'passport-[0-9a-f]{12}\.svg',stale.name):
            stale.unlink()
    print('Updated passport:', stats['level-rank-icon'],sum(x[0] for x in graph.values()),[v for k,v in ach])
if __name__=='__main__':main()
