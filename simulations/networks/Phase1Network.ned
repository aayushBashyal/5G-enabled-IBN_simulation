package rl_5g_attackmitigation.simulations.networks;

import inet.networklayer.configurator.ipv4.Ipv4NetworkConfigurator;
import inet.node.inet.Router;
import inet.node.inet.StandardHost;
import inet.visualizer.canvas.integrated.IntegratedCanvasVisualizer;
import rl_5g_attackmitigation.FlowRecorder;
import simu5g.common.binder.Binder;
import simu5g.common.carrierAggregation.CarrierAggregation;
import simu5g.nodes.NrUe;
import simu5g.nodes.Upf;
import simu5g.nodes.gNodeB;
import simu5g.world.radio.LteChannelControl;

module Phase1Ue extends NrUe
{
    parameters:
        int cellIndex = index % parent.numCells;
        int slot = int(index / parent.numCells);
        servingNodeId = 0;
        nrServingNodeId = default(cellIndex + 1);
        mobility.cx = default((300 + 540 * cellIndex + 70 * (slot % 5)) * 1m);
        mobility.cy = default((490 + 65 * int(slot / 5)) * 1m);
        mobility.speed = default(parent.walkSpeed);
}

network Phase1Network
{
    parameters:
        int numUe = default(50);
        int numCells = default(2);
        double coreRate @unit(bps) = default(10Gbps);
        double targetRate @unit(bps) = default(10Mbps);
        double backgroundRate @unit(bps) = default(10Mbps);
        double walkSpeed @unit(mps) = default(0mps);
        @display("bgb=1300,860");

    submodules:
        channelControl: LteChannelControl { @display("p=65,50;is=s"); }
        binder: Binder { @display("p=65,145;is=s"); }
        carrierAggregation: CarrierAggregation { @display("p=65,240;is=s"); }
        configurator: Ipv4NetworkConfigurator { @display("p=65,335;is=s"); }
        visualizer: IntegratedCanvasVisualizer { @display("p=65,430;is=s"); }
        recorder: FlowRecorder { @display("p=65,525"); }

        target: StandardHost { @display("p=490,55;i=device/server2"); }
        background: StandardHost { @display("p=950,55;i=device/server2"); }
        router: Router {
            @display("p=720,145");
            gates:
                pppg[3];
        }
        upf: Upf { @display("p=720,245"); }
        gnb[numCells]: gNodeB {
            macNodeId = index + 1;
            mobility.initialX = (440 + 540 * index) * 1m;
            mobility.initialY = 395m;
            @display("p=440,395,row,540");
        }
        ue[numUe]: Phase1Ue {
            @display("i=device/smartphone;is=s");
        }

    connections:
        for i=0..numCells-1 {
            gnb[i].ppp <--> { datarate = parent.coreRate; delay = 1ms; } <--> upf.pppg++;
        }
        upf.filterGate <--> { datarate = parent.coreRate; delay = 1ms; } <--> router.pppg[0];
        router.pppg[1] <--> { datarate = parent.targetRate; delay = 1ms; } <--> target.pppg++;
        router.pppg[2] <--> { datarate = parent.backgroundRate; delay = 1ms; } <--> background.pppg++;
}
