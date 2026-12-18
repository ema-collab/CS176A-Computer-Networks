#!/usr/bin/env python3

# Include needed libraries. Do _not_ include any libraries not included with
# Python3 (i.e. do not use `pip`).
import socket
import sys

BUFFER_SIZE = 4096
PASSWORD = 'password'

# Parse command-line arguments.
host     = sys.argv[1]
port     = int(sys.argv[2])
username = sys.argv[3]

# Establish a TCP connection with the POP3 server.
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.connect((host, port))

# Read greeting from the server.
data = s.recv(BUFFER_SIZE)
response = data.decode('utf-8')

if not response.startswith('+OK'):
    raise Exception('+OK not received from server.')

# Note: the POP3 spec requires every command to end with \r\n, not just \n.

# Log in with USER and PASS commands.
s.send('USER {}\r\n'.format(username).encode())
response = s.recv(BUFFER_SIZE).decode('utf-8')
if not response.startswith('+OK'):
    raise Exception('+OK not received from server.')

s.send('PASS {}\r\n'.format(PASSWORD).encode())
response = s.recv(BUFFER_SIZE).decode('utf-8')
if not response.startswith('+OK'):
    raise Exception('+OK not received from server.')

# Get the number of messages with the LIST command.
# Note: the LIST response spans multiple lines and ends with a line
# containing only '.'. Do not assume a fixed number of recv() calls will
# capture the full response — depending on the network, the entire response
# may arrive in a single recv() or be split across several. Accumulate data
# until you have seen the terminator.
s.send('LIST\r\n'.encode())
response = ''

while True:
    data = s.recv(BUFFER_SIZE).decode('utf-8')
    response += data
    
    if "\r\n.\r\n" in response:
        break

lines = response.splitlines() 




# Retrieve and print each message with the RETR command.
# The same caveat about multi-line responses applies here.
# Print messages separated by a line containing only '---'.
len_messages = len(lines)-2
for i in range(1, len_messages+1):
    s.send('RETR {}\r\n'.format(i).encode())
    response = ''
    while True:
        data = s.recv(BUFFER_SIZE).decode('utf-8')

        if not data:
            raise Exception('Server disconnected')

        response += data

        if '\r\n.\r\n' in response:
            break

    lines = response.splitlines()
    email_lines = lines[1:-1]
    email_text = '\n'.join(email_lines)

    print(email_text)
    print('---')


# Close the socket when finished.
s.send('QUIT\r\n'.encode())
response = s.recv(BUFFER_SIZE).decode('utf-8')
if not response.startswith('+OK'):
    raise Exception('+OK not received from server.')
s.close()
