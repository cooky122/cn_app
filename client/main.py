"""Parse client launch options, connect to the server, and start the app."""

import argparse
import os
import secrets

from client.app import run_client
from client.network import ClientNetwork
from shared.protocol import TCP_PORT


def main(argv=None):
    parser = argparse.ArgumentParser(description="1v1 shooting game client")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--tcp-port", type=int, default=TCP_PORT)
    parser.add_argument("--name", default=f"Player-{secrets.token_hex(2)}")
    args = parser.parse_args(argv)
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    try:
        import pygame
    except ModuleNotFoundError:
        parser.exit(1, "pygame을 설치하세요: python -m pip install -r requirements.txt\n")
    try:
        network = ClientNetwork(args.host, args.name, args.tcp_port)
    except OSError as error:
        parser.exit(1, f"서버에 연결할 수 없습니다: {error}\n")
    run_client(pygame, network, args.name, args.host)


if __name__ == "__main__":
    main()
