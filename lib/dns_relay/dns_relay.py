#!/usr/bin/env python3
"""DNS relay for the tools of sudomy: dns_relay.py <file for the port>

dnsx, httpx and others open a new connection for every DNS question. Many routers
and providers only allow a small number of new connections per second and drop the
rest, a live host is then not found. The relay sends all questions over a few
connections that stay open, asks again when an answer is missing and remembers
the answers.
"""
import asyncio
import os
import signal
import sys
import time
from collections import OrderedDict

# Ctrl+C is for the running step, the relay ends together with sudomy
signal.signal(signal.SIGINT, signal.SIG_IGN)

SERVERS = (os.environ.get("DNS_SERVERS") or "1.1.1.1 8.8.8.8 9.9.9.9 1.0.0.1 8.8.4.4 149.112.112.112").split()
RATE = int(os.environ.get("DNS_RATE") or 500)  # questions per second to all servers together
WAIT = (1, 1.5, 2, 3)  # seconds to wait for each try
CACHE_SIZE = 200000
PARENT = os.getppid()


class Upstream(asyncio.DatagramProtocol):
    def __init__(self):
        self.waiting = {}

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        future = self.waiting.pop(data[:2], None)
        if future and not future.done():
            future.set_result(data)

    def error_received(self, exc):
        pass

    async def ask(self, question, seconds):
        key = os.urandom(2)
        while key in self.waiting:
            key = os.urandom(2)
        self.waiting[key] = future = asyncio.get_running_loop().create_future()
        self.transport.sendto(key + question)
        try:
            return await asyncio.wait_for(future, seconds)
        finally:
            self.waiting.pop(key, None)


class Relay(asyncio.DatagramProtocol):
    def __init__(self, upstreams):
        self.upstreams = upstreams
        self.turn = 0
        self.slot = 0.0
        self.cache = OrderedDict()
        self.running = {}

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        if len(data) < 17:
            return
        question = data[2:]
        answer = self.cache.get(question)
        if answer:
            self.transport.sendto(data[:2] + answer, addr)
        elif question in self.running:
            self.running[question].append((data[:2], addr))
        else:
            self.running[question] = [(data[:2], addr)]
            asyncio.ensure_future(self.resolve(question))

    async def send_slot(self):
        now = time.monotonic()
        self.slot = max(self.slot + 1 / RATE, now)
        if self.slot > now:
            await asyncio.sleep(self.slot - now)

    async def resolve(self, question):
        answer = None
        for seconds in WAIT:
            await self.send_slot()
            self.turn += 1
            try:
                data = await self.upstreams[self.turn % len(self.upstreams)].ask(question, seconds)
            except (asyncio.TimeoutError, OSError):
                continue
            answer = data[2:]
            if data[3] & 15 in (0, 3):  # NOERROR and NXDOMAIN are final, the others are worth another server
                self.cache[question] = answer
                if len(self.cache) > CACHE_SIZE:
                    self.cache.popitem(last=False)
                break
        for key, addr in self.running.pop(question):
            if answer:
                self.transport.sendto(key + answer, addr)


async def main():
    loop = asyncio.get_running_loop()
    upstreams = [(await loop.create_datagram_endpoint(Upstream, remote_addr=(server, 53)))[1] for server in SERVERS]
    transport, _ = await loop.create_datagram_endpoint(lambda: Relay(upstreams), local_addr=("127.0.0.1", 0))
    with open(sys.argv[1], "w") as f:
        f.write(str(transport.get_extra_info("sockname")[1]))
    while os.getppid() == PARENT:
        await asyncio.sleep(1)


asyncio.run(main())
