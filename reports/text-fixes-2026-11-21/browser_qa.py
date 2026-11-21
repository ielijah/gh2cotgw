from pathlib import Path
import subprocess,time,re
O=Path(__file__).resolve().parent;A=O.parent/'text-audit-2026-11-21'
edge=Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
for directory,tag in [(O,'fixes'),(A,'baseline')]:
 started=time.time()
 args=[str(edge),'--headless','--no-sandbox','--disable-gpu','--disable-background-networking','--no-first-run','--user-data-dir='+str(O/('browser-profile-'+tag)),'--screenshot='+str(directory/'report-preview.png'),'--window-size=1440,1300','--virtual-time-budget=3000',(directory/'report.html').as_uri()]
 p=subprocess.run(args,capture_output=True,timeout=50,creationflags=subprocess.CREATE_NO_WINDOW)
 (O/('browser-'+tag+'.log')).write_bytes(p.stdout+p.stderr)
 for _ in range(40):
  if (directory/'report-preview.png').exists() and (directory/'report-preview.png').stat().st_mtime>=started:break
  time.sleep(.25)
 assert p.returncode==0 and (directory/'report-preview.png').is_file(),p.returncode
 print('Browser rendered',tag,flush=True)
script='\n'.join(re.findall(r'<script>(.*?)</script>',(A/'report.html').read_text('utf8'),re.S))
node='C:/Program Files/nodejs/node.exe'
for script in [script,(A/'audit-data.js').read_text('utf8')]:
 p=subprocess.run([node,'--check'],input=script.encode(),capture_output=True)
 assert p.returncode==0,p.stderr
print('Baseline JavaScript syntax valid')
