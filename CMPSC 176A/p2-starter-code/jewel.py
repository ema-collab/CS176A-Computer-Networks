#!/usr/bin/env python3

# What Needs to Be Built:
#   1. HTTP request parser   — split on \r\n\r\n, parse method/path/headers
#   2. select.select() loop  — track the listening socket + all open client
#                              sockets; buffer partial reads per connection;
#                              keep connections open after responding (keep-alive)
#   3. HTTP response builder — status line, Content-Type, Content-Length, body
#   4. Full error handling   — 400, 404, 501
#
# FileReader (file_reader.py):
#   5. get()  — returns file bytes, or an HTML directory listing, or None
#   6. head() — returns byte count, or None

import socket
import sys
import os

from file_reader import FileReader

import select
from urllib.parse import unquote

READ_CHUNK = 65536
MAX_HEADERS = 65536



def make_response(status, body=b'', content_type='text/plain',
                  content_length=None, send_body=True, close=False):
    if content_length is None:
        content_length = len(body)
    head = (
        f'HTTP/1.1 {status}\r\n'
        f'Content-Type: {content_type}\r\n'
        f'Content-Length: {content_length}\r\n'
        f'Connection: {"close" if close else "keep-alive"}\r\n'
        '\r\n'
    ).encode('ascii')
    return head + (body if send_body else b'')

def mime_type(filepath, root):
    relative = filepath.lstrip('/')
    full = os.path.realpath(os.path.join(root, relative))
    if os.path.commonpath((os.path.realpath(root), full)) == os.path.realpath(root):
        if os.path.isdir(full):
            return 'text/html'
    extension = os.path.splitext(filepath)[1].lower()
    return {
        '.html': 'text/html',
        '.htm': 'text/html',
        '.css': 'text/css',
        '.png': 'image/png',
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.gif': 'image/gif',
    }.get(extension, 'application/octet-stream')


def process_request(header_bytes, reader):
    """Build a response for one complete header block; return (response, close)."""
    try:
        text = header_bytes.decode('iso-8859-1')
        lines = text.split('\r\n')
        fields = lines[0].split()
        if len(fields) != 3:
            raise ValueError('Malformed request line')
        method, target, version = fields
        if version != 'HTTP/1.1' or not target.startswith('/'):
            raise ValueError('Unsupported version or target')

        if method not in ('GET', 'HEAD'):
            return make_response('501 Method Unimplemented', close=True), True
        headers = {}
        cookies = []
        for line in lines[1:]:
            if not line:
                continue
            if ':' not in line or line[0].isspace():
                raise ValueError('Malformed header')
            key, value = line.split(':', 1)
            if not key.strip():
                raise ValueError('Empty header name')
            key = key.strip().lower()
            value = value.strip()
            headers.setdefault(key, []).append(value)
            if key == 'cookie':
                cookies.extend(c.strip().encode('iso-8859-1')
                               for c in value.split(';') if c.strip())

        close = any(v.lower() == 'close' for v in headers.get('connection', []))
        if 'transfer-encoding' in headers:
            raise ValueError('Unsupported request framing')
        if 'content-length' in headers:
            lengths = headers['content-length']
            if len(lengths) != 1 or not lengths[0].isdigit() or int(lengths[0]) != 0:
                raise ValueError('Request body not supported')


        path = unquote(target.split('?', 1)[0], encoding='utf-8', errors='replace')
        if '\x00' in path:
            raise ValueError('Invalid pathname')
        content_type = mime_type(path, reader.root)
        if method == 'GET':
            body = reader.get(path, cookies)
            if body is None:
                return make_response('404 Not Found', close=close), close
            return make_response('200 OK', body, content_type, close=close), close

        size = reader.head(path, cookies)
        if size is None:
            return make_response('404 Not Found', send_body=False, close=close), close
        return make_response('200 OK', content_type=content_type,
                             content_length=size, send_body=False, close=close), close

    except (ValueError, UnicodeError, OverflowError):
        return make_response('400 Bad Request', close=True), True


def main():
    if len(sys.argv) != 3:
        print('Usage: ./jewel.py <HTTP port> <filesystem root>', file=sys.stderr)
        sys.exit(2)
    port = int(sys.argv[1])
    reader = FileReader(sys.argv[2])

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(('0.0.0.0', port))
    server.listen(50)
    server.setblocking(False)

    clients = {}
    try:
        while True:
            readable = [server] + list(clients)
            writable = [sock for sock, state in clients.items() if state['out']]
            ready_read, ready_write, _ = select.select(readable, writable, [])

            for sock in ready_read:
                if sock is server:
                    while True:
                        try:
                            client, _ = server.accept()
                        except BlockingIOError:
                            break
                        client.setblocking(False)
                        clients[client] = {'in': bytearray(), 'out': bytearray(), 'close': False}
                    continue
                state = clients.get(sock)
                if state is None:
                    continue
                try:
                    chunk = sock.recv(READ_CHUNK)
                except BlockingIOError:
                    continue
                except OSError:
                    chunk = b''
                if not chunk:
                    clients.pop(sock, None)
                    sock.close()
                    continue
                state['in'].extend(chunk)

                while not state['close']:
                    end = state['in'].find(b'\r\n\r\n')
                    if end < 0:
                        if len(state['in']) > MAX_HEADERS:
                            state['out'].extend(make_response('400 Bad Request', close=True))
                            state['close'] = True
                        break
                    if end + 4 > MAX_HEADERS:
                        state['out'].extend(make_response('400 Bad Request', close=True))
                        state['close'] = True
                        break
                    raw = bytes(state['in'][:end])
                    del state['in'][:end + 4]
                    response, close = process_request(raw, reader)
                    state['out'].extend(response)
                    state['close'] = close

            for sock in ready_write:
                state = clients.get(sock)
                if state is None:
                    continue
                try:
                    written = sock.send(state['out'])
                    del state['out'][:written]
                except BlockingIOError:
                    continue
                except OSError:
                    clients.pop(sock, None)
                    sock.close()
                    continue
                if not state['out'] and state['close']:
                    clients.pop(sock, None)
                    sock.close()
    except KeyboardInterrupt:
        pass
    finally:
        for sock in clients:
            sock.close()
        server.close()

if __name__ == "__main__":
    main()
