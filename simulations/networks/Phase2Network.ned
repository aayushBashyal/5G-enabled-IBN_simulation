package rl_5g_attackmitigation.simulations.networks;

import rl_5g_attackmitigation.PacketAudit;

network Phase2Network extends Phase1Network
{
    submodules:
        audit: PacketAudit { @display("p=65,620"); }
}
