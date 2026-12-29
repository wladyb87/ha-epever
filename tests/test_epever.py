"""Tests for RTU frames, original register map, status and polling logic."""
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

# Import the pure modules without Home Assistant's integration entry point.
PACKAGE_DIR = Path(__file__).resolve().parents[1] / "custom_components" / "epever"
package = types.ModuleType("epever_test")
package.__path__ = [str(PACKAGE_DIR)]
sys.modules[package.__name__] = package
const = importlib.import_module("epever_test.const")
rtu = importlib.import_module("epever_test.modbus_rtu")
poller_module = importlib.import_module("epever_test.poller")


class RegisterTests(unittest.TestCase):
    def test_exact_yaml(self):
        actual = [(s["address"], s["kind"], s["count"], s["scale"], s.get("scan_interval", 30)) for s in const.SENSORS]
        expected = [
            (12544, "u16", 1, .01, 30), (12545, "u16", 1, .01, 30),
            (12546, "u32_swap", 2, .01, 30), (12549, "u16", 1, .01, 30),
            (12550, "u32_swap", 2, .01, 30), (13082, "u16", 1, .01, 30),
            (12561, "i16", 1, .01, 30), (13068, "u32_swap", 2, .01, 60),
            (13070, "u32_swap", 2, .01, 300), (13072, "u32_swap", 2, .01, 300),
            (13074, "u32_swap", 2, .01, 300), (12800, "u16", 1, 1, 30),
            (12801, "u16", 1, 1, 30),
        ]
        self.assertEqual(actual, expected)
        self.assertEqual(const.MESSAGE_WAIT_SECONDS, .05)
        self.assertEqual(len({s["key"] for s in const.SENSORS}), 13)

    def test_unsigned(self):
        self.assertEqual(rtu.decode_registers([5150], "u16", .01), 51.5)

    def test_signed(self):
        self.assertEqual(rtu.decode_registers([65536-525], "i16", .01), -5.25)

    def test_swapped_32bit(self):
        self.assertEqual(rtu.decode_registers([0x0001, 0x0002], "u32_swap", .01), 1310.73)
        self.assertEqual(rtu.decode_registers([1000, 0], "u32_swap", .01), 10.0)

    def test_status_matches_templates_for_every_uint16(self):
        phases = ["Non in carica", "Float", "Boost", "Equalizzazione"]
        batteries = ["Normale", "Sovratensione", "Sottotensione", "Scarica eccessiva", "Anomalia batteria"]
        for i in range(65536):
            self.assertEqual(poller_module.charge_phase(i), phases[(i // 4) % 4])
            j = i % 16
            self.assertEqual(poller_module.battery_status(i), batteries[j] if j < 5 else f"Stato sconosciuto ({j})")

    def test_missing_status(self):
        self.assertEqual(poller_module.charge_phase(None), "Non disponibile")
        self.assertIsNone(poller_module.battery_status(None))


class FakeSerial:
    def __init__(self, response, **settings):
        self.data = bytearray(response)
        self.settings = settings
        self.timeout = settings["timeout"]
        self.writes = []
        self.closed = False

    def reset_input_buffer(self):
        pass

    def write(self, request):
        self.writes.append(request)
        return len(request)

    def flush(self):
        pass

    def read(self, size):
        data = bytes(self.data[:size])
        del self.data[:size]
        return data

    def close(self):
        self.closed = True


class SerialTests(unittest.TestCase):
    def client(self, response):
        state = {}
        def create(**kwargs):
            state["serial"] = FakeSerial(response, **kwargs)
            return state["serial"]
        module = types.SimpleNamespace(
            Serial=create, SerialException=type("SerialException", (OSError,), {}),
            EIGHTBITS=8, PARITY_NONE="N", STOPBITS_ONE=1)
        return state, patch.dict(sys.modules, {"serial": module})

    def test_crc_known_vector(self):
        self.assertEqual(rtu.crc16(bytes.fromhex("01030000000a")), 0xCDC5)

    def test_request_response_and_settings(self):
        state, mock = self.client(rtu.with_crc(bytes.fromhex("01040400010002")))
        with mock, rtu.EpeverSerial("/dev/ttyACM0", 115200, 3) as client:
            self.assertEqual(client.read_input_registers(1, 12546, 2), [1, 2])
        fake = state["serial"]
        self.assertEqual(fake.writes, [rtu.with_crc(bytes.fromhex("010431020002"))])
        self.assertEqual(fake.settings["baudrate"], 115200)
        self.assertEqual(fake.settings["bytesize"], 8)
        self.assertEqual(fake.settings["parity"], "N")
        self.assertEqual(fake.settings["stopbits"], 1)
        self.assertEqual(fake.settings["timeout"], 3)
        self.assertTrue(fake.closed)

    def test_bad_crc(self):
        response = rtu.with_crc(bytes.fromhex("0104020033"))
        _, mock = self.client(response[:-1] + bytes([response[-1] ^ 1]))
        with mock, rtu.EpeverSerial("/dev/fake", 115200, 3) as client:
            with self.assertRaisesRegex(rtu.ModbusError, "CRC"):
                client.read_input_registers(1, 12544, 1)

    def test_modbus_exception(self):
        _, mock = self.client(rtu.with_crc(bytes.fromhex("018402")))
        with mock, rtu.EpeverSerial("/dev/fake", 115200, 3) as client:
            with self.assertRaisesRegex(rtu.ModbusError, "Eccezione Modbus 2"):
                client.read_input_registers(1, 12544, 1)

    def test_timeout(self):
        _, mock = self.client(b"")
        with mock, rtu.EpeverSerial("/dev/fake", 115200, 3) as client:
            with self.assertRaises(rtu.ModbusTimeout):
                client.read_input_registers(1, 12544, 1)

    def test_wrong_slave(self):
        _, mock = self.client(rtu.with_crc(bytes.fromhex("0204020033")))
        with mock, rtu.EpeverSerial("/dev/fake", 115200, 3) as client:
            with self.assertRaisesRegex(rtu.ModbusError, "Slave ID"):
                client.read_input_registers(1, 12544, 1)


class FakeBus:
    def __init__(self, state):
        self.state = state

    def __enter__(self):
        self.state["sessions"] += 1
        return self

    def __exit__(self, *_):
        pass

    def read_input_registers(self, slave, address, count):
        self.state["calls"].append((slave, address, count))
        if self.state.get("port_error"):
            raise rtu.SerialPortError("port")
        if slave in self.state["offline"]:
            raise rtu.ModbusTimeout("offline")
        if address in self.state["bad_registers"]:
            raise rtu.ModbusError("bad register")
        return [1000] + [0] * (count - 1)


class PollingTests(unittest.TestCase):
    def setUp(self):
        self.state = {"sessions": 0, "calls": [], "offline": set(), "bad_registers": set()}
        self.now = 0
        self.poller = poller_module.EpeverPoller(
            "/dev/fake", 115200, 3, [{"slave": 1}, {"slave": 2}],
            client_factory=lambda *_: FakeBus(self.state), clock=lambda: self.now)

    def read_at(self, t):
        self.now = t
        self.state["calls"].clear()
        result = self.poller.read()
        return result, list(self.state["calls"])

    def test_poll_schedule(self):
        result, calls = self.read_at(0)
        self.assertEqual(len(calls), 26)
        self.assertEqual(len(result[1]), 13)
        self.assertEqual(self.state["sessions"], 1)
        self.assertEqual(len(self.read_at(30)[1]), 18)
        self.assertEqual(len(self.read_at(60)[1]), 20)
        self.assertEqual(len(self.read_at(300)[1]), 26)

    def test_offline_slave_does_not_block_others_and_recovers(self):
        self.read_at(0)
        self.state["offline"].add(1)
        result, calls = self.read_at(30)
        self.assertEqual(result[1], {})
        self.assertEqual(len(result[2]), 13)
        self.assertEqual(sum(call[0] == 1 for call in calls), 1)
        self.state["offline"].clear()
        result, calls = self.read_at(60)
        self.assertEqual(len(result[1]), 13)
        self.assertEqual(sum(call[0] == 1 for call in calls), 13)

    def test_only_bad_register_unavailable(self):
        self.state["bad_registers"].add(12561)
        result, _ = self.read_at(0)
        self.assertNotIn("controller_temperature", result[1])
        self.assertEqual(result[1]["pv_voltage"], 10.0)

    def test_snapshots_not_mutated(self):
        previous, _ = self.read_at(0)
        self.state["offline"].add(1)
        self.read_at(30)
        self.assertEqual(len(previous[1]), 13)

    def test_all_offline(self):
        self.state["offline"] = {1, 2}
        with self.assertRaises(rtu.ModbusError):
            self.read_at(0)

    def test_port_error_drops_cache(self):
        self.read_at(0)
        self.state["port_error"] = True
        with self.assertRaises(rtu.SerialPortError):
            self.read_at(30)
        self.state["port_error"] = False
        self.assertEqual(len(self.read_at(60)[1]), 26)


if __name__ == "__main__":
    unittest.main()
