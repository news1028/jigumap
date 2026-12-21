#!/usr/bin/env python3
"""지구맵 편집국 사이트 빌드.
입력: briefs/*.md (브리핑 원문, 이름 YYYY-MM-DD_아침.md / _오후.md)
      data/editions.json (기록실 목록: [날짜, 요일, 슬롯, 한 줄, 1, "now"|""] 최신이 맨 앞)
      data/run.json (관제실 실행 기록: date,label,newsBase,am,pm,prev)
출력: index.html 안의 briefData·ED·runData를 바꿔 씀. 여러 번 돌려도 같은 결과.
필요: pip install markdown
"""
import json,re,glob,os,sys
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P=os.path.join(R,'index.html')
try:
    import markdown
except ImportError:
    sys.exit('markdown 패키지가 없어요: pip install markdown (--break-system-packages)')
s=open(P,encoding='utf-8').read()
# 1) 브리핑 원문
data={}
for f in sorted(glob.glob(os.path.join(R,'briefs','*.md'))):
    md=open(f,encoding='utf-8').read()
    md=re.sub(r'(?m)^(?!\s*[-|]|\s*$)(.+)\n(- )',r'\1\n\n\2',md);md=re.sub(r'^# .*\n','',md,count=1)
    # 표 앞에 빈 줄이 없으면 표로 안 읽히므로 빈 줄을 넣는다
    _L=md.split('\n');_o=[]
    for _i,_x in enumerate(_L):
        if _x.lstrip().startswith('|') and _i+1<len(_L) and set(_L[_i+1].replace('|','').replace(':','').strip())<={'-'} and _L[_i+1].strip().startswith('|') and _o and _o[-1].strip() and not _o[-1].lstrip().startswith('|'):
            _o.append('')
        _o.append(_x)
        if _x.lstrip().startswith('|') and _i+1<len(_L) and _L[_i+1].strip() and not _L[_i+1].lstrip().startswith('|'):
            _o.append('')  # 표 바로 뒤 줄이 표에 섞이지 않게
    md='\n'.join(_o)
    h=markdown.markdown(md,extensions=['tables','sane_lists']).replace('<a href=','<a target="_blank" rel="noopener" href=')
    h=h.replace('<table>','<div class="rtw"><table>').replace('</table>','</table></div>')
    data[os.path.basename(f)[:-3]]=h
blob=json.dumps(data,ensure_ascii=False).replace('</','<\\/')
tag='<script type="application/json" id="briefData">'
a=s.index(tag)+len(tag);b=s.index('</script>',a);s=s[:a]+blob+s[b:]
# 2) 기록실 목록
ED=json.load(open(os.path.join(R,'data','editions.json'),encoding='utf-8'))
for i,r in enumerate(ED):
    while len(r)<6:r.append('')
    r[5]='now' if i==0 else ''
missing=[f"{r[0]}_{r[2]}" for r in ED if f"{r[0]}_{r[2]}" not in data]
i=s.index('const ED=')+len('const ED=');_,end=json.JSONDecoder().raw_decode(s,i)
s=s[:i]+json.dumps(ED,ensure_ascii=False)+s[end:]
# 3) 관제실·뉴스 기준
RD=json.load(open(os.path.join(R,'data','run.json'),encoding='utf-8'))
for k in ('date','label','am'):
    if k not in RD: sys.exit('run.json에 '+k+' 가 없어요')
tag='<script type="application/json" id="runData">'
a=s.index(tag)+len(tag);b=s.index('</script>',a)
s=s[:a]+json.dumps(RD,ensure_ascii=False).replace('</','<\\/')+s[b:]
# 3-1) 데일리 상세(기자 사실 전체·섹터·통합): data/day.json, run 날짜와 같을 때만
DY=None;dp=os.path.join(R,'data','day.json')
if os.path.exists(dp):
    DY=json.load(open(dp,encoding='utf-8'))
    if DY.get('date')!=RD['date']: print('주의: data/day.json 날짜',DY.get('date'),'≠ 오늘',RD['date'],'→ 상세 칸 숨김');DY=None
tag='<script type="application/json" id="dayData">'
a=s.index(tag)+len(tag);b=s.index('</script>',a)
s=s[:a]+json.dumps(DY,ensure_ascii=False).replace('</','<\\/')+s[b:]
# 3-2) 기록실 숫자 자동 누적: data/history.json (없으면 페이지의 옛 값으로 시작)
#      실행 기록(run.json am/pm) · 채점(day.json stats.score) · 코스피 종가(오후판 원문)를 날짜별로 덮어 쓰며 쌓는다
def _md(d): return str(int(d[5:7]))+'/'+str(int(d[8:10]))
def _jsarr(name):
    i=s.index(','+name+'=')+len(name)+2;v,_=json.JSONDecoder().raw_decode(s,i);return v
