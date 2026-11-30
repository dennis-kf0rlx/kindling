"""Tests for the interface auto-selection used when deploy.json omits it."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "apply_deploy", ROOT / "assets" / "apply-deploy.py")
apply_deploy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(apply_deploy)


def test_builtin_wan_usb_lan() -> None:
    mapping = apply_deploy.choose_interfaces(["re0", "ue0"], {"re0"})
    assert mapping == {"wan": "re0", "lan": "ue0"}


def test_all_pci_ports() -> None:
    nics = ["igc0", "igc1", "igc2", "igc3"]
    mapping = apply_deploy.choose_interfaces(nics, set(nics))
    assert mapping == {"wan": "igc0", "lan": "igc1"}


def test_usb_only_ports() -> None:
    mapping = apply_deploy.choose_interfaces(["ue0", "ue1"], set())
    assert mapping == {"wan": "ue0", "lan": "ue1"}


def test_virtual_interfaces_ignored() -> None:
    mapping = apply_deploy.choose_interfaces(
        ["lo0", "pflog0", "re0", "ue0"], {"re0"})
    assert mapping == {"wan": "re0", "lan": "ue0"}


def test_single_port_is_an_error() -> None:
    with pytest.raises(apply_deploy.ProfileError):
        apply_deploy.choose_interfaces(["re0"], {"re0"})


def test_only_wan_and_lan_are_accepted() -> None:
    apply_deploy.validate({"lan": {"ip": "192.168.1.1"},
                           "interfaces": {"wan": "igc0", "lan": "igc1"}})
    with pytest.raises(apply_deploy.ProfileError):
        apply_deploy.validate({"lan": {"ip": "192.168.1.1"},
                               "interfaces": {"opt1": "igc2"}})
