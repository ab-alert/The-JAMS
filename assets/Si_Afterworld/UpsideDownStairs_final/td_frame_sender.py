# TouchDesigner -> USD Composer live video bridge (sender, runs in TouchDesigner)
# Replaces NDI. Start the receiver in Composer FIRST, then run in the TD Textport (Alt+T):
#   exec(open(r'C:/path/to/td_frame_sender.py').read())
# It builds:  portal_out -> portal_small (Resolution TOP) + portal_sender (Execute DAT)
# and streams portal_small to Composer on 127.0.0.1:9100 every frame.

SOURCE = '/project1/portal_out'      # the TOP to send
W, H = 640, 360                      # size sent to Composer (bigger = sharper but slower)
SEND_EVERY = 2                       # 1 = every frame, 2 = every 2nd frame (30 fps)

p = op('/project1')
for n in ('portal_small', 'portal_sender'):
    if p.op(n): p.op(n).destroy()

src = op(SOURCE)
small = p.create(resolutionTOP, 'portal_small')
small.inputConnectors[0].connect(src)
try:
    small.par.outputresolution = 'custom'; small.par.resolutionw = W; small.par.resolutionh = H
except Exception as e:
    print('bridge: set the size of portal_small by hand ->', e)
small.nodeX, small.nodeY = src.nodeX, src.nodeY - 200

sender = p.create(executeDAT, 'portal_sender')
sender.nodeX, sender.nodeY = src.nodeX + 200, src.nodeY - 200
sender.text = '''import socket, struct
import numpy as np
S = {'sock': None, 'wait': 0, 'n': 0}
EVERY = %d

def _connect():
    try:
        s = socket.create_connection(('127.0.0.1', 9100), timeout=0.05)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        s.settimeout(1.0)
        S['sock'] = s
        print('bridge: connected to Composer')
    except Exception:
        S['sock'] = None

def onFrameEnd(frame):
    S['n'] += 1
    if S['n'] %% EVERY:
        return
    if S['sock'] is None:
        S['wait'] -= 1
        if S['wait'] > 0:
            return
        S['wait'] = 60                      # try to (re)connect about once a second
        _connect()
        if S['sock'] is None:
            return
    a = op('portal_small').numpyArray(delayed=True)
    if a is None:
        return
    a = (np.clip(a[::-1], 0, 1) * 255).astype(np.uint8)    # TD rows are bottom-up
    h, w = a.shape[0], a.shape[1]
    try:
        S['sock'].sendall(struct.pack('>4sII', b'TDFR', w, h) + a.tobytes())
    except Exception:
        try: S['sock'].close()
        except Exception: pass
        S['sock'] = None
        print('bridge: Composer disconnected, will retry')
    return
''' % SEND_EVERY
for par, v in (('framestart', False), ('frameend', True), ('active', True)):
    try: setattr(sender.par, par, v)
    except Exception as e: print('bridge: could not set', par, '->', e)
print('bridge: sending', SOURCE, 'as', W, 'x', H, 'to 127.0.0.1:9100 (start the Composer receiver first)')
