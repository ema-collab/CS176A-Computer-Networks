'''
Code for an entity in the network. This is where you should implement the
distance-vector algorithm.
'''

import packet

class Entity:
    '''
    Entity that represents a node in the network.

    Each function should be implemented so that the Entity can be instantiated
    multiple times and successfully run a distance-vector routing algorithm.
    '''

    def __init__(self, entity_index, number_entities):
        '''
        This initialization function will be called at the beginning of the
        simulation to setup all entities.

        Arguments:
        - `entity_index`:    The id of this entity.
        - `number_entities`: Number of total entities in the network.

        Note: initialize the costs to all other entities to 999, which
        represents "infinity" (no known route).

        Return Value: None.
        '''

        # Save state
        self.index = entity_index
        self.number_of_entities = number_entities

        self.costs = [999] * self.number_of_entities;
        self.costs[self.index] = 0;

        self.next_hops = [-1] * self.number_of_entities;
        self.next_hops[self.index] = self.index;

        self.neighbor_costs = {};
        

    def initialize_costs(self, neighbor_costs):
        '''
        This function will be called at the beginning of the simulation to
        provide a list of neighbors and the costs on those one-hop links.

        Arguments:
        - `neighbor_costs`:  Array of (entity_index, cost) tuples for
                             one-hop neighbors of this entity in this network.

        Return Value: This function should return an array of `Packet`s to be
        sent from this entity (if any) to neighboring entities.
        '''
        for neighbor, cost in neighbor_costs:
            self.costs[neighbor] = cost;
            self.next_hops[neighbor] = neighbor;
            self.neighbor_costs[neighbor] = cost;

        outgoing_packets = [];
        for neighbor in self.neighbor_costs:
            outgoing_packets.append(packet.Packet(neighbor, self.costs.copy()))

        return outgoing_packets;

    def update(self, pkt):
        '''
        This function is called when a packet arrives for this entity.

        Arguments:
        - `pkt`: The incoming packet of type `Packet`.

        Return Value: This function should return an array of `Packet`s to be
        sent from this entity (if any) to neighboring entities.
        '''
        source = pkt.get_source();
        received_costs = pkt.get_costs();
        link_cost = self.neighbor_costs[source];
        changed = False;
        outgoing_packets = [];

        for destination in range(self.number_of_entities):
            candiate_cost = link_cost + received_costs[destination];

            if candiate_cost < self.costs[destination]:
                self.costs[destination] = candiate_cost;
                self.next_hops[destination] = source;
                changed = True; 

    
        if changed == True: 
            for neighbor in self.neighbor_costs:
                outgoing_packets.append(packet.Packet(neighbor, self.costs.copy()))

        return outgoing_packets;

    def get_all_costs(self):
        '''
        This function is used by the simulator to retrieve the calculated routes
        and costs from an entity. This is most useful at the end of the
        simulation to collect the resulting routing state.

        Return Value: This function should return an array of (next_hop, cost)
        tuples for _every_ entity in the network based on the entity's current
        understanding of those costs. The array should be sorted such that the
        first element of the array is the next hop and cost to entity index 0,
        second element is to entity index 1, etc.

        IMPORTANT: Unreachable destinations must be reported with a cost of
        exactly 999. Other representations of infinity (e.g. -1 or
        float('inf')) will be marked incorrect by the autograder.
        '''
        all_cost = [];
        for destination in range(self.number_of_entities):
            entry = (self.next_hops[destination], self.costs[destination])
            all_cost.append(entry)
        return all_cost;

    def forward_next_hop(self, destination):
        '''
        Return the best next hop for a packet with the given destination.

        Arguments:
        - `destination`: The final destination of the packet.

        Return Value: The index of the best neighboring entity to use as the
        next hop.
        '''
        return self.next_hops[destination]
