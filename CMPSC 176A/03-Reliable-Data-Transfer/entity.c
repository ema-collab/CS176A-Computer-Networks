/******************************************************************************/
/*                                                                            */
/* ENTITY IMPLEMENTATIONS                                                     */
/*                                                                            */
/******************************************************************************/

// This file contains the actual code for the functions that will implement the
// reliable transport protocols enabling entity "A" to reliably send information
// to entity "B".
//
// This is where you should write your code, and you should submit a modified
// version of this file.
//
// Notes:
// - One way network delay averages five time units (longer if there are other
//   messages in the channel for GBN), but can be larger.
// - Packets can be corrupted (either the header or the data portion) or lost,
//   according to user-defined probabilities entered as command line arguments.
// - Packets will be delivered in the order in which they were sent (although
//   some can be lost).
// - You may have global state in this file, BUT THAT GLOBAL STATE MUST NOT BE
//   SHARED BETWEEN THE TWO ENTITIES' FUNCTIONS. "A" and "B" are simulating two
//   entities connected by a network, and as such they cannot access each
//   other's variables and global state. Entity "A" can access its own state,
//   and entity "B" can access its own state, but anything shared between the
//   two must be passed in a `pkt` across the simulated network. Violating this
//   requirement will result in a very low score for this project (or a 0).
//
// To compile:
//
//     $ gcc entity.c simulator.c -o sim
//
// To run:
//
//     $ ./sim <loss> <corrupt> <interval> <seed> <debug> <window> <input file>
//
//   loss     - packet loss probability        (0.0 = none, 1.0 = all lost)
//   corrupt  - packet corruption probability  (0.0 = none, 1.0 = all corrupted)
//   interval - average time between msgs from layer 5 (10 is a good default)
//   seed     - random number generator seed   (fix for reproducible runs)
//   debug    - debug output level             (0 = none, 1-3 = increasing detail)
//   window   - GBN window size
//   input    - file whose contents are transferred from A to B
//
// Example (perfect channel, window=8):
//
//     $ ./sim 0.0 0.0 10 500 3 8 input.txt
//
// The simulator writes data received at entity "B" to `output.dat`.
// Diff that against the input file to verify correctness.
#include <stdint.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "simulator.h"
#include "entity.h"

#define INITIAL_BUFFER_CAPACITY 1000
static int packet_checksum(const struct pkt *packet)
{
    unsigned int sum = (unsigned int)packet->seqnum
                     + (unsigned int)packet->acknum
                     + (unsigned int)packet->length;
    size_t i;

    for (i = 0; i < sizeof(packet->payload); ++i) {
        sum += (unsigned char)packet->payload[i];
    }
    return (int)(sum & 0xffffU);
}

static int packet_valid(const struct pkt *packet)
{
    if (packet->length < 0 ||
        packet->length > (int)sizeof(packet->payload)) {
        return 0;
    }
    return packet->checksum == packet_checksum(packet);
}

/**** A ENTITY ****/
static struct pkt *a_buffer;
static size_t a_capacity;
static int a_window_size;
static int a_base;       
static int a_nextseq;    
static int a_tail;      
static float a_timeout;

static void A_send_pending(void)
{
    while (a_nextseq < a_tail &&
           a_nextseq - a_base < a_window_size) {
        /* A timer is needed only when the outstanding set becomes nonempty. */
        if (a_nextseq == a_base) {
            starttimer_A(a_timeout);
        }
        tolayer3_A(a_buffer[(size_t)a_nextseq % a_capacity]);
        ++a_nextseq;
    }
}
void A_init(int window_size) { 
     if (window_size <= 0) {
        fprintf(stderr, "A: window size must be positive.\n");
        exit(EXIT_FAILURE);
    }

    a_window_size = window_size;
    a_base = 0;
    a_nextseq = 0;
    a_tail = 0;
    free(a_buffer);

    a_capacity = INITIAL_BUFFER_CAPACITY;
    a_buffer = calloc(a_capacity, sizeof(*a_buffer));

    if (a_buffer == NULL) {
        fprintf(stderr, "A: failed to allocate buffer.\n");
        exit(EXIT_FAILURE);
    }

    a_timeout = 20.0f + 20.0f * (float)window_size;
}

void A_output(struct msg message) { 
    struct pkt packet = {0};

    if (message.length < 0 ||
        message.length > (int)sizeof(message.data)) {
        fprintf(stderr, "A: invalid message length.\n");
        exit(EXIT_FAILURE);
    }

    if ((size_t)(a_tail - a_base) >= a_capacity) {
    size_t new_capacity = a_capacity * 2;

    if (new_capacity <= a_capacity ||
        new_capacity > SIZE_MAX / sizeof(*a_buffer)) {
        fprintf(stderr, "A: buffer capacity overflow.\n");
        exit(EXIT_FAILURE);
    }

    struct pkt *new_buffer =
        calloc(new_capacity, sizeof(*new_buffer));

    if (new_buffer == NULL) {
        fprintf(stderr, "A: failed to expand buffer.\n");
        exit(EXIT_FAILURE);
    }

    for (int seq = a_base; seq < a_tail; seq++) {
        new_buffer[(size_t)seq % new_capacity] =
            a_buffer[(size_t)seq % a_capacity];
    }

    free(a_buffer);
    a_buffer = new_buffer;
    a_capacity = new_capacity;
}
    if (a_tail == INT_MAX) {
        fprintf(stderr, "A: sequence-number range exhausted.\n");
        exit(EXIT_FAILURE);
    }

    packet.seqnum = a_tail;
    packet.acknum = 0;  
    packet.length = message.length;
    memcpy(packet.payload, message.data, (size_t)message.length);
    packet.checksum = packet_checksum(&packet);

    a_buffer[(size_t)a_tail % a_capacity] = packet;
    ++a_tail;
    A_send_pending();

}

void A_input(struct pkt packet) { 
    if (!packet_valid(&packet) || packet.seqnum != 0 || packet.length != 0) {
        return;
    }
    if (packet.acknum < a_base || packet.acknum >= a_nextseq) {
        return;
    }

    stoptimer_A();
    a_base = packet.acknum + 1;

    if (a_base < a_nextseq) {
                starttimer_A(a_timeout);
    }

    A_send_pending();
}

void A_timerinterrupt() { 
    int seq;

    if (a_base == a_nextseq) {
        return;
    }
    for (seq = a_base; seq < a_nextseq; ++seq) {
        tolayer3_A(a_buffer[(size_t)seq % a_capacity]);
    }
    starttimer_A(a_timeout);

}


/**** B ENTITY ****/
static int b_expected;
static struct pkt b_last_ack;

void B_init(int window_size)
{
    (void)window_size;
    b_expected = 0;
    memset(&b_last_ack, 0, sizeof(b_last_ack));

    b_last_ack.acknum = -1;
    b_last_ack.checksum = packet_checksum(&b_last_ack);
}

void B_input(struct pkt packet)
{
    if (packet_valid(&packet) && packet.acknum == 0 &&
        packet.seqnum == b_expected && b_expected < INT_MAX) {
        struct msg message = {0};

        message.length = packet.length;
        memcpy(message.data, packet.payload, (size_t)packet.length);
        tolayer5_B(message);

        b_last_ack.acknum = packet.seqnum;
        b_last_ack.checksum = packet_checksum(&b_last_ack);
        ++b_expected;
    }
    tolayer3_B(b_last_ack);
}

void B_timerinterrupt(void)
{}

