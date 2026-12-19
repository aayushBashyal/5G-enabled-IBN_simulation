#include "SocketStreamer.h"

Define_Module(SocketStreamer);

// ─────────────────────────────────────────────────────────────────────────────
void SocketStreamer::initialize()
{
    numUe          = par("numUe").intValue();
    numAttackers   = par("numAttackers").intValue();
    streamInterval = par("streamInterval").doubleValue();
    pythonHost     = par("pythonHost").stdstringValue();
    pythonPort     = par("pythonPort").intValue();
    cmdPort        = par("cmdPort").intValue();
    prevTime       = 0.0;

    // ── Outbound UDP socket (SocketStreamer → Python) ─────────────────────
    sockfd = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (sockfd < 0) throw cRuntimeError("SocketStreamer: socket() failed");

    memset(&pythonAddr, 0, sizeof(pythonAddr));
    pythonAddr.sin_family      = AF_INET;
    pythonAddr.sin_port        = htons(pythonPort);
    pythonAddr.sin_addr.s_addr = inet_addr(pythonHost.c_str());

    // ── Inbound command socket (Python → SocketStreamer) ──────────────────
    // Non-blocking: simulation never stalls waiting for commands.
    cmdSockfd = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (cmdSockfd < 0) throw cRuntimeError("SocketStreamer: cmd socket() failed");

    struct sockaddr_in cmdBind;
    memset(&cmdBind, 0, sizeof(cmdBind));
    cmdBind.sin_family      = AF_INET;
    cmdBind.sin_port        = htons(cmdPort);
    cmdBind.sin_addr.s_addr = INADDR_ANY;

    fcntl(cmdSockfd, F_SETFL, O_NONBLOCK);
    if (bind(cmdSockfd, (struct sockaddr*)&cmdBind, sizeof(cmdBind)) < 0)
        throw cRuntimeError("SocketStreamer: cmd bind() failed — is port %d free?", cmdPort);

    EV_INFO << "[SocketStreamer] data  -> " << pythonHost << ":" << pythonPort << "\n"
            << "[SocketStreamer] cmds  <- port " << cmdPort << "\n"
            << "[SocketStreamer] interval = " << streamInterval << "s\n";

    tickMsg = new cMessage("tick");
    scheduleAt(simTime() + streamInterval, tickMsg);
}

