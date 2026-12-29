"""No GPU, DLL, ComfyUI or model required."""
from pathlib import Path
import os
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bridge

FAKE = """
import mmap,os,struct,time
with open(os.environ['DLSSNR_SHM'],'r+b') as f, mmap.mmap(f.fileno(),0) as b:
    def get(off): return struct.unpack_from('<I',b,off)[0]
    def put(off,val): struct.pack_into('<I',b,off,val)
    scenario=os.environ['SCENARIO']
    put(4,37 if scenario=='old' else 38)
    put(0,0x32524E47)
    if scenario=='old':quit()
    put(176,4)
    while not get(28):
        req=get(8)
        if not req or get(12)==req:
            time.sleep(.002)
            continue
        w,h=get(16),get(20)
        assert get(24)==1 and get(60)==1 and get(1860)==0
        start=65536
        out=start+7680*4320*8
        data=b[start:start+4*w*h]
        b[out:out+len(data)]=data[::-1]
        put(1884,w+(scenario=='size'))
        put(1888,h)
        put(180,1)
        put(184,int(scenario!='copy'))
        put(1872,0 if scenario=='retry' and req==1 else req)
        put(12,req)
"""

class Protocol(unittest.TestCase):
    def call(self,scenario):
        data=bytes((2,5,10,255))*320*320
        cmd=[sys.executable,'-c',FAKE]
        with patch.object(bridge,'launch_config',return_value=(cmd,dict(os.environ,SCENARIO=scenario))):
            self.assertEqual(bridge.render(data,320,320,timeout=4),data[::-1])

    def test_handshake(self): self.call('ok')
    def test_settle(self): self.call('retry')
    def test_mismatch(self):
        with self.assertRaises(RuntimeError): self.call('old')
    def test_dimensions(self):
        with self.assertRaisesRegex(RuntimeError,'dimensions'): self.call('size')
    def test_pass_through(self):
        with self.assertRaisesRegex(RuntimeError,'neural evaluation'): self.call('copy')
    def test_invalid_frame(self):
        with self.assertRaises(ValueError): bridge.render(b'',0,0)

if __name__=='__main__':unittest.main()
