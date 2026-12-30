"""Run the real consent, stdio peer and isolated workers with a local SSH stand-in."""
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import time

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from dd import core, input_share as share, pair_keys


def endpoint(role):
    # All three child processes inherit a unique scratch home. No real SSH.
    if role == 'peer':
        os.environ.update(DD_PEER_ID='sender', SSH_CONNECTION='192.168.99.1 1024 192.168.99.2 22')
        return share.backend.peer()
    resume = sys.argv[3] if len(sys.argv) > 3 else None
    engine = share.engine
    share.engine = lambda binary, side, profile=None: engine(binary, side, simulate=True)
    if role == 'receive':
        _, key = pair_keys.ensure('sender', 'control')
        pair_keys.authorize('sender', '192.168.99.1', key)
        core.save_config(dict(schema=1, hosts={}, peer_permissions={'sender': ['catalog.list']}))
        return share.run('sender', 'receive', resume)
    core.save_config(dict(schema=1, hosts={'target': dict(
        name='Target', user='target', address='192.168.99.2', interface='enp1s0',
        control_key='/unused', permissions=['catalog.list'])}))
    _, key = pair_keys.ensure('target', 'control')
    (Path.home() / '.ssh/known_hosts').write_text('192.168.99.2 ' + key + '\n')
    share.backend._ssh = lambda host, operation: []
    original = share.child

    def local(cmd, **kwargs):
        if cmd[0] == 'ssh':
            cmd = [sys.executable, __file__, '--lab', 'peer']
            kwargs['env'] = environment(Path(os.environ['HOME']).parent, 'receive')
        return original(cmd, **kwargs)

    share.child = local
    return share.run('target', 'left', resume)


def environment(tmp, role):
    home = tmp / role
    return dict(HOME=str(home), XDG_RUNTIME_DIR=str(home), XDG_CONFIG_HOME=str(home),
                PATH=f'{tmp}:/usr/bin', LAB_ROOT=str(tmp))


def expect(proc, expected):
    if not select.select([proc.stdout], [], [], 7)[0]:
        raise TimeoutError(expected)
    line = proc.stdout.readline().strip().decode()
    if line.startswith('PROFILE '):
        assert len(line) == 72
        proc.profile = line[8:]
        return expect(proc, expected)
    print(expected, line, flush=True)
    assert line == expected


def lab(binary):
    with tempfile.TemporaryDirectory(prefix='dd-share-', dir='/tmp') as temp:
        tmp = Path(temp)
        (tmp / 'lan-mouse').symlink_to(binary)
        for role in ['receive', 'send']:
            (tmp / role).mkdir(mode=0o700)

        def start(role, *args):
            return share.child([sys.executable, __file__, '--lab', role, *args], env=environment(tmp, role),
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        with start('receive') as receiver:
            expect(receiver, 'WAITING')
            with start('send') as sender:
                for proc in (sender, receiver):
                    expect(proc, 'PORTAL')
                    expect(proc, 'ARMED')
                expect(receiver, 'ENTERED')
                time.sleep(.3)
                assert sender.poll() is None and receiver.poll() is None
                sender.stdin.close()
                assert sender.wait(2) == 0
                receiver.wait(3)
                print('Both stopped')
        outgoing, incoming = sender.profile, receiver.profile
        with start('send', outgoing) as sender:
            expect(sender, 'RETRY')
            with start('receive', incoming) as receiver:
                expect(receiver, 'STANDBY')
                for proc in (sender, receiver):
                    expect(proc, 'PORTAL')
                    expect(proc, 'ARMED')
                expect(receiver, 'ENTERED')
                receiver.stdin.close()
                assert receiver.wait(2) == 0
                sender.wait(3)
        with start('send', '0' * 64) as stale:
            expect(stale, 'STALE')
            assert stale.wait(2) == 1
        with start('send', outgoing) as sender:
            expect(sender, 'RETRY')
            sender.stdin.close()
            assert sender.wait(2) == 0
        print('Delayed peer, stale profile and cancelled retry verified')


if __name__ == '__main__':
    if sys.argv[1] == '--lab':
        tmp = Path(os.environ['LAB_ROOT'])
        assert tmp.parent == Path('/tmp') and tmp.name.startswith('dd-share-')
        assert Path.home() in (tmp / 'send', tmp / 'receive') and Path.home() == core._file().parents[1]
        sys.exit(endpoint(sys.argv[2]))
    lab(Path(sys.argv[1]).resolve())