// ─────────────────────────────────────────────────────────────────────────────
void SocketStreamer::handleMessage(cMessage *msg)
{
    if (msg == tickMsg) {
        streamStats();
        scheduleAt(simTime() + streamInterval, tickMsg);
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// Drain all pending command messages from Python (non-blocking)
void SocketStreamer::pollCommands()
{
    char buf[512];
    while (true) {
        ssize_t n = recv(cmdSockfd, buf, sizeof(buf) - 1, 0);
        if (n <= 0) break;
        buf[n] = '\0';

        std::string s(buf);

        // Parse {"node":"attacker[0]","action":2}
        auto nodePos = s.find("\"node\":\"");
        auto actPos  = s.find("\"action\":");
        if (nodePos == std::string::npos || actPos == std::string::npos)
            continue;

        nodePos += 8;
        auto nodeEnd = s.find("\"", nodePos);
        if (nodeEnd == std::string::npos) continue;

        std::string node   = s.substr(nodePos, nodeEnd - nodePos);
        int         action = 0;
        try { action = std::stoi(s.substr(actPos + 9, 1)); }
        catch (...) { continue; }

        int prevAction = nodePolicy.count(node) ? nodePolicy[node] : 0;

        // Only act if policy actually changed
        if (action == prevAction) continue;
        nodePolicy[node] = action;

        cModule *nodeMod = findNodeModule(node);
        if (nodeMod)
            enforcePolicy(node, nodeMod, action, prevAction);

        EV_INFO << "[SocketStreamer] " << node
                << " policy: " << actionName(prevAction)
                << " -> " << actionName(action) << "\n";
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// Resolve node name ("attacker[2]", "ue[0]") to cModule*
cModule* SocketStreamer::findNodeModule(const std::string &name)
{
    size_t lb = name.find('[');
    size_t rb = name.find(']');
    if (lb == std::string::npos || rb == std::string::npos) return nullptr;

    int idx = 0;
    try { idx = std::stoi(name.substr(lb + 1, rb - lb - 1)); }
    catch (...) { return nullptr; }

    if (name.find("attacker") != std::string::npos)
        return getParentModule()->getSubmodule("attacker", idx);
    if (name.find("ue") != std::string::npos)
        return getParentModule()->getSubmodule("ue", idx);

    return nullptr;
}

// ─────────────────────────────────────────────────────────────────────────────
void SocketStreamer::enforcePolicy(const std::string &name,
                                   cModule *nodeMod,
                                   int action, int prevAction)
{
    if (!nodeMod) return;

    for (int appIdx = 0; ; ++appIdx) {
        cModule *appMod = nodeMod->getSubmodule("app", appIdx);
        if (!appMod) break;

        AppState &st = appStates[appMod];

        // Record original sendInterval once
        if (st.origInterval < 0) {
            try {
                st.origInterval = appMod->par("sendInterval").doubleValue();
            } catch (...) {
                st.origInterval = 0.1;
            }
        }

        if (action == 2) {
            // Keep UdpBasicApp's own timer so it can be resumed later.
            if (prevAction != 2)
                st.pausedTimer = cancelAppTimer(appMod);
            EV_INFO << "[ENFORCE] BLOCK " << name
                    << " app[" << appIdx << "] — send timer cancelled\n";

        } else {
            // PASS or RATE-LIMIT. Restore the original app timer on unblock.
            try {
                if (st.origInterval > 0)
                    appMod->par("sendInterval").setDoubleValue(
                        action == 1 ? st.origInterval * 2.0 : st.origInterval);
            } catch (...) {}

            if (prevAction == 2 && st.pausedTimer) {
                cSimpleModule *appSimple = check_and_cast<cSimpleModule*>(appMod);
                cContextSwitcher context(appSimple);
                appSimple->scheduleAt(simTime() +
                    (st.origInterval > 0 ? st.origInterval : 0.1), st.pausedTimer);
                st.pausedTimer = nullptr;
                EV_INFO << "[ENFORCE] UNBLOCK " << name
                        << " app[" << appIdx << "] — send timer rescheduled\n";
            }
        }
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// Pause UdpBasicApp's own timer without deleting it.
cMessage* SocketStreamer::cancelAppTimer(cModule *appMod)
{
    if (!appMod) return nullptr;

    cFutureEventSet *fes = getSimulation()->getFES();

    for (int i = 0; i < fes->getLength(); i++) {
        cEvent   *ev  = fes->get(i);
        cMessage *msg = dynamic_cast<cMessage*>(ev);
        if (msg && msg->isSelfMessage()
                && msg->getArrivalModule() == appMod
                && strcmp(msg->getName(), "sendTimer") == 0) {
            cSimpleModule *appSimple = check_and_cast<cSimpleModule*>(appMod);
            cContextSwitcher context(appSimple);
            return appSimple->cancelEvent(msg);
        }
    }
    return nullptr;
}

// ─────────────────────────────────────────────────────────────────────────────
long SocketStreamer::readNumSent(cModule *appMod)
{
    if (!appMod) return 0;
    cObject *obj = appMod->findObject("numSent");
    if (!obj) return 0;
    try { return std::stol(obj->str()); }
    catch (...) { return 0; }
}

// ─────────────────────────────────────────────────────────────────────────────
long SocketStreamer::readNewPkts(const std::string &name, cModule *nodeMod)
{
    if (!nodeMod) return 0;

    int policy = nodePolicy.count(name) ? nodePolicy[name] : 0;

    long totalCurrent = 0;
    for (int i = 0; ; ++i) {
        cModule *app = nodeMod->getSubmodule("app", i);
        if (!app) break;
        totalCurrent += readNumSent(app);
    }

    NodeState &st = nodeStates[name];

    if (policy == 2) {
        st.prevPktsSent = totalCurrent;
        return 0;
    }

    long delta = totalCurrent - st.prevPktsSent;
    if (delta < 0) delta = 0;
    st.prevPktsSent = totalCurrent;

    if (policy == 1) {
        return delta / 2;
    }

    return delta;
}

// ─────────────────────────────────────────────────────────────────────────────
double SocketStreamer::readPktSize(cModule *nodeMod)
{
    if (!nodeMod) return 512.0;
    cModule *app = nodeMod->getSubmodule("app", 0);
    if (!app) return 512.0;
    try { return (double)app->par("messageLength").intValue(); }
    catch (...) { return 512.0; }
}

// ─────────────────────────────────────────────────────────────────────────────
void SocketStreamer::streamStats()
{
    pollCommands();  // drain command socket first — enforce before reporting

    double now       = simTime().dbl();
    double timeDelta = now - prevTime;
    if (timeDelta <= 0) timeDelta = streamInterval;

    for (int i = 0; i < numUe; ++i) {
        cModule *ue = getParentModule()->getSubmodule("ue", i);
        if (!ue) continue;
        std::string name = "ue[" + std::to_string(i) + "]";

        NodeState &st = nodeStates[name];
        if (st.origInterval < 0) {
            cModule *app0 = ue->getSubmodule("app", 0);
            if (app0) {
                try { st.origInterval = app0->par("sendInterval").doubleValue(); }
                catch (...) { st.origInterval = 0.15; }
            }
        }

        long   delta   = readNewPkts(name, ue);
        double pktSize = readPktSize(ue);
        double rate    = delta / timeDelta;
        sendJSON(name, now, rate, delta, pktSize, false);
    }

    for (int i = 0; i < numAttackers; ++i) {
        cModule *atk = getParentModule()->getSubmodule("attacker", i);
        if (!atk) continue;
        std::string name = "attacker[" + std::to_string(i) + "]";

        NodeState &st = nodeStates[name];
        if (st.origInterval < 0) {
            cModule *app0 = atk->getSubmodule("app", 0);
            if (app0) {
                try { st.origInterval = app0->par("sendInterval").doubleValue(); }
                catch (...) { st.origInterval = 0.05; }
            }
        }

        long   delta   = readNewPkts(name, atk);
        double pktSize = readPktSize(atk);
        double rate    = delta / timeDelta;
        sendJSON(name, now, rate, delta, pktSize, true);
    }

    prevTime = now;
}

// ─────────────────────────────────────────────────────────────────────────────
void SocketStreamer::sendJSON(const std::string &name, double now,
                              double rate, long delta, double pktSize,
                              bool isAttacker)
{
    std::ostringstream j;
    j << std::fixed;
    j << "{"
      << "\"node\":\""      << name         << "\","
      << "\"time\":"        << now          << ","
      << "\"pkt_rate\":"    << rate         << ","
      << "\"pkt_delta\":"   << delta        << ","
      << "\"pkt_size\":"    << (int)pktSize << ","
      << "\"is_attacker\":" << (isAttacker ? 1 : 0)
      << "}";

    std::string data = j.str();
    sendto(sockfd, data.c_str(), data.length(), 0,
           (struct sockaddr*)&pythonAddr, sizeof(pythonAddr));
}

// ─────────────────────────────────────────────────────────────────────────────
void SocketStreamer::finish()
{
    std::string end = "{\"type\":\"SIM_END\",\"time\":"
                    + std::to_string(simTime().dbl()) + "}";
    sendto(sockfd, end.c_str(), end.length(), 0,
           (struct sockaddr*)&pythonAddr, sizeof(pythonAddr));

    EV_INFO << "[SocketStreamer] Final enforcement policies:\n";
    for (auto &kv : nodePolicy)
        EV_INFO << "  " << kv.first
                << " -> " << actionName(kv.second) << "\n";

    EV_INFO << "[SocketStreamer] Packet totals (proof of enforcement):\n";
    for (auto &kv : nodeStates)
        EV_INFO << "  " << kv.first
                << ": " << kv.second.prevPktsSent << " packets counted\n";

    close(sockfd);
    close(cmdSockfd);
    cancelAndDelete(tickMsg);
}

// ─────────────────────────────────────────────────────────────────────────────
const char* SocketStreamer::actionName(int action)
{
    switch (action) {
        case 0:  return "PASS";
        case 1:  return "RATE-LIMIT";
        case 2:  return "BLOCK";
        default: return "UNKNOWN";
    }
}
