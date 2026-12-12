#!/usr/bin/env bash
# 인수는 이번 실행의 부모 PID, 관찰 간격, 시작 시각(monotonic)
set -eu
exec python3 - "$@" <<'PY'
import sys,time,os,csv,subprocess as sp
from datetime import datetime
from pathlib import Path
root,step,start=sys.argv[1:]
hz=os.sysconf('SC_CLK_TCK')
prev={}; last=-10; old=None
def ps(*args):
    return sp.run(['ps',*args],stdout=sp.PIPE,text=True).stdout
with open('monitor.csv','w',buffering=1) as f, open('ps.log','w',buffering=1) as log:
    w=csv.writer(f)
    w.writerow('stamp sec pid ppid rss_kib cpu_pct system_pct log_bytes'.split())
    while Path('/proc/'+root).exists():
        rows=ps('-p',root,'--ppid',root,'-o','pid=,ppid=,rss=,stat=').splitlines()
        now=time.monotonic()
        stamp=datetime.now().astimezone().isoformat(timespec='milliseconds')
        # 전체 CPU 누적 카운터. guest는 user에 이미 포함된다.
        a=list(map(int,Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
        total,idle=sum(a),a[3]+a[4]
        syscpu='' if not old or total<=old[0] else round(100*(1-(idle-old[1])/(total-old[0])),2)
        old=total,idle
        for line in rows:
            pid,ppid,rss,state=line.split()
            if state.startswith('Z'): continue
            try:
                s=Path('/proc/'+pid+'/stat').read_text().rsplit(')',1)[1].split()
            except (FileNotFoundError,ProcessLookupError): continue
            ticks=int(s[11])+int(s[12]) # 원래 14,15번 필드 utime,stime
            cpu=''
            if pid in prev:
                t,n=prev[pid]
                cpu=round(100*(ticks-n)/hz/(now-t),2)
            prev[pid]=now,ticks
            w.writerow([stamp,round(now-float(start),3),pid,ppid,rss,cpu,syscpu,Path('console.log').stat().st_size])
        if not rows: break
        if now-last>=2:
            last=now
            print('@@',stamp,file=log)
            out=sp.run(['grep','[a]gent-leak-app'],input=ps('-ef'),text=True,stdout=sp.PIPE).stdout
            for line in out.splitlines():
                if line.split()[1] in prev: print(line,file=log)
            print(ps('-L','-p',root,'--ppid',root,'-o','pid,ppid,lwp,stat,pcpu,rss,wchan:22,comm'),file=log)
        time.sleep(float(step))
PY
