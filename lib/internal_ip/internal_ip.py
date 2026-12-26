#!/usr/bin/env python3
"""Print the "subdomain ip" lines whose address is not on the internet: internal_ip.py <file>

127.0.0.1 is the computer that runs sudomy and 10.x or 192.168.x is something in its own
network. A probe would show these as live hosts of the target.
"""
import ipaddress
import sys

with open(sys.argv[1]) as f:
    for line in f:
        try:
            if not ipaddress.ip_address(line.split()[1]).is_global:
                print(line, end="")
        except (ValueError, IndexError):
            continue
