"""Unit tests for iToolkit's core logic (stdlib unittest, no extra deps).

Run:  python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import os
import plistlib
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import compatibility
import dependency_manager
import device_detector
import os_detector
import proc
import registry
from device_detector import Device


class TestOSDetector(unittest.TestCase):
    def test_detect_os(self):
        info = os_detector.detect_os()
        self.assertIn(info.os_name, ("linux", "macos", "unknown"))
        self.assertIn(info.arch_family, ("intel", "arm", "other"))
        self.assertTrue(info.os_friendly)
        self.assertIn("OS", info.summary)

    def test_linux_or_macos_supported(self):
        info = os_detector.detect_os()
        if info.os_name in ("linux", "macos"):
            self.assertTrue(os_detector.supports_current_os(info.os_name))


class TestProc(unittest.TestCase):
    def test_run_ok(self):
        res = proc.run(["/bin/echo", "hello"], timeout=10)
        self.assertTrue(res.ok)
        self.assertEqual(res.stdout.strip(), "hello")

    def test_run_failure_raises(self):
        with self.assertRaises(proc.CommandFailed):
            proc.run(["/bin/false"], timeout=10, check=True)

    def test_missing_tool(self):
        with self.assertRaises(proc.ToolMissing):
            proc.require("definitely-not-a-real-binary-xyz")

    def test_no_shell_interpolation(self):
        # A shell metacharacter must be passed through literally, not executed.
        res = proc.run(["/bin/echo", "$HOME; rm -rf /"], timeout=10)
        self.assertIn("$HOME; rm -rf /", res.stdout)


class TestDependencyManager(unittest.TestCase):
    def setUp(self):
        self.osinfo = os_detector.detect_os()

    def test_installed_core_deps(self):
        # The environment we develop on has these; assert the checker works.
        py = dependency_manager.get("python")
        self.assertIsNotNone(py)
        self.assertTrue(py.installed())

    def test_packages_are_exact_per_pm(self):
        dep = dependency_manager.get("palera1n")
        # On apt systems palera1n must NOT claim an apt package.
        if self.osinfo.package_manager != "pacman":
            self.assertEqual(dep.packages_for(self.osinfo), [])

    def test_install_argv_sudo_stdin(self):
        dep = dependency_manager.get("libirecovery")
        if self.osinfo.is_root or self.osinfo.package_manager in (None, "brew"):
            self.skipTest("needs non-root sudo environment")
        argv = dependency_manager.install_argv(dep, self.osinfo)
        self.assertEqual(argv[0], "sudo")
        self.assertIn("-S", argv)          # password via stdin only
        self.assertNotIn("-p\"", " ".join(argv))

    def test_brew_needs_no_sudo(self):
        if self.osinfo.os_name != "macos":
            self.skipTest("brew path exercised on macOS")
        dep = dependency_manager.get("libimobiledevice")
        argv = dependency_manager.install_argv(dep, self.osinfo)
        self.assertNotEqual(argv[0], "sudo")


class TestCompatibility(unittest.TestCase):
    def setUp(self):
        self.osinfo = os_detector.detect_os()
        self.restore = registry.get_spec("restore")

    def test_no_device_needs_device(self):
        avail = compatibility.evaluate(self.restore, self.osinfo, None)
        self.assertEqual(avail.status, compatibility.Status.NEEDS_DEVICE)

    def test_wrong_mode_hidden(self):
        dev = Device(udid="x", mode="normal")   # allowed for restore
        avail = compatibility.evaluate(self.restore, self.osinfo, dev)
        self.assertNotEqual(avail.status, compatibility.Status.UNSUPPORTED)

    def test_only_compatible_tools_visible(self):
        # An old non-checkm8 device must not see the jailbreak tools.
        dev = Device(udid="x", mode="normal", product_type="iPad3,6",
                     product_version="10.3.4")
        availabilities = compatibility.evaluate_all(registry.SPECS,
                                                    self.osinfo, dev)
        hidden = {i for i, a in availabilities.items() if not a.visible}
        for tool_id in ("palera1n", "checkra1n", "tethered_downgrade",
                        "ota_downgrade"):
            self.assertIn(tool_id, hidden,
                          f"{tool_id} must be hidden on a non-checkm8 device")

    def test_checkm8_device_sees_jailbreaks(self):
        # iOS 14.8: checkra1n applies, palera1n does not (needs iOS 15+).
        dev14 = Device(udid="x", mode="dfu", product_type="iPhone9,1",
                       product_version="14.8", cpid=0x8010)
        a14 = compatibility.evaluate_all(registry.SPECS, self.osinfo, dev14)
        self.assertTrue(a14["checkra1n"].visible)
        self.assertFalse(a14["palera1n"].visible)

        # iOS 15.7.9: palera1n applies, checkra1n does not (caps at 14.8.x).
        dev15 = Device(udid="x", mode="dfu", product_type="iPhone9,1",
                       product_version="15.7.9", cpid=0x8010)
        a15 = compatibility.evaluate_all(registry.SPECS, self.osinfo, dev15)
        self.assertTrue(a15["palera1n"].visible)
        self.assertFalse(a15["checkra1n"].visible)

        # Either way, the checkm8 downgrade/restore family stays reachable.
        self.assertTrue(a15["tethered_downgrade"].visible or
                        a14["tethered_downgrade"].visible)

    def test_missing_dep_reports_setup(self):
        dep = dependency_manager.get("checkra1n")
        if dep.installed():
            self.skipTest("checkra1n installed")
        if not dep.packages_for(self.osinfo):
            self.skipTest("no package for this pm")
        dev = Device(udid="x", mode="dfu", product_type="iPhone8,1",
                     product_version="14.8", cpid=0x8000)
        spec = registry.get_spec("checkra1n")
        avail = compatibility.evaluate(spec, self.osinfo, dev)
        self.assertEqual(avail.status, compatibility.Status.NEEDS_SETUP)
        self.assertIn("checkra1n", " ".join(avail.missing).lower())

    def test_ios_range_rules(self):
        dev = Device(udid="x", mode="dfu", product_type="iPhone8,1",
                     product_version="11.4", cpid=0x8000)  # too old for palera1n
        spec = registry.get_spec("palera1n")
        avail = compatibility.evaluate(spec, self.osinfo, dev)
        self.assertEqual(avail.status, compatibility.Status.UNSUPPORTED)

    def test_wrong_mode_is_visible_not_hidden(self):
        # A compatible checkm8 device in normal mode: the jailbreak stays
        # visible with a "needs DFU" badge instead of disappearing.
        dev = Device(udid="x", mode="normal", product_type="iPhone9,1",
                     product_version="15.7.9", cpid=0x8010)
        spec = registry.get_spec("palera1n")
        avail = compatibility.evaluate(spec, self.osinfo, dev)
        self.assertEqual(avail.status, compatibility.Status.NEEDS_MODE)
        self.assertTrue(avail.visible)
        self.assertIn("dfu", avail.needed_mode)

    def test_incompatible_device_hidden_even_in_wrong_mode(self):
        # Non-checkm8 device in normal mode must hide palera1n entirely,
        # not show it as "needs DFU".
        dev = Device(udid="x", mode="normal", product_type="iPad3,6",
                     product_version="10.3.4")
        spec = registry.get_spec("palera1n")
        avail = compatibility.evaluate(spec, self.osinfo, dev)
        self.assertEqual(avail.status, compatibility.Status.UNSUPPORTED)


class TestRecoveryHelpers(unittest.TestCase):
    def test_home_button_detection(self):
        from recovery import has_home_button
        self.assertTrue(has_home_button("iPhone9,1"))     # iPhone 7
        self.assertTrue(has_home_button("iPhone12,8"))    # SE 2nd gen
        self.assertFalse(has_home_button("iPhone11,8"))   # iPhone XR
        self.assertFalse(has_home_button("iPhone10,3"))   # iPhone X
        self.assertTrue(has_home_button("iPad7,5"))       # iPad 6th gen
        self.assertFalse(has_home_button("iPad13,1"))     # iPad Air 4

    def test_cable_detection(self):
        from recovery import uses_usbc
        self.assertTrue(uses_usbc("iPhone15,1"))          # iPhone 15 Pro
        self.assertFalse(uses_usbc("iPhone9,1"))          # Lightning
        self.assertTrue(uses_usbc("iPad13,4"))            # iPad Pro USB-C

    def test_dfu_steps_mention_cable(self):
        from recovery import dfu_steps
        steps = "\n".join(dfu_steps(Device(udid="x", mode="normal",
                                           product_type="iPhone9,1")))
        self.assertIn("Lightning", steps)
        self.assertIn("Home button", steps)


class TestIPAInspection(unittest.TestCase):
    def _make_ipa(self, path: str, min_os: str = "15.0") -> None:
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr("Payload/Demo.app/", "")
            with zf.open("Payload/Demo.app/Info.plist", "w") as fh:
                plistlib.dump({
                    "CFBundleName": "Demo",
                    "CFBundleIdentifier": "com.example.demo",
                    "MinimumOSVersion": min_os,
                }, fh)

    def test_valid_ipa(self):
        from sideload import inspect_ipa
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "demo.ipa")
            self._make_ipa(path, "15.0")
            info = inspect_ipa(path)
            self.assertEqual(info.error, "")
            self.assertEqual(info.bundle_id, "com.example.demo")
            self.assertEqual(info.min_os, (15, 0))

    def test_missing_file(self):
        from sideload import inspect_ipa
        info = inspect_ipa("/nonexistent/file.ipa")
        self.assertNotEqual(info.error, "")

    def test_wrong_extension(self):
        from sideload import inspect_ipa
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "demo.txt")
            with open(path, "w") as fh:
                fh.write("nope")
            info = inspect_ipa(path)
            self.assertNotEqual(info.error, "")

    def test_ipa_version_mismatch_logged(self):
        from sideload import _check_ipa_against_device, inspect_ipa
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "demo.ipa")
            self._make_ipa(path, "17.0")
            info = inspect_ipa(path)
            dev = Device(udid="x", mode="normal", product_type="iPhone9,1",
                         product_version="15.7")
            lines: list[str] = []

            class Ctx:
                def log(self, line):
                    lines.append(line)

            ok = _check_ipa_against_device(info, dev, Ctx())
            self.assertFalse(ok)
            self.assertTrue(any("needs iOS 17" in l for l in lines))


class TestTrollStoreRule(unittest.TestCase):
    def _avail(self, version: str, build: str = "20H18"):
        osinfo = os_detector.detect_os()
        dev = Device(udid="x", mode="normal", product_type="iPhone13,1",
                     product_version=version, build_version=build, cpid=0x8020)
        spec = registry.get_spec("trollstore")
        return compatibility.evaluate(spec, osinfo, dev)

    def test_supported(self):
        from trollstore import _rule_trollstore_ios
        dev = lambda v, b="20C65": Device(udid="x", mode="normal",
                                          product_version=v, build_version=b)
        self.assertIsNone(_rule_trollstore_ios(dev("15.6")))
        self.assertIsNone(_rule_trollstore_ios(dev("16.6.1")))
        self.assertIsNone(_rule_trollstore_ios(dev("16.7", "20H18")))
        self.assertIsNone(_rule_trollstore_ios(dev("17.0", "21A329")))

    def test_unsupported(self):
        from trollstore import _rule_trollstore_ios
        dev = lambda v, b="20C65": Device(udid="x", mode="normal",
                                          product_version=v, build_version=b)
        self.assertIsNotNone(_rule_trollstore_ios(dev("14.5")))
        self.assertIsNotNone(_rule_trollstore_ios(dev("16.7.1")))
        self.assertIsNotNone(_rule_trollstore_ios(dev("17.1")))


class TestRegistry(unittest.TestCase):
    def test_all_specs_have_param_defs(self):
        for spec in registry.SPECS:
            self.assertIsInstance(registry.params_for(spec.id), list)

    def test_entry_points_exist(self):
        for spec in registry.SPECS:
            fn = registry.entry_point(spec)
            self.assertTrue(callable(fn), spec.id)

    def test_unique_ids(self):
        ids = [s.id for s in registry.SPECS]
        self.assertEqual(len(ids), len(set(ids)))


class TestDeviceDetector(unittest.TestCase):
    def test_detect_returns_list(self):
        devices = device_detector.detect_devices()
        self.assertIsInstance(devices, list)
        for dev in devices:
            self.assertIn(dev.mode, ("normal", "recovery", "dfu"))
            self.assertTrue(dev.udid)

    def test_poller_diff(self):
        poller = device_detector.DevicePoller()
        events = []
        poller.on_change(lambda c, d, cur: events.append((c, d)))
        poller._known = {"gone": Device(udid="gone", mode="normal")}
        poller.poll_once()
        # whatever is connected now, the vanished device must be reported
        self.assertTrue(events)


class TestDeviceDB(unittest.TestCase):
    """Only meaningful once device_db is present (guarded)."""

    def test_lookup(self):
        try:
            import device_db
        except ImportError:
            self.skipTest("device_db not present")
        if not getattr(device_db, "MODELS", None):
            self.skipTest("device_db empty")
        for pt in ("iPhone1,1", "iPhone9,1", "iPhone15,4", "iPad7,5",
                   "iPad13,4", "iPod9,1"):
            model = device_db.lookup(pt)
            self.assertIsNotNone(model, pt)
            self.assertTrue(model.name)
        self.assertEqual(device_db.parse_version("17.4.1"), (17, 4))
        self.assertTrue(device_db.is_checkm8(0x8960))   # A7
        self.assertFalse(device_db.is_checkm8(0x8020))  # A12


if __name__ == "__main__":
    unittest.main(verbosity=2)
