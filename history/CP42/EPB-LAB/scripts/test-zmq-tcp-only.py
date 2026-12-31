#!/usr/bin/env python3
"""Explicit partial baseline for a laboratory where AF_UNIX is denied.
Reuses upstream ZMQTest cases without editing upstream or claiming that the
complete interface_zmq.py passed. All node peers and publishers are local regtest.
"""
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
functional = root / '.build' / 'bitcoin-baseline' / 'test' / 'functional'
sys.path.insert(0, str(functional))
from interface_zmq import ZMQTest, MiniWallet, zmq  # exact upstream baseline

class ZMQTCPOnly(ZMQTest):
    def set_test_params(self):
        super().set_test_params()

    def run_test(self):
        self.wallet = MiniWallet(self.nodes[0])
        self.ctx = zmq.Context()
        try:
            self.log.info('PARTIAL baseline: omits only UNIX-domain transport case; not a full upstream interface_zmq pass')
            self.test_basic(unix=False)
            self.test_sequence()
            self.test_mempool_sync()
            self.test_reorg()
            self.test_multiple_interfaces()
            self.test_ipv6()
        finally:
            self.ctx.destroy(linger=None)

if __name__ == '__main__':
    ZMQTCPOnly(str(functional / 'interface_zmq.py')).main()
