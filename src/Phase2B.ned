package rl_5g_attackmitigation;

import inet.applications.udpapp.UdpSink;
import inet.applications.tcpapp.TcpSessionApp;

simple FeedbackSink extends UdpSink
{
    parameters:
        @class(FeedbackSink);
        double reportInterval @unit(s) = default(200ms);
}

simple FileUpload extends TcpSessionApp
{
    parameters:
        @class(FileUpload);
        int sinkIndex;
}
