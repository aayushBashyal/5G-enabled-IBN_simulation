#ifndef SOCKETSTREAMER_H_
#define SOCKETSTREAMER_H_

#include <omnetpp.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <fcntl.h>
#include <string>
#include <sstream>
#include <cstring>
#include <vector>
#include <unordered_map>

using namespace omnetpp;

struct NodeState {
    long   prevPktsSent = 0;
    double origInterval = -1.0;   // needed to restore rate after unblock
};

struct AppState {
    double origInterval = -1.0;
    cMessage *pausedTimer = nullptr;
};

class SocketStreamer : public cSimpleModule
{
private:
    int                sockfd;        // Outbound: SocketStreamer → Python
    int                cmdSockfd;     // Inbound:  Python → SocketStreamer
    struct sockaddr_in pythonAddr;
    cMessage          *tickMsg;

    int         numUe;
    int         numAttackers;
    double      streamInterval;
    std::string pythonHost;
    int         pythonPort;
    int         cmdPort;
    double      prevTime;

    std::unordered_map<std::string, NodeState> nodeStates;
    std::unordered_map<std::string, int>       nodePolicy;  // 0=pass,1=rate-limit,2=block
    std::unordered_map<cModule*, AppState>      appStates;

protected:
    virtual void initialize()             override;
    virtual void handleMessage(cMessage*) override;
    virtual void finish()                 override;

    // ── Data pipeline ─────────────────────────────────────────────────────
    void   streamStats();
    long   readNumSent(cModule *appMod);
    long   readNewPkts(const std::string &name, cModule *nodeMod);
    double readPktSize(cModule *nodeMod);
    void   sendJSON(const std::string &name, double now,
                    double rate, long delta,
                    double pktSize, bool isAttacker);

    // ── Enforcement ───────────────────────────────────────────────────────
    void        pollCommands();
    void        enforcePolicy(const std::string &name, cModule *nodeMod,
                              int action, int prevAction);
    cMessage*   cancelAppTimer(cModule *appMod);
    cModule*    findNodeModule(const std::string &name);
    const char* actionName(int action);
};

#endif
