#!/usr/bin/env python3
"""Deterministic concurrent storage writers in two disposable profile trees."""
from pathlib import Path
from shutil import which
import os
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (ROOT / 'root/usr/libexec/tvguard-data',
           ROOT / 'profiles/n1/root/usr/libexec/tvguard-data')

def wait_for(predicate, timeout=8):
    deadline = time.monotonic()+timeout
    while time.monotonic()<deadline:
        if predicate():
            return
        time.sleep(.01)
    raise AssertionError('fixture synchronization timeout')

def check(profile, source):
    with tempfile.TemporaryDirectory(prefix='tvguard-writer-') as directory:
        r = Path(directory)
        for d in ('etc/config', 'etc/tvguard', 'mmc/tvguard', 'run', 'bin', 'signals'):
            (r/d).mkdir(parents=True)
        config = r/'etc/config/tvguard'
        persistent = r/('etc/tvguard' if profile=='x86' else 'mmc/tvguard')
        (persistent/'config').mkdir()
        mirror = persistent/'config/tvguard'
        volatile = r/'run/tvguard-data'
        mounts = r/'mounts'
        mounts.write_text(f'/dev/mmcblk2p4 {r}/mmc xfs rw 0 0\n')
        ready = r/'ready'
        ready.touch()
        storage = r/'bin/storage'
        storage.write_text(f'#!/bin/sh\ntest -e "{ready}"\n')
        storage.chmod(0o755)
        cp = r/'bin/cp'
        cp.write_text(f'''#!/bin/sh
set -eu
"{which('cp')}" "$@"
case "${{TEST_MODE:-}}" in
  barrier)
    if [ "$TEST_WRITER" = A ]; then
      printf '%s\\n' "$2" > "$SIGNALS/copied"
      while [ ! -e "$SIGNALS/release" ]; do sleep .01; done
    fi;;
  mutate) printf 'live-B\\n' > "$1";;
  fail) exit 27;;
  absent) printf 'new-volatile-live\\n' > "$ABSENT_TARGET";;
esac
''')
        cp.chmod(0o755)
        flock = r/'bin/flock'
        flock.write_text(f'''#!/bin/sh
if [ "${{TEST_MODE:-}}" = timeout ]; then
  echo attempt >> "$SIGNALS/attempts"
  exit 1
fi
"{which('flock')}" "$@"
rc=$?
if [ "$rc" != 0 ] && [ "${{TEST_WRITER:-}}" = B ]; then
  : > "$SIGNALS/blocked"
fi
exit "$rc"
''')
        flock.chmod(0o755)
        sleeper = r/'bin/sleep'
        sleeper.write_text(f'''#!/bin/sh
[ "${{TEST_MODE:-}}" != timeout ] || exit 0
exec "{which('sleep')}" "$@"
''')
        sleeper.chmod(0o755)
        script = r/'writer'
        s=source.read_text()
        replacements = [
            ('PATH=/usr/sbin:/usr/bin:/sbin:/bin', f'PATH={r}/bin:/usr/sbin:/usr/bin:/sbin:/bin'),
            ('/usr/libexec/tvguard-x86-storage', str(storage)),
            ('/etc/config/tvguard', str(config)),
            ('/etc/.tvguard-config-v1', str(r/'etc/.tvguard-config-v1')),
            ('/etc/tvguard', str(r/'etc/tvguard')),
            ('/mnt/mmcblk2p4', str(r/'mmc')),
            ('/var/run/tvguard-data', str(volatile)),
            ('/usr/share/tvguard/default-config', str(r/'default')),
            ('/proc/mounts', str(mounts)),
        ]
        for a,b in replacements: s=s.replace(a,b)
        script.write_text(s)
        env=dict(os.environ,SIGNALS=str(r/'signals'),ABSENT_TARGET=str(volatile/'state'))
        def launch(action, mode='', writer=''):
            return subprocess.Popen(['dash',str(script),action],env=dict(env,TEST_MODE=mode,TEST_WRITER=writer),
                                    stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        def finish(p, code=0):
            out,err=p.communicate(timeout=12)
            assert (p.returncode==0)==(code==0),(profile,p.returncode,out,err)
        def sync(action,mode='',code=0): finish(launch(action,mode),code)
        def verify(content):
            assert mirror.read_text()==content,(profile,mirror.read_text(),content)
            assert mirror.stat().st_mode&0o777==0o600
            assert sorted(p.name for p in mirror.parent.iterdir())==['tvguard']
        def overlap(change=False):
            # The old implementation always lets B finish and move A's literal
            # "tvguard.$" before A can resume. New code reports B lock contention.
            signals=r/'signals'
            for n in ('copied','release','blocked'):
                (signals/n).unlink(missing_ok=True)
            config.write_text('live-A\n')
            mirror.write_text('previous\n')
            a=launch('backup-config','barrier','A')
            b=None
            try:
                wait_for(lambda:(signals/'copied').exists())
                if change: config.write_text('live-B\n')
                b=launch('config-sync','barrier','B')
                wait_for(lambda:(signals/'blocked').exists() or b.poll() is not None)
                (signals/'release').touch()
                finish(a,code=int(change))
                finish(b)
                verify('live-B\n' if change else 'live-A\n')
                assert (signals/'blocked').exists(), 'second writer escaped exclusive lock'
            finally:
                (signals/'release').touch()
                for p in (a,b):
                    if p is not None and p.poll() is None:
                        p.kill()
                        p.communicate()
        overlap()
        overlap(change=True)
        config.write_text('live-A\n')
        sync('backup-config','fail',code=1)
        verify('live-B\n')
        sync('backup-config','mutate',code=1)
        verify('live-B\n')
        config.write_text('live-A\n')
        sync('backup-config','timeout',code=1)
        assert len((r/'signals/attempts').read_text().splitlines())==10
        verify('live-B\n')
        sync('backup-config')
        verify('live-A\n')
        # A fallback state produced by a separate live writer during seeding
        # must not be overwritten by the stale legacy copy.
        ready.unlink()
        mounts.write_text('')
        (r/'etc/tvguard/state').write_text('legacy\n')
        sync('prepare','absent')
        assert (volatile/'state').read_text()=='new-volatile-live\n'
        assert sorted(p.name for p in volatile.iterdir())==['state']
        # A read-only status call still works even while lock attempts would fail.
        sync('status','timeout')
        print(f'PASS {profile}: serialized backup/config-sync; latest live mirror; lock timeout; copy failure/changed bytes cleanup; atomic absent-only seed')

for profile,source in zip(('x86','n1'),SOURCES):
    check(profile,source)
