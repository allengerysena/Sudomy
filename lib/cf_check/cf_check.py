#!/usr/bin/env python3
"""Print the IP addresses that are not owned by Cloudflare: cf_check.py <file with addresses> <ranges>"""
import ipaddress
import signal
import sys

# Ctrl+C skips this step in sudomy: stop at once, every result is already saved
signal.signal(signal.SIGINT, signal.SIG_DFL)

ranges = [ipaddress.ip_network(line) for line in sys.argv[2].split()]
with open(sys.argv[1]) as f:
    for line in f:
        try:
            ip = ipaddress.ip_address(line.strip())
        except ValueError:
            continue
        if not any(ip in network for network in ranges):
            print(ip, flush=True)
