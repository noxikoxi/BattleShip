import random
import select
import socket
import time

from Settings import DEFAULT_PORT


def get_local_ip() -> str:
    """Return the machine's LAN IPv4 address, falling back cleanly to 127.0.0.1."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if ip:
                return ip
    except OSError:
        pass

    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip:
            return ip
    except OSError:
        pass

    return "127.0.0.1"


class _LineReader:
    """Line-delimited TCP message reader to prevent packet coalescing/splitting."""

    def __init__(self, sock: socket.socket):
        self._sock = sock
        self._buffer = bytearray()

    def has_buffered_line(self) -> bool:
        return b"\n" in self._buffer

    def recv_line(self) -> str | None:
        while True:
            newline_idx = self._buffer.find(b"\n")
            if newline_idx != -1:
                line = bytes(self._buffer[:newline_idx]).decode("utf-8", errors="replace").strip()
                del self._buffer[: newline_idx + 1]
                return line

            chunk = self._sock.recv(1024)
            if not chunk:
                if self._buffer:
                    line = bytes(self._buffer).decode("utf-8", errors="replace").strip()
                    self._buffer.clear()
                    return line
                return None
            self._buffer.extend(chunk)


class Client:
    def __init__(self, server_ip: str = "127.0.0.1", port: int = DEFAULT_PORT):
        self.server_ip = server_ip
        self.server_port = port
        self.socket: socket.socket | None = None
        self._reader: _LineReader | None = None
        self.is_connected = False
        self._closed = False

    def update_ip(self, raw_address: str):
        cleaned = raw_address.strip()
        self.server_port = DEFAULT_PORT
        if ":" in cleaned:
            host, _, port_str = cleaned.rpartition(":")
            self.server_ip = host.strip() or "127.0.0.1"
            try:
                parsed_port = int(port_str)
                if 1 <= parsed_port <= 65535:
                    self.server_port = parsed_port
            except ValueError:
                pass
        else:
            self.server_ip = cleaned or "127.0.0.1"

    def connect(self, timeout: float = 5.0):
        self.close()
        self._closed = False
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        self.socket = sock
        try:
            sock.connect((self.server_ip, self.server_port))
            if self._closed:
                raise OSError("Connection cancelled")
            sock.settimeout(None)
        except (OSError, OverflowError):
            self.close()
            raise

        self._reader = _LineReader(sock)
        self.is_connected = True
        print(f"Connected with server: {self.server_ip}:{self.server_port}")

    def recv(self) -> str | None:
        if not self._reader or self._closed:
            return None
        try:
            data = self._reader.recv_line()
            if data is None:
                self.is_connected = False
                return None
            return data
        except OSError:
            self.is_connected = False
            return None

    def send(self, data: str) -> bool:
        if not self.socket or not self.is_connected or self._closed:
            return False
        try:
            self.socket.sendall((data + "\n").encode("utf-8"))
            return True
        except OSError:
            self.is_connected = False
            return False

    def close(self):
        self._closed = True
        self.is_connected = False
        self._reader = None
        sock = self.socket
        self.socket = None
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                sock.close()
            except OSError:
                pass

    def __del__(self):
        self.close()


class Server:
    def __init__(self, port: int = DEFAULT_PORT):
        self.bind_ip = "0.0.0.0"
        self.ip = get_local_ip()
        self.port = port
        self.socket: socket.socket | None = None

        self.client1_socket: socket.socket | None = None
        self.client2_socket: socket.socket | None = None
        self._reader1: _LineReader | None = None
        self._reader2: _LineReader | None = None
        self.client1_name: str | None = None
        self.client2_name: str | None = None
        self._stopped = False

    def start(self):
        self._stopped = False
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((self.bind_ip, self.port))
            sock.listen(2)
        except OSError:
            sock.close()
            raise

        self.socket = sock
        print(f"Server started on {self.ip}:{self.port} (listening on {self.bind_ip}:{self.port})")

    def wait_for_clients(self) -> bool:
        if not self.socket:
            return False

        try:
            print("Waiting for players to connect...")
            self.client1_socket, addr1 = self.socket.accept()
            self._reader1 = _LineReader(self.client1_socket)
            print(f"Connected with: {addr1}")

            self.client1_name = self._recv(self._reader1)
            if not self.client1_name:
                return False
            print(f"First player: {self.client1_name}")

            self.client2_socket, addr2 = self.socket.accept()
            self._reader2 = _LineReader(self.client2_socket)
            print(f"Connected with: {addr2}")

            self.client2_name = self._recv(self._reader2)
            if not self.client2_name:
                return False
            print(f"Second player: {self.client2_name}")

            return (
                self._send(self.client1_socket, self.client2_name)
                and self._send(self.client2_socket, self.client1_name)
            )
        except OSError:
            return False

    def _recv(self, reader: _LineReader | None) -> str | None:
        if reader is None:
            return None
        try:
            return reader.recv_line()
        except OSError:
            return None

    def _send(self, sock: socket.socket | None, data: str) -> bool:
        if sock is None:
            return False
        try:
            sock.sendall((data + "\n").encode("utf-8"))
            return True
        except OSError:
            return False

    def handle_game(self):
        if self._recv(self._reader1) != "READY" or self._recv(self._reader2) != "READY":
            self._send(self.client1_socket, "ERROR")
            self._send(self.client2_socket, "ERROR")
            return

        if random.random() <= 0.5:
            if not self._send(self.client1_socket, "TURN"):
                return
            active = 1
        else:
            if not self._send(self.client2_socket, "TURN"):
                return
            active = 2

        while not self._stopped:
            if active == 1:
                src_sock, src_reader = self.client1_socket, self._reader1
                dst_sock, dst_reader = self.client2_socket, self._reader2
                other = 2
            else:
                src_sock, src_reader = self.client2_socket, self._reader2
                dst_sock, dst_reader = self.client1_socket, self._reader1
                other = 1

            if src_sock is None or dst_sock is None:
                break

            # Monitor both sockets so an idle player's disconnect is detected immediately
            if not src_reader.has_buffered_line():
                try:
                    readable, _, _ = select.select([src_sock, dst_sock], [], [])
                except (OSError, ValueError):
                    break

                if dst_sock in readable and src_sock not in readable:
                    if self._recv(dst_reader) is None:
                        self._send(src_sock, "ERROR")
                        break
                    continue

            message = self._recv(src_reader)
            if not message:
                self._send(dst_sock, "ERROR")
                break

            if not self._send(dst_sock, message):
                self._send(src_sock, "ERROR")
                break

            cmd = message.split(" ")[0]
            if cmd in ("SHOOT", "SHIP", "SHIP_SUNK"):
                active = other
            elif cmd == "GAME_OVER":
                time.sleep(0.2)
                break

    def run_once(self):
        """Accept one 2-player match, relay it to completion, and release all sockets."""
        try:
            if self.wait_for_clients():
                self.handle_game()
        finally:
            self.stop()

    def stop(self):
        self._stopped = True
        for attr in ("client1_socket", "client2_socket", "socket"):
            sock = getattr(self, attr, None)
            if sock is not None:
                setattr(self, attr, None)
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                try:
                    sock.close()
                except OSError:
                    pass
        self._reader1 = None
        self._reader2 = None

    def __del__(self):
        self.stop()


if __name__ == "__main__":
    server = Server()
    try:
        server.start()
        server.run_once()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    except OSError as exc:
        print(f"Failed to start server: {exc}")
    finally:
        server.stop()
