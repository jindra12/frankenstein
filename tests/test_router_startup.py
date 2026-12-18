import errno
import importlib.util
from pathlib import Path
import socket
import unittest

spec = importlib.util.spec_from_file_location('router_startup', Path(__file__).resolve().parents[1]/'scripts/prepare-gpu-switch-startup.py')
startup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(startup)


class RouterStartupTests(unittest.TestCase):
    def test_existing_listener_is_rejected(self):
        with socket.socket() as server:
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind(('127.0.0.1', 0))
            server.listen()
            with self.assertRaises(OSError) as caught:
                startup.assert_router_port_free(server.getsockname()[1])
            self.assertEqual(caught.exception.errno, errno.EADDRINUSE)

    def test_recently_closed_connection_allows_restart(self):
        # The server actively closes an established connection, leaving its
        # local port in TIME_WAIT. No inference or production ports are used.
        with socket.socket() as server:
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind(('127.0.0.1', 0))
            address = server.getsockname()
            server.listen()
            with socket.create_connection(address) as client:
                accepted, _ = server.accept()
                with accepted:
                    accepted.shutdown(socket.SHUT_WR)
                    self.assertEqual(client.recv(1), b'')
        startup.assert_router_port_free(address[1])

    def test_startup_keeps_reasoning_efforts(self):
        capabilities = {'reasoning': True, 'reasoning_efforts': ['low', 'high', 'max']}
        original = {'models': {'qwen4': {'capabilities': capabilities}, 'chonk': {}},
                    'routing': {'router': {'settings': {'groups': {
                        'gpu-primary': {'members': ['qwen4']},
                        'bonus': {'members': ['chonk']}}}}}}
        configured = startup.configure_router(original)
        self.assertEqual(configured['models']['qwen4']['capabilities'], capabilities)
        self.assertEqual(configured['hooks']['on_startup']['preload'], ['qwen4'])
        self.assertEqual(original['routing']['router']['settings']['groups']['bonus']['members'], ['chonk'])


if __name__ == '__main__':
    unittest.main()
