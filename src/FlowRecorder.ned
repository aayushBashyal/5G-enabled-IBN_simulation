package rl_5g_attackmitigation;

simple FlowRecorder
{
    parameters:
        double interval @unit(s) = default(1s);
        @display("i=block/table");
}
