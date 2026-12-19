package rl_5g_attackmitigation.simulations.networks;

import inet.networklayer.configurator.ipv4.Ipv4NetworkConfigurator;
import inet.node.inet.StandardHost;
import inet.visualizer.canvas.integrated.IntegratedCanvasVisualizer;
import simu5g.common.binder.Binder;
// without binder : UEs cannot attach , no 5G communication
import simu5g.common.carrierAggregation.CarrierAggregation;    // for managing frequency carriers
import simu5g.nodes.NrUe;
import simu5g.nodes.Upf;     // forwards packets between gNB and internet(server)
import simu5g.nodes.gNodeB;
import simu5g.world.radio.LteChannelControl;     // manages the shared radio channel
import rl_5g_attackmitigation.SocketStreamer;

network AttackNetwork
{
    parameters:
        int numUe = default(3);
        int numAttackers = default(2);
        @display("bgb=1200,700;bgi=background/terrain");

    submodules:

        // all nodes/components that exist in this network

        channelControl: LteChannelControl {
            @display("p=126,41;is=s");
        }
        binder: Binder {
            @display("p=128,128;is=s");
        }
        carrierAggregation: CarrierAggregation {
            @display("p=129,235;is=s");
        }
        configurator: Ipv4NetworkConfigurator {
            @display("p=126,358");
        }
        visualizer: IntegratedCanvasVisualizer {
            @display("p=140,503");
        }
        server: StandardHost {
            @display("p=800,100;i=device/server2");
        }
        upf: Upf {
            @display("p=550,100");
        }
        gnb: gNodeB {
            @display("p=450,300");
        }
        ue[numUe]: NrUe {
            @display("p=491,445,r,120;i=device/smartphone");
        }
        attacker[numAttackers]: NrUe {
            @display("p=324,564,r,150;i=device/smartphone,red");
        }

        socketStreamer: SocketStreamer {
            parameters:
                numUe = parent.numUe;
                numAttackers = parent.numAttackers;
                streamInterval = 1.0s;
                pythonHost = "127.0.0.1";
                pythonPort = 9999;
                @display("p=315,385;is=s");
        }

    connections allowunconnected:
        server.pppg++ <--> { @display("ls=black;ls=5"); datarate = 10Gbps; delay = 1ms; } <--> upf.filterGate;
        upf.pppg++ <--> { @display("ls=black;ls=5"); datarate = 10Gbps; delay = 1ms; } <--> gnb.ppp;
}
