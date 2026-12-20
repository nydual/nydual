"""Generate original anime-inspired SVG panels from public GitHub data.

No third-party packages or personal access token needed. Run --preview for
a truthful placeholder (the calendar is unavailable, never invented).
"""
import argparse
import html
import json
import math
import os
import random
import re
import urllib.error
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path

USER = "nydual"
OUT = Path(__file__).resolve().parents[1] / "assets" / "observatory"
API = "https://api.github.com"
BG, INK, MUTED, MOSS, AMBER, TEAL, LAV = (
    "#101c24", "#f1e8d0", "#b4c6be", "#a1bc89", "#edc17d", "#72bea8", "#b9b2db"
)
LEVEL = ["#243b3e", "#4d7162", "#71957a", "#abc18a", "#efd08a"]
TOKEN = os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
# Renamed, licensed Latin WOFF subsets keep the artwork's typography portable.
FONT_DATA = json.loads(Path(__file__).with_name("profile_fonts.json").read_text(encoding="utf-8"))
def embedded_font(key, family, weight):
    return (f"@font-face{{font-family:'{family}';font-style:normal;font-weight:{weight};"
            f"src:url(data:font/woff;base64,{FONT_DATA[key]}) format('woff');font-display:swap;}}")
FONT_CSS = "".join([
    embedded_font("display", "Journal Display", 700),
    embedded_font("regular", "Journal Sans", 400),
    embedded_font("bold", "Journal Sans", 700),
    embedded_font("mono", "Journal Mono", 400),
])
PROJECTS = [
    ("finsight", "FinSight", "Financial report Q&A", "RAG · LLM evaluation · Python", "rag", "RAG-Financial-Analyst"),
    ("canada", "Cost of living", "Rent, CPI & inflation in Canada", "Statistics · EDA · Streamlit", "chart", "Canadian-Cost-of-Living"),
    ("sentiment", "Sentiment analysis", "AI-powered text analytics", "NLP · React · Visualization", "text", "Sentiment-Analysis-Dashboard"),
]

def esc(s):
    return html.escape(str(s), quote=True)

def call(url, payload=None, token=TOKEN, accept="application/json"):
    headers = {"User-Agent": "nydual-research-profile", "Accept": accept}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=json.dumps(payload).encode() if payload else None, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as rsp:
        body = rsp.read().decode()
    return json.loads(body) if accept == "application/json" else body

class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells, self.labels = {}, {}
        self.label_id, self.label_text = None, []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("data-date") and "data-level" in attrs and attrs.get("id"):
            self.cells[attrs["id"]] = (attrs["data-date"], int(attrs["data-level"]))
        if tag == "tool-tip" and attrs.get("for"):
            self.label_id, self.label_text = attrs["for"], []
    def handle_data(self, data):
        if self.label_id:
            self.label_text.append(data)
    def handle_endtag(self, tag):
        if tag == "tool-tip" and self.label_id:
            match = re.search(r"(No|[\d,]+) contributions?\b", " ".join(self.label_text), re.I)
            if match:
                value = match.group(1)
                self.labels[self.label_id] = 0 if value.lower() == "no" else int(value.replace(",", ""))
            self.label_id = None

def calendar():
    levels = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2,
              "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
    if TOKEN:
        try:
            query = """query($login:String!){ user(login:$login){ contributionsCollection {
              contributionCalendar { weeks { contributionDays { date contributionCount contributionLevel } } }
            } } }"""
            res = call(API + "/graphql", {"query": query, "variables": {"login": USER}})
            cal = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]
            days = [(date.fromisoformat(d["date"]), d["contributionCount"], levels[d["contributionLevel"]])
                    for week in cal["weeks"] for d in week["contributionDays"]]
            if days:
                return sorted(days)
        except Exception as exc:
            print("GraphQL calendar unavailable; trying public calendar:", type(exc).__name__)
    # Public GitHub HTML fallback; deliberately refuse to interpret unknown counts as zero.
    p = CalendarParser()
    p.feed(call("https://github.com/users/" + USER + "/contributions", token=None, accept="text/html"))
    if not p.cells or not all(k in p.labels for k in p.cells):
        raise RuntimeError("GitHub public contribution calendar could not be parsed")
    return sorted((date.fromisoformat(d), p.labels[k], level) for k, (d, level) in p.cells.items())

def public_repos():
    repos = []
    for page in range(1, 11):
        chunk = call(f"{API}/users/{USER}/repos?type=owner&per_page=100&page={page}", token=TOKEN)
        repos.extend(r for r in chunk if not r.get("private") and not r.get("fork") and r["name"] != USER and not r.get("archived"))
        if len(chunk) < 100:
            break
    return repos

