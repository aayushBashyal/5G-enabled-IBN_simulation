package rl_5g_attackmitigation;

simple SocketStreamer
{
		parameters:
			int numUe = default(3);
			int numAttackers = default(2);
			double streamInterval @unit(s) = default(1.0s);
			string pythonHost = default("127.0.0.1");
			int pythonPort = default(9999);
			int    cmdPort = default(9998);
			
	}