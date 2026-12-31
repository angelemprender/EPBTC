"""Offline helper tests for the phase 3C harness. Not native networking evidence."""
import json
import pathlib
import struct
import unittest
from unittest.mock import patch
from phase3c_native import parse_event, has_transition, ipc_query, MAX

class FakeSocket:
    def __init__(self, response):
        body=json.dumps(response).encode()
        self.data=bytearray(struct.pack(">I",len(body))+body)
        self.sent=b""
    def __enter__(self):return self
    def __exit__(self,*_):pass
    def settimeout(self,_):pass
    def connect(self,p):self.path=p
    def sendall(self,data):self.sent+=data
    def recv(self,n):
        # Simulate fragmented frames.
        result=bytes(self.data[:min(n,3)]);del self.data[:min(n,3)]
        return result

class Helpers(unittest.TestCase):
    def test_block_connect_disconnect_and_mempool(self):
        for kind in b"CDAR":
            payload=bytes([kind])*32+bytes([kind])+(struct.pack("<Q",99) if kind in b"AR" else b"")
            e=parse_event([b"sequence",payload,struct.pack("<I",3)])
            self.assertEqual(e["kind"],chr(kind));self.assertEqual(e["sequence"],3)
            if kind in b"AR":self.assertEqual(e["mempool_sequence"],99)
    def test_hashblock(self):
        self.assertEqual(parse_event([b"hashblock",b"x"*32,b"\x00"*4])["hash"],(b"x"*32).hex())
    def test_invalid_event_frames(self):
        for frames in ([b"a"],[b"sequence",b"x"*33,b"0"*3],
            [b"hashblock",b"x"*31,b"0"*4],[b"sequence",b"x"*32+b"C"+b"0"*8,b"0"*4],
            [b"sequence",b"x"*32+b"A",b"0"*4],[b"bogus",b"x"*32,b"0"*4]):
            with self.subTest(frames=frames),self.assertRaises(ValueError):parse_event(frames)
    def test_order_and_tip(self):
        expected=[("old2","D"),("old1","D"),("new1","C"),("new2","C"),("new3","C")]
        seq=[{"topic":"sequence","hash":h,"kind":k} for h,k in expected]
        events=[{"topic":"sequence","hash":"previous","kind":"C"},*seq[:2],
                {"topic":"sequence","hash":"tx","kind":"A"},*seq[2:],
                {"topic":"hashblock","hash":"new3"}]
        self.assertTrue(has_transition(events,expected,"new3"))
        self.assertFalse(has_transition(events,expected,"new4"))
        self.assertFalse(has_transition(events,[expected[1],expected[0],*expected[2:]],"new3"))
        self.assertFalse(has_transition(events[:-1],expected,"new3"))
    def test_ipc_length_and_id(self):
        req={"version":1,"id":23,"command":{"op":"status"}}
        s=FakeSocket({"version":1,"id":23,"ok":True,"result":{"state":"observed"}})
        with patch("phase3c_native.socket.socket",return_value=s):
            self.assertEqual(ipc_query(pathlib.Path("/tmp/test.sock"),req),{"state":"observed"})
        size=struct.unpack(">I",s.sent[:4])[0];self.assertEqual(size,len(s.sent)-4)
        self.assertEqual(json.loads(s.sent[4:]),req)
    def test_ipc_invalid_response(self):
        req={"version":1,"id":23,"command":{"op":"status"}}
        for resp in ({"version":2,"id":23,"ok":True,"result":{}},
            {"version":1,"id":24,"ok":True,"result":{}},{"version":1,"id":23,"ok":False,"result":{}}):
            with patch("phase3c_native.socket.socket",return_value=FakeSocket(resp)),self.assertRaises(ValueError):
                ipc_query("/tmp/test.sock",req)
        for invalid in (0,MAX+1):
            s=FakeSocket({});s.data=bytearray(struct.pack(">I",invalid))
            with patch("phase3c_native.socket.socket",return_value=s),self.assertRaises(ValueError):
                ipc_query("/tmp/test.sock",req)
if __name__=="__main__":unittest.main(verbosity=2)
