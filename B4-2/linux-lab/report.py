"""외부 패키지 없이 저장된 증거에서 Markdown과 인쇄용 HTML을 재생성한다."""
import csv,sys,re,json,html,shutil,subprocess,tempfile,statistics
from datetime import datetime
from pathlib import Path
out=Path(sys.argv[1]).resolve()
docs=[]
def save(name,content):
    content=content.strip()+'\n'
    (out/(name+'.md')).write_text(content)
    docs.append(content)
def block(lines):
    return '\n```text\n'+'\n'.join(lines or ['증거 미수집'])+'\n```\n'
def table(rows):
    return '\n'+'\n'.join('| '+' | '.join(map(str,row))+' |' for row in [rows[0],['---']*len(rows[0]),*rows[1:]])+'\n'
def status(ok): return '확인' if ok else '재확인 필요'
def times(s): return datetime.fromisoformat(s[:23].replace(',','.'))
class Run:
    def __init__(self,name):
        self.name=name
        d=out/name
        self.__dict__.update(json.loads((d/'meta.json').read_text()))
        self.text=(d/'console.log').read_text(errors='replace')
        self.logs=self.text.splitlines()
        self.ps=(d/'ps.log').read_text().split('@@ ')[1:]
        with open(d/'monitor.csv') as f: data=list(csv.DictReader(f))
        children=[r['pid'] for r in data if int(r['ppid'])==self.parent]
        self.pid=max(set(children),key=children.count) if children else str(self.parent)
        self.rows=[r for r in data if r['pid']==self.pid and r['cpu_pct'] and float(r['sec'])>=1]
        if not self.rows: raise SystemExit(name+' 관측 표본 부족. console.log와 monitor.csv 확인')
        for r in self.rows:
            r['rss']=round(int(r['rss_kib'])/1024,2)
            r['cpu']=float(r['cpu_pct'])
            r['t']=float(r['sec'])
        self.peak=max(self.rows,key=lambda r:r['cpu'])
        self.loads=[float(v) for v in re.findall(r'Current Load: ([\d.]+)%',self.text)]
        self.heap=[int(v) for v in re.findall(r'Current Heap: (\d+)MB',self.text)]
        self.tail=[r for r in self.rows if r['t']>=self.seconds-8]
        self.silent=bool(self.tail and self.tail[-1]['t']-self.tail[0]['t']>=6 and len({r['log_bytes'] for r in self.tail})==1)
        self.flat=self.silent and max(r['cpu'] for r in self.tail)<5 and max(r['rss'] for r in self.tail)-min(r['rss'] for r in self.tail)<1
        self.cycle=all(any('Worker-Thread-'+i in line and msg in line for line in self.logs) for i,msg in [
            ('1','LOCK ACQUIRED: [Shared_Memory_A]'),('2','LOCK ACQUIRED: [Socket_Pool_B]'),
            ('1','WAITING for [Socket_Pool_B]'),('2','WAITING for [Shared_Memory_A]')])
        # 로그와 RSS 양쪽에서 반복 상승을 확인한다. 순간 표본 오차는 허용한다.
        self.rises=sum(b["rss"]-a["rss"]>=5 for a,b in zip(self.rows,self.rows[1:]))
        self.okmem=(self.rises>=2 and all(x<y for x,y in zip(self.heap,self.heap[1:])) and self.returncode==-9 and 'Memory limit exceeded' in self.text and 'SELF-TERMINATED' in self.text and
                    len(self.heap)>=3 and self.heap[-1]>=self.memory and self.rows[-1]['rss']-self.rows[0]['rss']>30)
        self.okcpu=self.returncode==-15 and 'CPU Threshold Violated' in self.text and 'WATCHDOG' in self.text and 'SIGTERM' in self.text
        self.good=self.manual and 'Healthy System Monitoring' in self.text and 'BLOCKED' not in self.text and not self.silent and len(self.loads)>=3 and '[CRITICAL]' not in self.text
        self.end='관찰 종료 시 생존' if self.manual else {-9:'SIGKILL',-15:'SIGTERM',0:'정상 종료'}.get(self.returncode,'rc='+str(self.returncode))
    def pick(self,pattern):
        return [l for l in self.logs if re.search(pattern,l)]
    def samples(self):
        if self.name.startswith('oom'):
            chosen=[self.rows[0]]
            for r in self.rows:
                if r['rss']-chosen[-1]['rss']>=20: chosen.append(r)
            chosen=chosen[:10]+[self.rows[-1]]
        elif self.name.startswith('cpu'):
            chosen=[self.rows[0],self.peak,self.rows[-1]]
            for f in (.25,.5,.75):
                chosen.append(self.rows[int(f*len(self.rows))])
        else: chosen=[self.rows[0],self.tail[0],self.tail[len(self.tail)//2],self.rows[-1]]
        return [[self.name.split('_')[1],r['stamp'][11:23],r['pid'],r['rss'],r['cpu'],r['system_pct'] or '—',r['log_bytes']] for r in sorted({r['stamp']:r for r in chosen}.values(),key=lambda x:x['t'])]
    def snapshot(self):
        valid=[s for s in self.ps if re.search(r'(?m)^\s*'+self.pid+r'\s+\d+\s+\d+\s+[^Z\s]',s)]
        if not valid: return []
        snap=min(valid,key=lambda x:abs((times(x)-times(self.peak['stamp'])).total_seconds())) if self.name.startswith('cpu') else valid[-1]
        lines=snap.splitlines()
        return [lines[0]]+[l for l in lines if l.strip().startswith(('PID',self.pid+' ')) or (len(l.split())>1 and l.split()[1]==self.pid and 'agent-leak-app' in l)]
def evidence(a,b):
    return ('시간은 '+a.rows[0]['stamp'][:10]+' 기준 현지 시각('+a.rows[0]['stamp'][23:]+'). monitor.sh에서 기동 첫 1초를 제외하고 작업 PID만 발췌했다. CPU는 한 코어 기준 구간값, 전체는 /proc/stat 기준, B는 콘솔 누적 바이트다.\n'+
        table([['구간','시각','PID','RSS MiB','CPU %','전체 %','로그 B'],*a.samples(),*b.samples()])+
        '\n### ps -ef 및 ps -L 발췌 · 변경 전\n'+block(a.snapshot()))
def compare(a,b,key):
    return table([['항목','Before','After'],[key,getattr(a,keymap[key]),getattr(b,keymap[key])],
      ['부모 → 작업 PID',f'{a.parent} → {a.pid}',f'{b.parent} → {b.pid}'],
      ['관찰 시간(초)',a.seconds,b.seconds],['관찰 결과',a.end,b.end],
      ['마지막 관측 RSS(MiB)',a.rows[-1]['rss'],b.rows[-1]['rss']],
      ['프로세스 구간 최고 CPU(%)',a.peak['cpu'],b.peak['cpu']]])+'\n생존 표시는 관찰 직후 실험 도구가 정리한 경우다. 원본은 '+a.name+' 및 '+b.name+' 폴더의 console.log, monitor.csv, ps.log, meta.json에서 확인할 수 있다.'
keymap={'MEMORY_LIMIT':'memory','CPU_MAX_OCCUPY':'cpu','MULTI_THREAD_ENABLE':'thread'}
o,p,c,d,l,h=[Run(n) for n in 'oom_before oom_after cpu_before cpu_after lock_before lock_after'.split()]
memok=o.okmem and p.okmem and p.memory>o.memory and p.seconds>o.seconds
cpuok=c.okcpu and d.good and c.cpu>d.cpu and c.peak['cpu']>c.rows[0]['cpu'] and len(c.loads)>=2 and max(c.loads)>c.loads[0]
lockok=l.cycle and l.flat and l.manual and l.snapshot() and h.good and l.thread=='true' and h.thread=='false'
def issue(title,desc,a,b,logs,analysis,key,result,ok):
    return f"""# [Bug] {title}

## 1. Description (현상 설명)

판정 · {status(ok)}　/　Linux {a.arch}　/　{a.rows[0]['stamp'][:10]}

{desc}

## 2. Evidence & Logs (증거 자료)

{evidence(a,b)}
### 실행 로그 · Before / After
{block(logs)}
## 3. Root Cause Analysis (원인 분석)

{analysis}

## 4. Workaround & Verification (조치 및 검증)

{result}
{compare(a,b,key)}
"""
uncertain='예상한 증거가 충분하지 않다. 설정과 원본을 확인한 후 다시 측정해야 한다.'
save('01-oom',issue('OOM · 메모리 한도 도달과 강제 종료',
 f'CPU 설정 {o.cpu}%, 멀티스레드 {o.thread}로 고정했다. PID {o.pid}의 RSS가 {o.rows[0]["rss"]}에서 {o.rows[-1]["rss"]} MiB로 변했다. 앱이 출력한 힙 크기와 물리 메모리 사용량을 함께 추적했다.',o,p,
 o.pick('Current Heap|Memory limit exceeded|Self-terminating|SELF-TERMINATED')[-8:]+['--- After ---']+p.pick('Current Heap|Memory limit exceeded|Self-terminating|SELF-TERMINATED')[-4:],
 ('힙이 일정한 간격으로 커지고 RSS도 계단식으로 증가했다. MemoryGuard가 한도 도달과 자체 종료를 기록했고 실행 프로세스의 반환값은 -9(SIGKILL)였다. 커널 OOM Killer가 개입했다는 증거는 없다. 마지막 할당 직후 종료되므로 직전 RSS 표본은 한도와 다를 수 있다.' if memok else uncertain)+
 '\n\n메모리가 계속 쌓이면 OS가 다른 페이지를 회수하고 스왑이 있는 경우 디스크 접근도 늘 수 있다. 보호 정책은 영향을 한 프로세스에 한정한다. 누수가 의심되지만 어떤 객체가 남는지는 소스나 힙 분석이 필요하다.',
 'MEMORY_LIMIT',
 (f'한도를 {o.memory}에서 {p.memory} MB로 올리자 종료까지 {p.seconds-o.seconds:.2f}초 더 걸렸다. 두 번 모두 종료되어 한도 증가는 임시 조치다. 보관 개수에 상한을 두고 처리한 객체의 참조를 해제한 뒤 장시간 RSS 추세를 다시 측정한다.' if memok else uncertain),memok))
def loadrange(r):
    return f'{r.loads[0]}% → 최고 {max(r.loads)}%' if r.loads else '미수집'
save('02-cpu',issue('CPU · 부하 상승과 Watchdog 종료',
 f'메모리 {c.memory} MB, 멀티스레드 {c.thread} 조건에서 앱 Current Load는 {loadrange(c)}였다. 작업 PID {c.pid}의 실제 구간 CPU는 {c.rows[0]["cpu"]}%에서 최고 {c.peak["cpu"]}%까지 올랐다. 그 순간 시스템 전체는 {c.peak["system_pct"]}%였다.',c,d,
 c.pick('Current Load')[:1]+c.pick('Current Load')[-3:]+c.pick('Threshold Violated|WATCHDOG')+['--- After ---']+d.pick('Peak reached|Cooldown complete')[:2]+d.pick('Current Load')[-1:],
 ('앱이 임계 위반을 기록한 뒤 Watchdog이 SIGTERM을 요청했고 반환값은 -15였다. CPU_MAX_OCCUPY는 이 실험에서 올릴 수 있는 부하의 목표 상한으로 보인다. 경고가 발생한 부하와 설정값은 다르다. 한 번의 위반 로그로 정확한 보호 기준을 확정할 수 없다.' if cpuok else uncertain)+
 '\n\n앱 부하와 OS 구간 CPU는 측정 기준이 다르다. 짧은 연산과 대기가 섞이면 구간 평균은 낮아진다. CPU를 오래 독점하면 다른 실행 가능 작업의 대기 시간이 늘어난다. 이번 측정으로 서버 전체 포화나 실제 요청 지연을 입증할 수는 없다.',
 'CPU_MAX_OCCUPY',
 (f'설정을 {c.cpu}%에서 {d.cpu}%로 낮췄다. 이후 앱 부하는 {loadrange(d)}였고 관찰 중 보호 종료가 없었다. 변경 후에는 MemoryWorker도 동작하므로 OS 순간 최고치가 더 높을 수 있다. 비교 기준은 보호 종료 여부다. 운영 코드에는 작업 큐 상한과 동시 실행 제한을 두고 지연 시간도 측정한다.' if cpuok else uncertain),cpuok))
save('03-deadlock',issue('Deadlock · 두 작업의 순환 대기',
 f'메모리 {l.memory} MB, CPU {l.cpu}%로 고정했다. PID {l.pid}의 마지막 {l.tail[-1]["t"]-l.tail[0]["t"]:.1f}초 동안 RSS 범위는 {min(x["rss"] for x in l.tail)}~{max(x["rss"] for x in l.tail)} MiB, 구간 CPU 최고치는 {max(x["cpu"] for x in l.tail)}%였다. {"마지막 관찰 구간에 콘솔 출력이 늘지 않았다." if l.silent else "로그 정체를 확인하지 못했다."}',l,h,
 l.pick('LOCK ACQUIRED|WAITING for')+['--- After ---']+h.pick('All tasks completed')+h.pick('Current Load|Current Heap')[-2:],
 ('스레드 1은 Shared_Memory_A를 잡은 채 Socket_Pool_B를 기다린다. 스레드 2는 B를 잡은 채 A를 기다린다. 각 자원은 한 번에 하나의 스레드만 사용할 수 있다(상호 배제). 이미 가진 락을 유지하고 다음 락을 요청하며(점유 대기), 상대의 락을 빼앗지 못하면(비선점) 1 → 2 → 1의 순환 대기가 풀리지 않는다.' if lockok else uncertain)+
 '\n\nPID 존재와 낮은 CPU만으로는 유휴 상태도 가능하다. 두 락 획득 기록과 서로 반대인 BLOCKED 기록, 이후 진행 정체가 핵심 근거다. ps의 대기 위치만으로 락 소유자를 알 수는 없다.',
 'MULTI_THREAD_ENABLE',
 ('true에서 false로 바꾸자 같은 순환 대기 로그 없이 작업이 진행됐다. 관찰 시간은 양쪽이 같고 판단 기준은 진행 여부다. 장기적으로는 모든 코드 경로에서 A 다음 B 순으로 획득하고 예외 시에도 해제한다.' if lockok else uncertain),lockok))
tasks=d.pick(r'\[Thread-[ABC]\]')
ids=[re.search(r'Thread-([ABC])',s)[1] for s in tasks]
seq=''.join(ch for i,ch in enumerate(ids) if not i or ids[i-1]!=ch)
gaps=[(times(y)-times(x)).total_seconds()*1000 for x,y in zip(tasks,tasks[1:])]
fcfs=seq=='ABC' and all(any('Thread-'+ch in s and '100%' in s for s in tasks) for ch in 'ABC')
hyp='등록 순서대로 A가 완료된 뒤 B가 시작하고 B가 완료된 뒤 C가 시작했다. 세 후보 중 FCFS(먼저 온 작업부터 처리)와 가장 잘 맞는다.' if fcfs else '등록 순서대로 완료하는 FCFS 패턴을 확정할 수 없다. 원본의 완료 시점과 작업 전환을 다시 확인한다.'
save('04-scheduling',f"""# [Analysis] 작업 로그로 본 스케줄링

## 1. 관찰 조건

cpu_after의 작업 PID {d.pid}에서 시작과 완료 사이의 작업 이름, 진행률, 로그 간격을 비교했다. 등록 순서는 아래 첫 줄에서 확인한다.

## 2. 실행 로그
{block(d.pick('Registered Tasks')+tasks)}
## 3. 순서와 간격

연속된 같은 이름을 한 번만 세면 {' → '.join(seq)} 순서다. 인접 로그 간격의 중앙값은 {statistics.median(gaps) if gaps else '측정 불가'} ms다. 로그 간격을 OS의 CPU 할당 시간으로 해석할 수는 없다.

{hyp} 짧은 할당량으로 돌아가며 처리하는 라운드 로빈이라면 완료 전에 다른 작업이 끼어드는 모습이 예상된다. 다만 할당량이 충분히 길거나 우선순위가 등록 순서와 같아도 같은 결과가 가능하다. 이 추론은 앱이 보여 준 작업 순서에 한정한다.

## 4. 어디에 적합한가

FCFS는 구현이 간단하고 순서가 예측 가능해 실행 시간이 비슷한 배치에 적합하다. 긴 작업 하나가 뒤의 짧은 작업까지 늦추는 호송 효과가 단점이다. 응답성이 중요한 웹 서비스라면 긴 작업을 별도 큐로 분리하고 짧은 요청의 대기 시간을 관리하겠다.
""")
checks=[('메모리 증가와 MemoryGuard 종료',o.okmem),('한도 변경 후 생존 연장',memok),('프로세스 CPU 상승과 Watchdog',c.okcpu and c.peak['cpu']>c.rows[0]['cpu']),('CPU 목표 조정 후 보호 종료 회피',cpuok),('PID 유지와 양방향 대기 및 정체',l.manual and l.flat and l.cycle),('멀티스레드 해제 후 진행',lockok),('이슈 세 건의 네 항목',all(s.count('\n## ')==4 for s in docs[:3])),('PID·시각·로그와 ps 증거',all(r.pid and r.snapshot() and r.logs for r in [o,p,c,d,l,h]) and o.okmem and c.okcpu and l.cycle)]
summary='# Linux 장애 분석 · 실험 요약\n\n'+table([['평가 항목','판정']]+[[k,status(v)] for k,v in checks])+'\n\n'+table([['실험','작업 PID','초','결과']]+[[r.name,r.pid,r.seconds,r.end] for r in [o,p,c,d,l,h]])+'\n\nLinux 환경의 일반 계정으로 bash run.sh를 실행했다. 각 쌍에서 설정 하나만 변경하고 새 프로세스를 시작했다. 판정은 현재 실험의 자동 점검 결과다. 세부 수치와 원인은 각 이슈에서 확인한다. 관찰 종료 시 생존은 해당 시간 동안만 확인했다.\n'
(out/'README.md').write_text(summary)
docs.insert(0,summary)
# 이 보고서에서 쓰는 제목, 표, 코드 블록만 변환하며 앱 출력은 이스케이프한다.
def render(md):
    lines=[]; pre=tab=False
    for raw in md.splitlines():
        s=html.escape(raw)
        if tab and not s.startswith('|'):
            lines.append('</table>'); tab=False
        if s.startswith('```'):
            lines.append('</pre>' if pre else '<pre>'); pre=not pre
        elif pre: lines.append(s+'\n')
        elif s.startswith('|'):
            if s.startswith('| ---'): continue
            if not tab: lines.append('<table>'); tab=True
            lines.append('<tr>'+''.join('<td>'+x.strip()+'</td>' for x in s.strip('|').split('|'))+'</tr>')
        elif s.startswith('#'):
            n=len(s.split()[0]); lines.append(f'<h{n}>{s[n+1:]}</h{n}>')
        elif s: lines.append('<p>'+s+'</p>')
    return ''.join(lines)+('</table>' if tab else '')
css="""@page{size:A4;margin:14mm 15mm} body{font:10pt/1.55 'Noto Sans CJK KR','Malgun Gothic',sans-serif;color:#17324c;max-width:900px;margin:auto;word-break:keep-all;overflow-wrap:anywhere}
section{break-before:page}section:first-child{break-before:auto}h1{font-size:17pt;letter-spacing:-.6pt;border-bottom:3px solid #11847f;padding-bottom:8px}h2{font-size:12pt;color:#006b68;margin:12px 0 4px}h3{font-size:10pt;margin:7px 0 2px}h1,h2,h3{break-after:avoid}
p{margin:5px 0}table{width:100%;border-collapse:collapse;font-size:9pt;break-inside:avoid}td{padding:3px 7px;border-bottom:1px solid #d6e2ec}tr:nth-child(odd){background:#eff6f8}tr:first-child{background:#174361;color:white;font-weight:bold}pre{font:8pt/1.42 monospace;white-space:pre-wrap;word-break:break-all;background:#f1f5f8;border-left:3px solid #12847e;padding:7px;margin:4px 0;break-inside:avoid}*{print-color-adjust:exact}
@media print{section.issue h2:nth-of-type(3){break-before:page}}@media screen{body{padding:20px}section{margin-bottom:64px}}"""
def publish(name,parts):
    page=out/(name+'.html')
    page.write_text('<!doctype html><html lang="ko"><meta charset="utf-8"><title>Linux · 장애 분석</title><style>'+css+'</style>'+''.join('<section class="'+('issue' if '[Bug]' in md else 'note')+'">'+render(md)+'</section>' for md in parts)+'</html>')
    browser=next((shutil.which(b) for b in ['chromium','chromium-browser','google-chrome','google-chrome-stable'] if shutil.which(b)),None)
    pdf=page.with_suffix('.pdf')
    if pdf.exists(): pdf.unlink()
    try:
        from pdf_export import export
        export(pdf,parts,render)
    except Exception as exc:
        if pdf.exists(): pdf.unlink()
        if not isinstance(exc,ImportError): print('PDF 변환 대체 시도',exc)
    if browser and not pdf.exists():
        with tempfile.TemporaryDirectory() as profile:
            try:
                subprocess.run([browser,'--headless','--disable-gpu','--disable-dev-shm-usage','--no-pdf-header-footer','--user-data-dir='+profile,'--print-to-pdf='+str(pdf),page.as_uri()],timeout=30,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            except (OSError,subprocess.TimeoutExpired): pass
    if not pdf.exists(): print('PDF 대체 방법: 브라우저에서 아래 HTML 열기 → 인쇄 → PDF로 저장')
    print(pdf if pdf.exists() else page)
publish('report',docs)
guide=Path(__file__).with_name('interview.md')
if guide.exists():
    publish('interview',guide.read_text().split('\n---\n'))
print(summary)
if not all(v for k,v in checks): sys.exit(2)
