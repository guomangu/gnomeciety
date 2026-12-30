"""Real Lan Mouse, synthetic devices, private namespaces. Exercise a silent link."""
from pathlib import Path
import select
import socket
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dd.input_share import engine, child

binary = Path(sys.argv[1]).resolve()
a, local = socket.socketpair()
b, distant = socket.socketpair()
with a, b, local, distant, child(engine(binary, 'left', True), stdin=a, stdout=a, stderr=-1) as sender, \
        child(engine(binary, 'receive', True), stdin=b, stdout=b, stderr=-1) as receiver:
    a.close()
    b.close()
    end = time.monotonic() + 7
    states = set()
    entered = {('send', b'ENTERED'), ('receive', b'ENTERED')}
    while time.monotonic() < end:
        for fd in select.select([sender.stderr, receiver.stderr, local, distant], [], [], .1)[0]:
            if fd in (local, distant):
                data = fd.recv(65536)
                if not data:
                    raise RuntimeError('link closed')
                (local if fd == distant else distant).sendall(data)
                continue
            line = fd.readline()
            if not line:
                raise RuntimeError('adapter stopped')
            role = 'send' if fd == sender.stderr else 'receive'
            print(role, line.decode().strip(), flush=True)
            states.add((role, line.strip()))
        if entered <= states:
            break
    assert ('send', b'ARMED') in states and ('receive', b'ARMED') in states
    assert entered <= states
    # Keep both sockets open but stop forwarding in either direction.
    start = time.monotonic()
    for proc in (receiver, sender):
        assert proc.wait(timeout=2 - (time.monotonic() - start)) != 0
    print('Both stopped after %.3f s' % (time.monotonic() - start))
