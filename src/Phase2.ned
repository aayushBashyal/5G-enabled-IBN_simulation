package rl_5g_attackmitigation;

import inet.applications.udpapp.UdpBasicApp;

simple TraceUdpApp extends UdpBasicApp
{
    parameters:
        @class(TraceUdpApp);
        // Optional Phase 3B wire sockets. localPort remains the stable trace key.
        int wirePort = default(-1);
        int alternatePort = default(-1);
        bool useReports = default(false);
        double rttBudget @unit(s) = default(80ms);
}

simple PacketAudit
{
    parameters:
        @display("i=block/table");
        bool includeTcp = default(false);
        int controlSeconds = default(0);
        double commandDelay @unit(s) = default(20ms);
        double ruleTtl @unit(s) = default(1500ms);
}
