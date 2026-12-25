"""Host simulation. Never run host init scripts, opkg or router commands."""
import tempfile,subprocess,hashlib,os,shutil
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    def write(n,v):
        p=root/n
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(v)
        p.chmod(0o700)
        return p
    def stub(n,body):
        return write(n,'#!/bin/sh\nset -eu\n'+body+'\n')
    def run(cmd,ok=True):
        r=subprocess.run(['sh',str(root/'trial'),cmd],capture_output=True,text=True)
        assert (r.returncode==0)==ok,(cmd,r.stdout,r.stderr)
    for n in ['var/run','mnt/mmcblk2p4/tvguard','etc/init.d','etc/config','usr/libexec','bin']:
        (root/n).mkdir(parents=True,exist_ok=True)
    d=root/'mnt/mmcblk2p4/tvguard'
    (root/'etc/tvguard').symlink_to(d)
    old='v0.1.16-r27-ota-etc-link-recovery'
    new='v0.1.18-r3-n1-candidate'
    build=write('usr/share/tvguard/build-id',old)
    state='DATA_ROOT_MODE=persistent\nTODAY=2026-12-22\nUSED_S=120\nMODE=child\nBONUS_S=900\nBLOCKED=0\n'
    data=write('mnt/mmcblk2p4/tvguard/state',state)
    ram=write('var/run/tvguard.state',state)
    write('mnt/mmcblk2p4/tvguard/agent-bridge.key','a'*32)
    write('mnt/mmcblk2p4/tvguard-cloudflared/token','unchanged')
    write('mnt/mmcblk2p4/tvguard-remote/generation','paired')
    config=write('etc/config/tvguard','stable-settings')
    for n in ['tvguard','tvguard-remote','tvguard-agent-bridge','tvguard-remote-watchdog']:
        stub('etc/init.d/'+n,'exit 0')
    for n,cmd in {'id':'echo 0','uname':'echo aarch64','uci':'case "$*" in changes*|*.mac) :;; *) echo 0;; esac','jsonfilter':'cat','sync':':','sleep':':'}.items():
        stub('bin/'+n,cmd)
    for n,cmd in {'data':f'echo "persistent|{d}|mounted"','isolation-audit':'echo ok','fw':'echo allowed','status':'echo 120','ctl':f'cp {ram} {data}'}.items():
        stub('usr/libexec/tvguard'+('' if n=='ctl' else '-')+n,cmd)
    stub('bin/opkg',f'''[ ! -f fail ] || exit 1
case "$*" in
  install*) echo {new} > {build};;
  --force-downgrade*) echo {old} > {build};;
  *) exit 2;;
esac
echo reset > {config}
if [ -f regress ]; then sed -i s/USED_S=.*/USED_S=1/ {ram}; fi''')
    a=write('luci-app-tvguard_0.1.16-27_all.ipk','r27')
    n=write('luci-app-tvguard_0.1.18-3_all.ipk','r4')
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    write('candidate.sha256',digest(n)+'  '+n.name+'\n')
    script=Path('tools/n1-trial.sh').read_text().replace('77642bd8b1dccd4a6b0339cde583389a2f47fa754334ca5753a8bd24dcbc672a',digest(a))
    for prefix in ['/mnt/','/etc/','/var/run/','/usr/share/','/usr/libexec']:
        script=script.replace(prefix,tmp+prefix)
    write('trial',script.replace('PATH=/usr/sbin:',f'PATH={tmp}/bin:/usr/sbin:'))
    run('check')
    n.write_text('broken')
    run('upgrade',False)
    assert build.read_text()==old
    n.write_text('r4')
    write('fail','1')
    run('upgrade',False)
    (root/'fail').unlink()
    run('upgrade')
    assert config.read_text()=='stable-settings'
    ram.write_text(state.replace('120','799').replace('900','1800'))
    run('rollback')
    assert 'USED_S=799' in data.read_text() and 'BONUS_S=1800' in data.read_text()
    assert build.read_text().strip()==old
    write('regress','1')
    run('upgrade',False)
    assert len(list(root.glob('mnt/mmcblk2p4/tvguard-n1-snapshots/*/data.tar.gz')))==4
    (root/'regress').unlink()
    build.write_text('v0.1.17-r2-n1-candidate')
    ram.write_text(state)
    data.write_text(state)
    config.write_text('r2-existing-MAC-settings')
    stub('bin/uci','case "$*" in changes*) :;; *.mac) echo b0:41:1d:65:8b:94;; *) echo 0;; esac')
    run('upgrade')
    assert config.read_text()=='r2-existing-MAC-settings'
    assert build.read_text().strip()==new
    print('PASS: r2 MAC upgrade preserves config')
    build.write_text('v0.1.17-r3-n1-candidate')
    run('upgrade')
    assert config.read_text()=='r2-existing-MAC-settings'
    assert build.read_text().strip()==new
    print('PASS: r3 MAC upgrade preserves config')
    build.write_text('v0.1.18-r1-n1-candidate')
    run('upgrade')
    assert config.read_text()=='r2-existing-MAC-settings'
    assert build.read_text().strip()==new
    print('PASS: v0.1.18-r1 to r3 preserves saved settings and binding')
    build.write_text('v0.1.18-r2-n1-candidate')
    run('upgrade')
    assert config.read_text()=='r2-existing-MAC-settings'
    assert build.read_text().strip()==new
    print('PASS: v0.1.18-r2 to r3 preserves saved settings and binding')
    print('PASS: corrupt package, installer failure, config recovery, rollback retains new usage and bonus, regression detection')

# The v0.1.17-r4 installation is a supported source, not a downgrade target.
assert "v0.1.17-r4-n1-candidate" in Path("tools/n1-trial.sh").read_text()
