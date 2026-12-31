# -*- coding: utf-8 -*-
"""本机地址与访问 URL 测试。"""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core import netinfo  # noqa: E402


class AccessUrlsTest(unittest.TestCase):

    def test_wildcard_host_expands_to_loopback_and_lan(self):
        with mock.patch.object(netinfo, "lan_addresses",
                               return_value=["192.168.1.158", "10.0.0.5"]):
            urls = netinfo.access_urls("0.0.0.0", 8001)
        self.assertEqual(urls, ["http://127.0.0.1:8001/admin",
                                "http://192.168.1.158:8001/admin",
                                "http://10.0.0.5:8001/admin"])

    def test_wildcard_host_without_lan_still_gives_loopback(self):
        with mock.patch.object(netinfo, "lan_addresses", return_value=[]):
            self.assertEqual(netinfo.access_urls("0.0.0.0", 8001),
                             ["http://127.0.0.1:8001/admin"])

    def test_loopback_host_stays_loopback(self):
        self.assertEqual(netinfo.access_urls("127.0.0.1", 8001),
                         ["http://127.0.0.1:8001/admin"])
        self.assertEqual(netinfo.access_urls("localhost", 8001),
                         ["http://127.0.0.1:8001/admin"])

    def test_explicit_host_is_kept(self):
        self.assertEqual(netinfo.access_urls("192.168.1.158", 8001),
                         ["http://192.168.1.158:8001/admin"])

    def test_custom_path(self):
        self.assertEqual(netinfo.access_urls("127.0.0.1", 8001, "/api/v1"),
                         ["http://127.0.0.1:8001/api/v1"])


class LoopbackHostTest(unittest.TestCase):

    def test_loopback_hosts(self):
        for host in ("127.0.0.1", "localhost", "::1", " 127.0.0.1 "):
            with self.subTest(host=host):
                self.assertTrue(netinfo.is_loopback_host(host))

    def test_lan_hosts(self):
        for host in ("0.0.0.0", "::", "192.168.1.158", ""):
            with self.subTest(host=host):
                self.assertFalse(netinfo.is_loopback_host(host))


class PortInUseTest(unittest.TestCase):

    def test_detects_listening_port(self):
        import socket
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        port = sock.getsockname()[1]
        try:
            self.assertTrue(netinfo.port_in_use("127.0.0.1", port))
        finally:
            sock.close()

    def test_free_port_is_not_in_use(self):
        import socket
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        self.assertFalse(netinfo.port_in_use("127.0.0.1", port))


class LanAddressesTest(unittest.TestCase):

    def test_skips_loopback_and_duplicates(self):
        with mock.patch.object(netinfo, "_default_route_address",
                               return_value="192.168.1.158"), \
                mock.patch.object(netinfo.socket, "getaddrinfo",
                                  return_value=[
                                      (2, 1, 6, "", ("192.168.1.158", 0)),
                                      (2, 1, 6, "", ("127.0.0.1", 0)),
                                      (2, 1, 6, "", ("10.0.0.5", 0))]):
            self.assertEqual(netinfo.lan_addresses(),
                             ["192.168.1.158", "10.0.0.5"])

    def test_default_route_failure_is_tolerated(self):
        with mock.patch.object(netinfo, "_default_route_address",
                               return_value=None), \
                mock.patch.object(netinfo.socket, "getaddrinfo",
                                  side_effect=OSError("no dns")):
            self.assertEqual(netinfo.lan_addresses(), [])


if __name__ == "__main__":
    unittest.main()
