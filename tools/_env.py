import sys, os
_p = '/home/user/pylibs'
if _p not in sys.path:
    sys.path.insert(0, _p)
_t = os.path.dirname(os.path.abspath(__file__))
if _t not in sys.path:
    sys.path.insert(0, _t)
