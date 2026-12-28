"""Ethernet samples against synthetic sysfs and a deterministic clock."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dd import link_stats


class LinkStats(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=Path.cwd())))
        self.nic = root / "eth0"
        (self.nic / "statistics").mkdir(parents=True)
        (self.nic / "device").mkdir()
        self.profile = {"interface": "eth0"}
        self.enterContext(patch.object(link_stats, "SYS_NET", root))
        self.enterContext(patch.object(link_stats.core, "hosts", return_value={"node": self.profile}))
        self.clock = 100.0
        self.enterContext(patch.object(link_stats.time, "monotonic", side_effect=lambda: self.clock))
        self.sleep = self.enterContext(patch.object(link_stats.time, "sleep", side_effect=self.advance))
        self.changes = {"statistics/rx_bytes": 25000100, "statistics/tx_bytes": 12500200}
        for field, value in {"type": 1, "carrier": 1, "operstate": "up", "ifindex": 4,
                             "speed": 1000, "statistics/rx_bytes": 100,
                             "statistics/tx_bytes": 200}.items():
            self.write(field, value)

    def write(self, field, value):
        (self.nic / field).write_text(f"{value}\n")

    def advance(self, seconds):
        self.clock += seconds + 0.5
        for field, value in self.changes.items():
            self.write(field, value)

    def error(self, expected, host="node", seconds=2):
        result = link_stats.sample(host, seconds)
        self.assertIs(result["ok"], False)
        self.assertEqual(result["error"], expected)

    def test_actual_duration_and_full_duplex(self):
        result = link_stats.sample("node")
        self.sleep.assert_called_once_with(2)
        self.assertIs(result["ok"], True)
        self.assertEqual(result["seconds"], 2.5)
        self.assertEqual(result["rx_mbps"], 80)
        self.assertEqual(result["tx_mbps"], 40)
        self.assertEqual(result["speed_mbps"], 1000)
        self.assertEqual(result["peak_percent"], 8)

    def test_transmit_peak(self):
        self.changes["statistics/tx_bytes"] = 50000200
        self.assertEqual(link_stats.sample("node")["peak_percent"], 16)

    def test_missing_speed(self):
        (self.nic / "speed").unlink()
        result = link_stats.sample("node")
        self.assertTrue(result["ok"])
        self.assertIsNone(result["speed_mbps"])
        self.assertIsNone(result["peak_percent"])

    def test_invalid_parameters(self):
        self.error("UNKNOWN_HOST", host="absent")
        for duration in [0, -1, 0.09, 30.1]:
            self.error("INVALID_DURATION", seconds=duration)
        self.profile["interface"] = "../eth0"
        self.error("INVALID_INTERFACE")
        self.sleep.assert_not_called()

    def test_wireless_or_non_ethernet(self):
        self.write("type", 772)
        self.error("INVALID_INTERFACE")
        self.write("type", 1)
        (self.nic / "wireless").mkdir()
        self.error("INVALID_INTERFACE")
        self.sleep.assert_not_called()

    def test_link_down(self):
        self.write("carrier", 0)
        self.error("LINK_DOWN")
        self.write("carrier", 1)
        self.write("operstate", "down")
        self.error("LINK_DOWN")

    def test_interface_replaced(self):
        self.changes["ifindex"] = 8
        self.error("LINK_CHANGED")

    def test_counter_reset(self):
        self.changes["statistics/tx_bytes"] = 0
        self.error("COUNTER_RESET")

    def test_missing_or_invalid_counter(self):
        self.write("statistics/rx_bytes", "invalid")
        self.error("STATS_UNAVAILABLE")
        (self.nic / "statistics/rx_bytes").unlink()
        self.error("STATS_UNAVAILABLE")
