#!/usr/bin/env python3

# Include needed libraries. Do _not_ include any libraries not included with
# Python3 (i.e. do not use `pip`).
import socket
import sys

BUFFER_SIZE = 4096

# Parse command-line arguments.
host    = sys.argv[1]
port    = int(sys.argv[2])
from_addr = sys.argv[3]
to_addr   = sys.argv[4]
subject   = sys.argv[5]

# Read the email body from standard input.
body = sys.stdin.read()
body = body.replace('\r\n', '\n')
body = body.replace('\n', '\r\n')

# Establish a TCP connection with the SMTP server.
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.connect((host, port))

# Read greeting from the server.
data = s.recv(BUFFER_SIZE)
response = data.decode('utf-8')

if not response.startswith('220'):
    raise Exception('220 reply not received from server.')

# Note: the SMTP spec requires every command to end with \r\n, not just \n.
# This applies to commands (HELO, MAIL FROM, etc.) and to the message headers
# and body sent after DATA.

# Send HELO command and get server response.
s.sendall('HELO client\r\n'.encode())
response = s.recv(BUFFER_SIZE).decode('utf-8')
if not response.startswith('250'):
    raise Exception('250 reply not received from server.')

# Send MAIL FROM command.
s.sendall('MAIL FROM: <{}>\r\n'.format(from_addr).encode())
response = s.recv(BUFFER_SIZE).decode('utf-8')
if not response.startswith('250'):
    raise Exception('250 reply not received from server.')
       

# Send RCPT TO command.
s.sendall('RCPT TO: <{}>\r\n'.format(to_addr).encode())
response = s.recv(BUFFER_SIZE).decode('utf-8')
if not response.startswith('250'):
    raise Exception('250 reply not received from server.')

# Send DATA command.
s.sendall('DATA\r\n'.encode())
response = s.recv(BUFFER_SIZE).decode('utf-8')
if not response.startswith('354'):
    raise Exception('354 reply not received from server.')

# Send message headers and body.
s.sendall('Subject: {}\r\n'.format(subject).encode())
s.sendall('\r\n'.encode())
s.sendall('{}\r\n'.format(body).encode())

# End message with a line containing only a period.
s.sendall('.\r\n'.encode())
response = s.recv(BUFFER_SIZE).decode('utf-8')
if not response.startswith('250'):
    raise Exception('250 reply not received from server.')

# Send QUIT command.
s.sendall('QUIT\r\n'.encode())
response = s.recv(BUFFER_SIZE).decode('utf-8')
if not response.startswith('221'):
    raise Exception('221 reply not received from server.')

# Close the socket when finished.
s.close()
