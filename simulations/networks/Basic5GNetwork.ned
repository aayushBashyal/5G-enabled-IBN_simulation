package rl_5g_attackmitigation.simulations.networks;

import inet.networklayer.configurator.ipv4.Ipv4NetworkConfigurator;
import inet.node.inet.StandardHost;
import inet.visualizer.canvas.integrated.IntegratedCanvasVisualizer;
import simu5g.common.binder.Binder;
import simu5g.common.carrierAggregation.CarrierAggregation;
import simu5g.nodes.NrUe;
import simu5g.nodes.Upf;
import simu5g.nodes.gNodeB;
import simu5g.world.radio.LteChannelControl;
import rl_5g_attackmitigation.SocketStreamer;

network Basic5GNetwork
{
    parameters:
        int numUe = default(3);
        @display("bgb=1200,700");

    submodules:

        channelControl: LteChannelControl {
            @display("p=88,38;is=s");
        }

        binder: Binder {
            @display("p=89,108;is=s");
        }

        carrierAggregation: CarrierAggregation {
            @display("p=90,175;is=s");
        }

        configurator: Ipv4NetworkConfigurator {
            @display("p=90,252");
        }

        server: StandardHost {
            @display("p=700,100;i=device/server2");
        }

        upf: Upf {
            @display("p=500,100");
        }

        gnb: gNodeB {
            @display("p=400,300");
        }

        ue[numUe]: NrUe {
            @display("p=214,395,r,100");
        }
        socketStreamer: SocketStreamer {
            parameters:
                numUe        = parent.numUe;
                // ↑ Matches Basic5GNetwork's numUe (3)
                numAttackers = 0;
                // ↑ NO attackers in this network - set to 0
                // SocketStreamer will skip attacker loop entirely
                streamInterval = 1.0s;
                pythonHost   = "127.0.0.1";
                pythonPort   = 9999;
            @display("p=90,329;is=s");
        }

    connections allowunconnected:
        server.pppg++ <--> { @display("ls=black;ls=5"); datarate = 10Gbps; delay = 1ms; } <--> upf.filterGate;
        upf.pppg++ <--> { @display("ls=black;ls=5"); datarate = 10Gbps; delay = 1ms; } <--> gnb.ppp;
}
