"""실험 수명 주기. 관제와 판정은 별도 파일에서 처리한다."""
import os,platform,signal,subprocess as sp,time,json,socket,pty,threading,errno,fcntl
from pathlib import Path
from datetime import datetime

base=Path(__file__).resolve().parent
arch={'x86_64':'x86','aarch64':'arm64','arm64':'arm64'}.get(platform.machine())
if not arch: raise SystemExit('x86_64 또는 ARM64 Linux 필요')
app=base/'bin'/('agent-leak-app-'+arch)
app.chmod(app.stat().st_mode|0o100)
lock=open(base/'.running','a')
try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError: raise SystemExit('이미 실행 중입니다.')
cfg={}
for line in Path('.env').read_text().splitlines():
    line=line.partition('#')[0].strip()
    if line:
        k,v=line.split('=',1)
        cfg[k.strip()]=v.strip()
def num(k,lo,hi):
    v=int(cfg[k])
    if not lo<=v<=hi: raise SystemExit(k+' 범위 확인 필요')
    return v
mem=num('BASE_MEMORY',50,512)
cpu=num('BASE_CPU',10,100)
timeout=num('FAULT_TIMEOUT',10,300)
interval=float(cfg['SAMPLE'])
if not .1<=interval<=1: raise SystemExit('SAMPLE 범위는 0.1~1초')
plans=[]
for suffix in ('BEFORE','AFTER'):
    plans.append(('oom_'+suffix.lower(),num('OOM_'+suffix,50,512),cpu,'false',timeout))
for suffix in ('BEFORE','AFTER'):
    plans.append(('cpu_'+suffix.lower(),mem,num('CPU_'+suffix,10,100),'false',timeout if suffix=='BEFORE' else num('CPU_WINDOW',10,180)))
for suffix in ('BEFORE','AFTER'):
    flag=cfg['THREAD_'+suffix]
    if flag not in ('true','false'): raise SystemExit('true/false 입력 필요')
    plans.append(('lock_'+suffix.lower(),mem,cpu,flag,num('LOCK_WINDOW',10,120)))
out=base/'results'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
out.mkdir(parents=True)
(out/'settings.env').write_text(Path('.env').read_text())
print(out)
def capture(fd,path):
    # 터미널 출력으로 받아 강제 종료 직전의 print도 보존
    with open(path,'wb',buffering=0) as f:
        while True:
            try: data=os.read(fd,8192)
            except OSError as e:
                if e.errno==errno.EIO: break
                raise
            if not data: break
            f.write(data.replace(b'\r',b''))
    os.close(fd)
def cleanup(group):
    for sig in (signal.SIGTERM,signal.SIGKILL):
        try: os.killpg(group,sig)
        except ProcessLookupError: break
        time.sleep(.35)
def run(name,m,c,flag,limit):
    d=out/name
    print(name,m,c,flag,'최대',limit,'초')
    for folder in ('api_keys','logs','upload_files'):
        (d/folder).mkdir(parents=True)
    key=d/'api_keys/secret.key'
    key.write_text('agent_api_key_test\n')
    env=dict(AGENT_HOME=str(d),AGENT_PORT='15034',AGENT_KEY_PATH=str(key.parent),
             AGENT_LOG_DIR=str(d/'logs'),AGENT_UPLOAD_DIR=str(d/'upload_files'),
             MEMORY_LIMIT=str(m),CPU_MAX_OCCUPY=str(c),MULTI_THREAD_ENABLE=flag)
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        s.bind(('0.0.0.0',15034))
    (d/'console.log').touch()
    master,slave=pty.openpty()
    start=time.monotonic()
    p=sp.Popen([str(app)],cwd=d,env={**os.environ,**env},start_new_session=True,
               stdin=sp.DEVNULL,stdout=slave,stderr=slave)
    os.close(slave)
    mon=None
    try:
        reader=threading.Thread(target=capture,args=(master,d/'console.log'),daemon=True)
        reader.start()
        mon=sp.Popen(['bash',str(base/'monitor.sh'),str(p.pid),str(interval),str(start)],cwd=d)
        try:
            rc=p.wait(timeout=limit)
            stopped=False
        except sp.TimeoutExpired:
            rc=p.poll()
            stopped=rc is None
        elapsed=round(time.monotonic()-start,3)
    finally:
        cleanup(p.pid)
        p.wait()
        if mon: mon.wait(timeout=5)
        reader.join(3)
        key.unlink(missing_ok=True)
    meta=dict(parent=p.pid,memory=m,cpu=c,thread=flag,seconds=elapsed,
              manual=stopped,returncode=rc,cleanup_rc=p.returncode,arch=arch,monitor_rc=mon.returncode)
    (d/'meta.json').write_text(json.dumps(meta,indent=2))
    print('관찰 종료 후 정리' if stopped else '앱 종료 rc='+str(rc),elapsed,'초')
    if 'Agent READY' not in (d/'console.log').read_text(errors='replace') or mon.returncode:
        raise SystemExit('기동 또는 관제 실패. 확인 경로 '+str(d))
signal.signal(signal.SIGTERM,lambda *_:exit(143))
for plan in plans: run(*plan)
raise SystemExit(sp.call(['python3','-B','report.py',str(out)]))