def svg(w, h, title, description, parts, style=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc">'
            f'<title id="title">{esc(title)}</title><desc id="desc">{esc(description)}</desc>'
            '<defs><linearGradient id="night" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#172d39"/>'
            '<stop offset=".58" stop-color="#3b5755"/><stop offset="1" stop-color="#152b2e"/></linearGradient>'
            '<radialGradient id="moon"><stop stop-color="#f3dca5" stop-opacity=".25"/><stop offset="1" stop-color="#f3dca5" stop-opacity="0"/></radialGradient>'
            '<linearGradient id="card" x1="0" x2="1" y1="0" y2="1"><stop stop-color="#1c3439"/><stop offset="1" stop-color="#111f28"/></linearGradient>'
            '</defs><style>'+FONT_CSS+
            "text{font-family:'Journal Sans','IBM Plex Sans',system-ui,sans-serif}"
            ".display{font-family:'Journal Display',Fraunces,Georgia,serif;font-weight:700;letter-spacing:.1px}"
            ".mono{font-family:'Journal Mono','IBM Plex Mono',ui-monospace,Consolas,monospace;font-variant-numeric:tabular-nums}"
            '@keyframes shimmer{0%,100%{opacity:.65}50%{opacity:1}}'
            '.glow{animation:shimmer 4s ease-in-out infinite}'
            '@keyframes drift{0%,100%{transform:translate(0,0)}50%{transform:translate(6px,-3px)}}'
            '.drift{animation:drift 10s ease-in-out infinite}'
            '@media(prefers-reduced-motion:reduce){.glow,.drift{animation:none}}'
            +style+'</style>'+''.join(parts)+'</svg>')

def txt(x, y, s, size=14, fill=INK, weight=400, anchor="start", cls=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}" class="{cls}">{esc(s)}</text>'

def rect(x, y, w, h, fill, rx=0, **attrs):
    extra = " ".join(f'{k.rstrip("_").replace("_","-")}="{esc(v)}"' for k,v in attrs.items())
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" {extra}/>'

def poly(points, fill, **attrs):
    extra = " ".join(f'{k.rstrip("_").replace("_","-")}="{esc(v)}"' for k,v in attrs.items())
    return f'<polygon points="{" ".join(f"{x:.2f},{y:.2f}" for x,y in points)}" fill="{fill}" {extra}/>'

def circle(x,y,r,fill,**attrs):
    extra = " ".join(f'{k.rstrip("_").replace("_","-")}="{esc(v)}"' for k,v in attrs.items())
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" {extra}/>'

def tree(x,y,s=1, dark=False):
    green = "#203e3c" if dark else "#406659"
    return (rect(x-1.5*s,y-16*s,3*s,16*s,"#6b5944")+
            poly([(x,y-43*s),(x-10*s,y-23*s),(x-5*s,y-23*s),(x-14*s,y-8*s),(x+14*s,y-8*s),
                  (x+5*s,y-23*s),(x+10*s,y-23*s)],green)+
            poly([(x,y-40*s),(x,y-12*s),(x+12*s,y-8*s),(x+5*s,y-23*s),(x+9*s,y-23*s)],"#304f48"))

