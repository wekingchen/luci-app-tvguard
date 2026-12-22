import io, tarfile, sys, subprocess
with tarfile.open(sys.argv[1]) as outer:
    def unpack(n):
        return tarfile.open(fileobj=io.BytesIO(outer.extractfile('./'+n+'.tar.gz').read()))
    data,control=unpack('data'),unpack('control')
    assert b'Architecture: all\n' in control.extractfile('./control').read()
    assert b'/mnt/mmcblk2p4' in data.extractfile('./usr/libexec/tvguard-data').read()
    assert b'v0.1.17-r2-n1-candidate' in data.extractfile('./usr/share/tvguard/build-id').read()
    for name in ('preinst','postinst','prerm'):
        subprocess.run(['dash','-n'],input=control.extractfile('./'+name).read(),check=True)
    for name in ('tvguard-fw-r27','tvguard-isolation-audit-r27','tvguard-device','tvguard-fw-legacy','tvguardctl','tvguard-status','tvguard-data','tvguard-remote-admin'):
        entry=data.getmember('./usr/libexec/'+name)
        assert entry.mode & 0o111
        subprocess.run(['dash','-n'],input=data.extractfile(entry).read(),check=True)
    assert not any(m.name.endswith('agent-bridge.key') for m in data)
print('PASS: N1 storage profile and executable payload')
