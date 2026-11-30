#!/usr/bin/env python3
"""Apply a JSON deployment profile to an OPNsense config.xml.

Usage: apply-deploy.py <deploy.json> <config.xml>

Only the standard library is used (json, xml.etree.ElementTree) so the file
runs inside the OPNsense live/installed image without extra packages.

deploy.json schema (all keys optional):

  {
    "target_disk": "auto" | "<disk>",
    "interfaces": {"wan": "igc0", "lan": "igc1", "opt1": "igc2", "opt2": "igc3"},
    "wan": {"mode": "dhcp" | "static", "ip": "", "subnet": 24, "gateway": ""},
    "lan": {"ip": "192.168.77.1", "subnet": 24,
            "dhcp_start": "192.168.77.100", "dhcp_end": "192.168.77.199"},
    "system": {"hostname": "opnsense", "domain": "internal",
               "ssh_lan": true, "ssh_pubkey": "ssh-ed25519 ..."}
  }

`ssh_pubkey` is accepted either as a literal OpenSSH one-line key or as a
base64-encoded copy of it; base64 is detected when the value does not start
with a known key prefix ("ssh-", "ecdsa-", "sk-").
"""
from __future__ import annotations

import base64
import binascii
import json
import sys
import xml.etree.ElementTree as ET

WAN_GATEWAY_NAME = "WAN_DEPLOY"


def child(parent: ET.Element, tag: str, text=None) -> ET.Element:
    """Return parent/tag, creating it when missing, and set its text."""
    node = parent.find(tag)
    if node is None:
        node = ET.SubElement(parent, tag)
    if text is not None:
        node.text = str(text)
    return node


def drop(parent: ET.Element, tag: str) -> None:
    node = parent.find(tag)
    if node is not None:
        parent.remove(node)


def decode_key(value: str) -> str:
    value = (value or "").strip()
    if not value:
        return ""
    if value.startswith(("ssh-", "ecdsa-", "sk-")):
        return value
    try:
        raw = base64.b64decode(value, validate=True).decode("utf-8", "strict")
    except (binascii.Error, ValueError):
        return value
    return raw.strip()


def set_interfaces(root: ET.Element, mapping: dict) -> None:
    ifaces = root.find("interfaces")
    if ifaces is None:
        ifaces = ET.SubElement(root, "interfaces")
    for role in ("wan", "lan", "opt1", "opt2"):
        device = mapping.get(role)
        if not device:
            continue
        node = ifaces.find(role)
        if node is None:
            node = ET.SubElement(ifaces, role)
        child(node, "if", device)
        child(node, "enable", "1")


def set_gateway(root: ET.Element, wan: dict) -> None:
    address = (wan.get("gateway") or "").strip()
    if wan.get("mode", "dhcp") != "static" or not address:
        return
    gateways = root.find("gateways")
    if gateways is None:
        gateways = ET.SubElement(root, "gateways")
    item = None
    for candidate in gateways.findall("gateway_item"):
        name = candidate.find("name")
        if name is not None and (name.text or "") == WAN_GATEWAY_NAME:
            item = candidate
            break
    if item is None:
        item = ET.SubElement(gateways, "gateway_item")
        child(item, "name", WAN_GATEWAY_NAME)
        child(item, "interface", "wan")
        child(item, "ipprotocol", "inet")
    child(item, "gateway", address)
    # IPv4 static WAN needs the gateway attached to the interface.
    ifaces = root.find("interfaces")
    wan_node = ifaces.find("wan")
    child(wan_node, "gateway", WAN_GATEWAY_NAME)


def set_wan(root: ET.Element, wan: dict) -> None:
    ifaces = root.find("interfaces")
    node = ifaces.find("wan")
    if node is None:
        node = ET.SubElement(ifaces, "wan")
    mode = (wan.get("mode") or "dhcp").lower()
    if mode == "static":
        address = (wan.get("ip") or "").strip()
        if not address:
            raise SystemExit("wan.mode is static but wan.ip is empty")
        child(node, "ipaddr", address)
        child(node, "subnet", wan.get("subnet") or 24)
        set_gateway(root, wan)
    else:
        child(node, "ipaddr", "dhcp")
        child(node, "subnet", wan.get("subnet") or 24)
        drop(node, "gateway")


def set_dhcpd_range(root: ET.Element, start: str, end: str) -> None:
    dhcpd = root.find("dhcpd")
    if dhcpd is None:
        return
    lan = dhcpd.find("lan")
    if lan is None:
        return
    rng = lan.find("range")
    if rng is None:
        rng = ET.SubElement(lan, "range")
    child(rng, "from", start)
    child(rng, "to", end)


def set_dnsmasq_range(root: ET.Element, start: str, end: str) -> None:
    dnsmasq = root.find(".//dnsmasq")
    if dnsmasq is None:
        return
    ranges = dnsmasq.find("dhcp_ranges")
    if ranges is None:
        return
    for entry in list(ranges):
        iface = entry.find("interface")
        if iface is None or (iface.text or "").strip() != "lan":
            continue
        if entry.find("start_addr") is not None:
            child(entry, "start_addr", start)
            child(entry, "end_addr", end)
        elif entry.find("from") is not None:
            child(entry, "from", start)
            child(entry, "to", end)
        else:
            child(entry, "start_addr", start)
            child(entry, "end_addr", end)


def set_lan(root: ET.Element, lan: dict) -> None:
    ifaces = root.find("interfaces")
    node = ifaces.find("lan")
    if node is None:
        node = ET.SubElement(ifaces, "lan")
    address = (lan.get("ip") or "").strip()
    if address:
        child(node, "ipaddr", address)
        child(node, "subnet", lan.get("subnet") or 24)
    start = (lan.get("dhcp_start") or "").strip()
    end = (lan.get("dhcp_end") or "").strip()
    if start and end:
        set_dhcpd_range(root, start, end)
        set_dnsmasq_range(root, start, end)


def set_system(root: ET.Element, system: dict) -> None:
    node = root.find("system")
    if node is None:
        node = ET.SubElement(root, "system")
    hostname = (system.get("hostname") or "").strip()
    domain = (system.get("domain") or "").strip()
    if hostname:
        child(node, "hostname", hostname)
    if domain:
        child(node, "domain", domain)

    if system.get("ssh_lan", True):
        ssh = node.find("ssh")
        if ssh is None:
            ssh = ET.SubElement(node, "ssh")
        child(ssh, "enabled", "enabled")
        child(ssh, "interfaces", "lan")
        child(ssh, "group", "admins")
        child(ssh, "noauto", "1")
        child(ssh, "permitrootlogin", "1")

    key = decode_key(system.get("ssh_pubkey") or "")
    if key:
        # config.xml stores authorizedkeys base64-encoded; auth.inc decodes it
        # when writing /root/.ssh/authorized_keys.
        encoded = base64.b64encode((key + "\n").encode("utf-8")).decode("ascii")
        for user in node.findall("user"):
            name = user.find("name")
            if name is not None and (name.text or "") == "root":
                child(user, "authorizedkeys", encoded)
                break


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    deploy_path, config_path = argv[1], argv[2]
    with open(deploy_path, encoding="utf-8") as handle:
        deploy = json.load(handle)

    tree = ET.parse(config_path)
    root = tree.getroot()

    set_interfaces(root, deploy.get("interfaces") or {})
    set_wan(root, deploy.get("wan") or {})
    set_lan(root, deploy.get("lan") or {})
    set_system(root, deploy.get("system") or {})

    tree.write(config_path, encoding="utf-8", xml_declaration=True)
    print(f"applied {deploy_path} -> {config_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
