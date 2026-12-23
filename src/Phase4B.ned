package rl_5g_attackmitigation;

import inet.queueing.queue.DropTailQueue;
import inet.applications.udpapp.UdpSink;

simple SourceRoundRobin extends DropTailQueue
{
    parameters:
        @class(SourceRoundRobin);
}

simple Reply4B extends UdpSink
{
    parameters:
        @class(Reply4B);
}