def city(days):
    w,h=960,500
    p=[rect(0,0,w,h,"#101d26",19),rect(12,12,936,378,"url(#night)",12)]
    seed=random.Random(27)
    p += [circle(781,116,100,"url(#moon)"),circle(781,116,39,"#e4d4a4"),circle(769,104,39,"#29434a")]
    for _ in range(58):
        x,y=seed.randint(20,938),seed.randint(20,166)
        p.append(circle(x,y,seed.choice([.6,.9,1.2]),"#d7e4c7",opacity=seed.choice([.25,.45,.7]),class_="glow"))
    p += [
        '<path d="M12 202 Q87 140 170 185 T320 165 Q412 112 502 178 T680 159 Q802 107 948 190 V390 H12Z" fill="#405f5f"/>',
        '<path d="M12 245 Q88 192 179 226 T326 218 Q448 167 536 228 T718 214 Q835 160 948 236 V390 H12Z" fill="#31534e"/>',
        '<path d="M12 284 Q113 236 229 260 T410 251 T600 271 T772 244 Q854 228 948 264 V390 H12Z" fill="#25433e"/>',
        '<path d="M12 343 Q166 311 294 345 T537 340 Q737 316 948 349 V390 H12Z" fill="#182f32"/>',
        '<path d="M36 365 Q241 339 460 363 T924 360" stroke="#6e9d99" stroke-width="2" fill="none" opacity=".45"/>',
        txt(32,50,"Contribution village",31,INK,700,cls="display"),
        txt(34,72,"A year of building, one little home at a time.",13,"#e4e5ce"),
    ]
    # Calendar: one cell per actual date; one cottage per active day. 
    # Vertically ordered painter's algorithm ensures foreground buildings overlay distant ones.
    if days:
        first=days[0][0]-timedelta(days=(days[0][0].weekday()+1)%7)
        entries=[((d-first).days//7,(d-first).days%7,d,n,l) for d,n,l in days]
        weeks=max(a for a,_,_,_,_ in entries)+1
    else:
        entries=[];weeks=53
    def pt(week, day):
        return 62+week*14+day*15, 172+week*.75+day*19
    ground=[pt(-.8,-.8),pt(weeks,-.8),pt(weeks,7),pt(-.8,7)]
    p.append(poly([(x,y+12) for x,y in ground],"#152b2b"))
    p.append(poly(ground,"#354c42",stroke="#91a78a",stroke_width=".6"))
    for a,b,d,n,l in sorted(entries,key=lambda e: pt(e[0],e[1])[1]):
        x,y=pt(a,b)
        tile=[(x,y),(x+12,y+.6),(x+25,y+15.5),(x+13,y+15)]
        p.append(f'<g><title>{d.isoformat()}: {n} contribution{"s" if n!=1 else ""}</title>')
        p.append(poly(tile,LEVEL[l] if l else "#2c4440",opacity=".84",stroke="#172f30",stroke_width=".6"))
        if n:
            bx=x+8; by=y+13
            bh=9+min(46,round(8*math.sqrt(n))) 
            # Small handmade cottage; varying roof and window color maps intensity.
            wall=LEVEL[l]; side="#3e6255" if l<3 else "#6d8b68"; roof="#263d3c" if l<3 else "#765e48"
            p.append(poly([(bx,by),(bx+9,by+.5),(bx+9,by-bh+.5),(bx,by-bh)],wall))
            p.append(poly([(bx+9,by+.5),(bx+14,by-4),(bx+14,by-bh-4),(bx+9,by-bh+.5)],side))
            p.append(poly([(bx-1,by-bh),(bx+4.5,by-bh-6),(bx+10,by-bh),(bx+9,by-bh+1),(bx,by-bh+1)],roof))
            p.append(poly([(bx+4.5,by-bh-6),(bx+9.5,by-bh-10),(bx+15,by-bh-4),(bx+10,by-bh)],"#43584a"))
            p.append(rect(bx+2,by-bh+4,2.6,4.2,"#f6d893",.5,opacity=".9",class_="glow",style=f"animation-delay:{(a+b)%8/2}s"))
            if bh>=28:
                p.append(rect(bx+5.4,by-bh+12,2.2,4,"#ecc078",.4))
        p.append('</g>')
    if not days:
        p.extend([txt(480,240,"Awaiting the first calendar refresh",21,INK,600,"middle"),
                  txt(480,262,"No contribution counts have been estimated.",13,MUTED,400,"middle")])
    # Foreground trees and fireflies frame the calendar, never obscuring data.
    for x,y,s in [(27,349,.9),(49,368,1.1),(82,377,.7),(884,371,1.1),(919,364,.9),(938,381,1.2)]:
        p.append(tree(x,y,s))
    for x,y in [(115,365),(201,370),(764,362),(844,371),(35,286),(914,291)]:
        p.append(circle(x,y,1.8,AMBER,class_="glow"))
    p.append(rect(12,395,936,93,"#14262e",12,stroke="#344a45",stroke_width=1))
    if days:
        total=sum(n for _,n,_ in days);active=sum(n>0 for _,n,_ in days); peak=max(n for _,n,_ in days)
        best=run=0; prev=None
        for d,n,_ in days:
            run=(run+1 if prev and d==prev+timedelta(days=1) else 1) if n else 0
            best=max(best,run); prev=d
        stats=[(str(total),"Contributions"),(str(active),"Active days"),(str(peak),"Peak day"),(str(best),"Longest streak")]
        date_range=f'{days[0][0].strftime("%b %Y")} – {days[-1][0].strftime("%b %Y")}'
        desc=f"{total} contributions, {active} active days, peak {peak}, longest streak {best} days. Each active day is a cottage, height grows with contributions."
    else:
        stats=[("—",a) for a in ["Contributions","Active days","Peak day","Longest streak"]];date_range="Calendar pending";desc="Calendar pending; no activity numbers available."
    for i,(value,label) in enumerate(stats):
        x=32+i*158
        p += [txt(x,433,value,28,[MOSS,AMBER,TEAL,LAV][i],400,cls="mono"),txt(x,455,label,12,MUTED)]
    p.append(txt(930,420,date_range,12,MUTED,400,"end"))
    for i,color in enumerate(LEVEL):
        p.append(rect(780+i*30,435,23,13,color,3))
    p += [txt(779,465,"Less",10,MUTED),txt(923,465,"More",10,MUTED,400,"end")]
    return svg(w,h,"Contribution village",desc,p)

def shorten(s,n):
    return s if len(s)<=n else s[:n-1]+"…"

def journal(repos,preview):
    p=[rect(0,0,960,282,"url(#card)",16,stroke="#3b514a",stroke_width=1),
       txt(24,36,"Research signals",25,INK,700,cls="display"),
       txt(936,36,"PUBLIC GITHUB",11,MOSS,650,"end",cls="mono"),
       rect(20,53,437,208,"#17282f",12,stroke="#374b48",stroke_width=1),
       rect(469,53,471,208,"#17282f",12,stroke="#374b48",stroke_width=1),
       txt(36,80,"Languages across active public repos",14,INK,600),
       txt(485,80,"Recently updated projects",14,INK,600)]
    counts=Counter(r["language"] for r in repos if r.get("language"))
    total=sum(counts.values())
    if not counts:
        p.append(txt(36,128,"Awaiting refresh" if preview else "No language data available",14,MUTED))
    for i,(name,n) in enumerate(counts.most_common(4)):
        y=108+i*36
        p += [txt(36,y,name,12,INK),txt(438,y,f"{n}/{total}",12,MUTED,400,"end",cls="mono"),
              rect(36,y+8,402,7,"#2c4044",3),rect(36,y+8,402*n/total,7,[MOSS,TEAL,AMBER,LAV][i],3)]
    p.append(txt(36,245,"Primary language, by repository count",11,MUTED))
    recent=sorted((r for r in repos if r.get("pushed_at")),key=lambda r:r["pushed_at"],reverse=True)[:4]
    if not recent:
        p.append(txt(485,128,"Awaiting refresh" if preview else "No public project updates available",14,MUTED))
    for i,repo in enumerate(recent):
        y=110+i*35
        p += [circle(490,y-5,3,[AMBER,MOSS,TEAL,LAV][i]),txt(502,y,shorten(repo["name"],29),13,INK,600),
              txt(922,y,repo["pushed_at"][:10],10,MUTED,400,"end",cls="mono"),
              txt(502,y+13,repo.get("language") or "Public repository",10,MUTED)]
    p.append(txt(922,245,"Last repository push · UTC",11,MUTED,400,"end"))
    return svg(960,282,"Research signals","Primary languages and most recently pushed public projects; profile automation excluded.",p)

def project(key,title,description,stack,kind,repo):
    p=[rect(0,0,460,178,"url(#card)",13,stroke="#465c53",stroke_width=1),
       rect(14,14,86,86,"#263e40",10),
       circle(57,57,30,"#344e49"),txt(116,35,title,25,INK,700,cls="display"),
       txt(116,58,description,14,MUTED),txt(116,81,stack,11,MOSS,500),
       '<path d="M14 115H446" stroke="#465a50" stroke-width="1"/>',
       txt(18,147,"View repository",13,AMBER,600),
       '<path d="M416 143h19m-7-7 7 7-7 7" fill="none" stroke="#edc17d" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>']
    if kind=="rag":
        for i in range(3):
            p += [rect(35+i*8,32+i*7,29,38,"#9fb58a",3,stroke="#243c39",stroke_width=1),
                  rect(40+i*8,41+i*7,18,2,"#405d51"),rect(40+i*8,47+i*7,14,2,"#405d51")]
        p += [circle(74,76,10,"#e7c48c"),'<path d="M70 76l3 3 6-7" fill="none" stroke="#263b38" stroke-width="2"/>']
    elif kind=="chart":
        p += [rect(36,57,9,24,MOSS,2),rect(51,48,9,33,TEAL,2),rect(66,37,9,44,AMBER,2),
              '<path d="M31 52l17-10 14 1 18-16" fill="none" stroke="#f0da9f" stroke-width="2" stroke-linecap="round"/>']
    else:
        p += [rect(32,35,51,34,"#a7ba92",7),poly([(45,68),(45,77),(55,68)],"#a7ba92"),
              circle(43,51,3,"#3a544b"),circle(57,51,3,"#3a544b"),circle(71,51,3,"#3a544b")]
    return svg(460,178,title,description,p)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--preview",action="store_true",help="Generate clearly labeled placeholders, with no external requests.")
    args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    if args.preview:
        days,repos=[],[]
    else:
        # Any unexpected API error aborts before overwriting the last known-good SVGs.
        days=calendar(); repos=public_repos()
        print(f"Calendar: {len(days)} days, {sum(n for _,n,_ in days)} contributions.")
    files={"village.svg":city(days),"signals.svg":journal(repos,args.preview)}
    for detail in PROJECTS:
        files[detail[0]+".svg"]=project(*detail)
    for name,content in files.items():
        (OUT/name).write_text(content, encoding="utf-8")
    print(f"Generated {len(files)} SVGs in {OUT}")

if __name__=="__main__":
    main()
