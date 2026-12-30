"""Run the real consent, stdio peer and isolated workers with a local SSH stand-in."""
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import threading
import time

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from dd import core, input_share as share, pair_keys


def endpoint(role):
    # All three child processes inherit a unique scratch home. No real SSH.
    if role == 'peer':
        os.environ.update(DD_PEER_ID='sender', SSH_CONNECTION='192.168.99.1 1024 192.168.99.2 22')
        if (tmp / 'cut-once').exists():
            # Abrupt exit closes the actual pipes and the peer socket. Keep
            # the separately launched receiver alive until it observes EOF.
            def disconnect():
                while not (tmp / 'cut-now').exists():
                    time.sleep(.02)
                (tmp / 'cut-once').unlink()
                os._exit(255)
            threading.Thread(target=disconnect, daemon=True).start()
        if not (tmp / 'full').exists():
            return share.backend.peer()
        from contextlib import nullcontext
        from dd import input_power
        input_power.power_watch = lambda: nullcontext((tmp / 'sleep-now').exists)
        with (tmp / 'received').open('wb') as log:
            def wake(peer, pin):
                assert peer == 'sender'
                nonlocal receiver
                if (tmp / 'boot').exists():
                    return (tmp / 'boot').read_text()
                receiver = subprocess.Popen([sys.executable, __file__, '--lab', 'auto', pin],
                                 env=environment(tmp, 'receive'), stdin=subprocess.PIPE, stdout=log)
                return 'STARTING'
            receiver = None
            share.request_receiver = wake
            try:
                return share.backend.peer()
            finally:
                if receiver:
                    receiver.stdin.close()
                    receiver.wait(3)
    resume = sys.argv[3] if len(sys.argv) > 3 else None
    engine = share.engine
    def simulated(binary, side, profile=None):
        assert profile and len(profile) == 64
        return engine(binary, side, simulate=True)
    share.engine = simulated
    if role == 'edit':
        config = core.config()
        config.setdefault('peer_permissions', {})['unrelated'] = ['catalog.list']
        core.save_config(config)
        return 0
    if role == 'auto':
        return share.run('sender', 'receive', paired=resume)
    if role == 'prepare':
        control, shell = [pair_keys.ensure('sender', kind)[1] for kind in ('control', 'waypipe')]
        pair_keys.authorize('sender', '192.168.99.1', control, shell)
        core.save_config(dict(schema=1, hosts={}, peer_permissions={'sender': ['catalog.list', 'app.prepare']}))
        return 0
    if role == 'receive' and resume:
        return share.run('sender', 'receive', resume)
    if role in ('receive', 'downgrade'):
        _, key = pair_keys.ensure('sender', 'control')
        pair_keys.authorize('sender', '192.168.99.1', key)
        core.save_config(dict(schema=1, hosts={}, peer_permissions={'sender': ['catalog.list']}))
        return 0 if role == 'downgrade' else share.run('sender', 'receive')
    core.save_config(dict(schema=1, hosts={'target': dict(
        name='Target', user='target', address='192.168.99.2', interface='enp1s0',
        control_key='/unused', permissions=['catalog.list'])}))
    _, key = pair_keys.ensure('target', 'control')
    (Path.home() / '.ssh/known_hosts').write_text('192.168.99.2 ' + key + '\n')
    def route(host, operation):
        if resume and not (tmp / 'full').exists() and not (tmp / 'receive' / 'dd-input-sender').exists():
            raise ValueError('ROUTE_MISMATCH')
        return []
    share.backend._ssh = route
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
                expect(sender, 'ENTERED')
                # Editing a different host must not tear down an active connection.
                subprocess.run([sys.executable, __file__, '--lab', 'edit'],
                               env=environment(tmp, 'send'), check=True)
                time.sleep(6)
                assert sender.poll() is None and receiver.poll() is None
                sender.stdin.close()
                assert sender.wait(2) == 0
                receiver.wait(3)
                print('Both stopped')
        outgoing, incoming = sender.profile, receiver.profile
        with start('receive', incoming) as restricted:
            expect(restricted, 'DENIED')
        subprocess.run([sys.executable, __file__, '--lab', 'prepare'],
                       env=environment(tmp, 'receive'), check=True)
        with start('send', outgoing) as sender:
            expect(sender, 'RETRY')
            with start('receive', incoming) as receiver:
                expect(receiver, 'STANDBY')
                for proc in (sender, receiver):
                    expect(proc, 'PORTAL')
                    expect(proc, 'ARMED')
                expect(receiver, 'ENTERED')
                expect(sender, 'ENTERED')
                receiver.stdin.close()
                assert receiver.wait(2) == 0
                sender.wait(3)
        (tmp / 'cut-once').touch()
        with start('receive', incoming) as first:
            expect(first, 'STANDBY')
            with start('send', outgoing) as sender:
                for proc in (sender, first):
                    expect(proc, 'PORTAL')
                    expect(proc, 'ARMED')
                expect(first, 'ENTERED')
                expect(sender, 'ENTERED')
                (tmp / 'cut-now').touch()
                expect(sender, 'RECONNECT')
                assert not (tmp / 'cut-once').exists()
                first.wait(3)
                with start('receive', incoming) as second:
                    expect(second, 'STANDBY')
                    for proc in (sender, second):
                        expect(proc, 'PORTAL')
                        expect(proc, 'ARMED')
                    expect(second, 'ENTERED')
                    expect(sender, 'ENTERED')
                    assert sender.profile == outgoing
                    second.stdin.close()
                    assert second.wait(2) == 0
                    sender.wait(3)
                    assert not sender.stdout.read(), 'receiver stop replayed the session'
        print('Transport loss recovered with one sender, receiver stop respected')
        with start('send', '0' * 64) as stale:
            expect(stale, 'STALE')
            assert stale.wait(2) == 1
        with start('send', outgoing) as sender:
            expect(sender, 'RETRY')
            sender.stdin.close()
            assert sender.wait(2) == 0
        print('Delayed peer, stale profile and cancelled retry verified')
        subprocess.run([sys.executable, __file__, '--lab', 'downgrade'],
                       env=environment(tmp, 'receive'), check=True)
        with start('send') as sender:
            expect(sender, 'DENIED')
        subprocess.run([sys.executable, __file__, '--lab', 'prepare'],
                       env=environment(tmp, 'receive'), check=True)
        (tmp / 'full').touch()
        with start('send') as sender:
            expect(sender, 'PORTAL')
            expect(sender, 'ARMED')
            expect(sender, 'ENTERED')
            deadline = time.monotonic() + 5
            while 'ENTERED' not in (tmp / 'received').read_text().splitlines():
                assert time.monotonic() < deadline
                time.sleep(.05)
            sender.stdin.close()
            assert sender.wait(3) == 0
        print('Paired receiver started on demand')
        # Same sender process throughout: no route, SSH available before
        # Shell, locked desktop, unlocked desktop. No receiver pre-launched.
        (tmp / 'full').unlink()
        (tmp / 'boot').write_text('REMOTE_BRIDGE')
        with start('send', outgoing) as sender:
            expect(sender, 'RETRY')
            (tmp / 'full').touch()
            expect(sender, 'WAIT_GNOME')
            (tmp / 'boot').write_text('SESSION_LOCKED')
            expect(sender, 'WAIT_UNLOCK')
            assert not (tmp / 'received').read_bytes()
            (tmp / 'boot').unlink()
            expect(sender, 'PORTAL')
            expect(sender, 'ARMED')
            expect(sender, 'ENTERED')
            deadline = time.monotonic() + 5
            while 'ENTERED' not in (tmp / 'received').read_text().splitlines():
                assert time.monotonic() < deadline
                time.sleep(.05)
            assert sender.profile == outgoing
            (tmp / 'boot').write_text('SESSION_LOCKED')
            (tmp / 'sleep-now').touch()
            expect(sender, 'RECONNECT')
            (tmp / 'sleep-now').unlink()
            expect(sender, 'WAIT_UNLOCK')
            (tmp / 'boot').unlink()
            expect(sender, 'PORTAL')
            expect(sender, 'ARMED')
            expect(sender, 'ENTERED')
            deadline = time.monotonic() + 5
            while 'ENTERED' not in (tmp / 'received').read_text().splitlines():
                assert time.monotonic() < deadline
                time.sleep(.05)
            assert sender.profile == outgoing
            sender.stdin.close()
            assert sender.wait(3) == 0
        print('Delayed boot, sleep and unlock reached ENTERED with one sender')


if __name__ == '__main__':
    if sys.argv[1] == '--lab':
        tmp = Path(os.environ['LAB_ROOT'])
        assert tmp.parent == Path('/tmp') and tmp.name.startswith('dd-share-')
        assert Path.home() in (tmp / 'send', tmp / 'receive') and Path.home() == core._file().parents[1]
        sys.exit(endpoint(sys.argv[2]))
    lab(Path(sys.argv[1]).resolve())
