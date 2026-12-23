package rl_5g_attackmitigation.simulations.networks;

// Only the optional two-cell mobility fixture has peer signalling links.
network Phase4BHandover extends Phase2Network
{
    connections:
        gnb[0].x2++ <--> { datarate = 10Gbps; delay = 1ms; } <--> gnb[1].x2++;
}