def _jsset(name,val):
    global s
    i=s.index(','+name+'=')+len(name)+2;_,e=json.JSONDecoder().raw_decode(s,i);s=s[:i]+json.dumps(val,ensure_ascii=False)+s[e:]
hp=os.path.join(R,'data','history.json')
H=json.load(open(hp,encoding='utf-8')) if os.path.exists(hp) else {'runs':_jsarr('RU'),'score':_jsarr('SC'),'kospi':_jsarr('KO')}
def _up(lst,row):
    for j,x in enumerate(lst):
        if x[0]==row[0]: lst[j]=row;return
    lst.append(row)
for slot,k in (('아침','am'),('오후','pm')):
    x=RD.get(k)
    if isinstance(x,dict) and isinstance(x.get('min'),(int,float)) and x.get('verify'):
        _up(H['runs'],[_md(RD['date'])+' '+slot,x['min'],x['verify'],x.get('miss') or 0])
if DY and isinstance((DY.get('stats') or {}).get('score'),dict):
    c=DY['stats']['score'];_up(H['score'],[_md(DY['date']),c.get('맞음',0),c.get('부분',0),c.get('틀림',0),c.get('기본값',0)])
_kre=re.compile(r'([0-9],[0-9]{3}\.[0-9]{2})\s*\((?:[+\-−][0-9.,]+p,\s*)?([+\-−][0-9.]+)%')
for f in sorted(glob.glob(os.path.join(R,'briefs','*_오후.md'))):
    d=os.path.basename(f)[:10]
    if d<'2026-12-05': continue
    for line in open(f,encoding='utf-8'):
        if '코스피' not in line: continue
        t=line[line.index('코스피'):];m=_kre.search(t)
        if m and '장중' not in t[:m.start()][-12:]:
            _up(H['kospi'],[_md(d),float(m.group(1).replace(',','')),float(m.group(2).replace('−','-'))]);break
def _key(r):
    a=r[0].split()[0].split('/');m=int(a[0]);return (m+12 if m<11 else m,int(a[1]),r[0])
for k in ('runs','score','kospi'): H[k].sort(key=_key)
open(hp,'w',encoding='utf-8').write(json.dumps(H,ensure_ascii=False,indent=0))
_jsset('RU',H['runs']);_jsset('SC',H['score']);_jsset('KO',H['kospi'])
print('기록실 숫자: 실행',len(H['runs']),'· 채점',len(H['score']),'일 · 코스피',len(H['kospi']),'일')
# 4) 공개용: 대표실 이름표에서 개인 호칭 빼기
s=s.replace("plate('대표실 · 마스터'","plate('대표실'")
# 5) 공개 금지어 검사: 목록은 저장소 밖(비공개)에만 둔다. 걸리면 저장하지 않고 멈춘다
dp=os.environ.get('JIGUMAP_DENY',os.path.expanduser('~/.jigumap_deny'))
if os.path.exists(dp):
    words=[w.strip() for w in open(dp,encoding='utf-8') if w.strip() and not w.startswith('#')]
    hits=[]
    targets=[('index.html',s)]+[(os.path.relpath(f,R),open(f,encoding='utf-8').read()) for f in glob.glob(os.path.join(R,'briefs','*.md'))+glob.glob(os.path.join(R,'data','*.json'))]
    for name,txt in targets:
        for w in words:
            if w in txt: hits.append(name+' ← 금지어 '+w[0]+'*'*(len(w)-1))
    if hits:
        print('공개 금지어 발견, 빌드 멈춤 (index.html 안 씀):');[print(' -',h) for h in hits];sys.exit(2)
    print('공개 금지어 검사 통과 ('+str(len(words))+'개)')
else:
    print('주의: 공개 금지어 목록 없음('+dp+') → 검사 건너뜀')
open(P,'w',encoding='utf-8').write(s)
need=RD['date']+'_아침'
print('브리핑',len(data),'개 · 기록실',len(ED),'판 · 관제실',RD['date'])
if need not in data: print('주의: 오늘 아침 원문이 briefs/에 없어요:',need)
if missing: print('주의: 원문 없는 기록실 항목:',missing)
