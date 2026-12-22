#pragma once

#include <array>
#include <sstream>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include "inet/networklayer/contract/INetfilter.h"
#include "inet/networklayer/ipv4/Ipv4Header_m.h"
#include "inet/networklayer/common/L3AddressResolver.h"
#include "inet/transportlayer/udp/UdpHeader_m.h"

// Router IPv4 FORWARD hook. This class has no access to workload role labels.
// Time and sequence numbers are transport/audit keys only.
class LiveGate : public inet::NetfilterBase::HookBase
{
    static constexpr int N = 50;
    static constexpr int64_t NS = 1000000000LL;
    static constexpr int64_t BURST = 3200LL * 8 * NS;
    struct Bucket {
        int cap = 0, id = 0;
        int64_t last = 0, credit = BURST;
        void refill(int64_t now) {
            credit = std::min(BURST, credit + std::min(NS, now - last) * cap);
            last = now;
        }
    };
    std::array<Bucket, N> rules;
    std::array<int, N> offered{}, pending{};
    int channel = -1, tick = 0, depth = 0, drops = 0;
    int64_t area = 0, changed = 0;
    inet::Ipv4Address target;
    std::ofstream ingress, events;

    bool transmit(const std::string& s) {
        return channel >= 0 && ::send(channel, s.data(), s.size(), MSG_NOSIGNAL) == (ssize_t)s.size();
    }
    void log(int id, int port, const char *event, int cap = 0) {
        events << id << ',' << port << ',' << event << ',' << omnetpp::simTime().inUnit(omnetpp::SIMTIME_NS)
               << ',' << cap << '\n';
    }
    void failed() {
        log(tick, 0, "failed");
        ::close(channel);
        channel = -1; // No renewal. The independent expiry timer remains armed.
    }

  public:
    ~LiveGate() override { if (channel >= 0) ::close(channel); }
    void start(omnetpp::cModule *router) {
        target = inet::L3AddressResolver().resolve("target").toIpv4();
        auto ip = router->getSubmodule("ipv4")->getSubmodule("ip");
        omnetpp::check_and_cast<inet::INetfilter *>(ip)->registerHook(0, this);
        ingress.open("results/ingress.csv");
        events.open("results/rules.csv");
        ingress << "time_ns,port,seq,bytes,rule_id,denied\n";
        events << "command,port,event,time_ns,cap_bps\n";
        sockaddr_un addr{};
        addr.sun_family = AF_UNIX;
        std::strcpy(addr.sun_path, "/tmp/ibn/control.sock");
        channel = ::socket(AF_UNIX, SOCK_SEQPACKET, 0);
        timeval timeout{15, 0};
        if (channel < 0 || ::connect(channel, (sockaddr *)&addr, sizeof(addr)) ||
                setsockopt(channel, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout)) ||
                setsockopt(channel, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout)))
            throw omnetpp::cRuntimeError("Cannot open Phase 3 local control channel");
    }

    void queueEvent(int64_t now, int delta, bool drop) {
        area += depth * (now - changed);
        changed = now;
        depth += delta;
        drops += drop;
    }

    bool observe() {
        if (channel < 0) return false;
        ++tick;
        queueEvent(tick * NS, 0, false);
        std::ostringstream msg;
        msg << "O " << tick << ' ' << area << ' ' << drops;
        for (int value : offered) msg << ' ' << value;
        for (const auto& rule : rules) msg << ' ' << rule.cap;
        area = drops = 0;
        offered.fill(0);
        char buffer[4096];
        auto n = transmit(msg.str()) ? ::recv(channel, buffer, sizeof(buffer), 0) : -1;
        if (n <= 0 || n >= (ssize_t)sizeof(buffer)) { failed(); return false; }
        std::istringstream reply(std::string(buffer, n));
        int id;
        std::string kind;
        if (!(reply >> kind >> id) || kind != "C" || id != tick) { failed(); return false; }
        for (auto& cap : pending)
            if (!(reply >> cap) || (cap != 0 && (cap < 128000 || cap > 10000000))) {
                failed(); return false;
            }
        if (reply >> kind) { failed(); return false; }
        log(tick, 0, "received");
        return true;
    }

    void install() {
        auto now = omnetpp::simTime().inUnit(omnetpp::SIMTIME_NS);
        for (int i = 0; i < N; ++i) {
            auto& r = rules[i];
            int port = 10000 + 2 * i;
            if (r.cap) {
                log(r.id, port, pending[i] ? "superseded" : "released", r.cap);
                r.refill(now); // A renewal never grants another free burst.
            }
            if (pending[i]) {
                r.cap = pending[i];
                r.id = tick;
                r.last = now;
                log(tick, port, "installed", r.cap);
            }
            else r = Bucket{};
        }
        if (transmit("A " + std::to_string(tick) + " " + std::to_string(now)))
            log(tick, 0, "ack");
        else failed();
    }

    void expire() {
        for (int i = 0; i < N; ++i) {
            auto& r = rules[i];
            if (r.cap) log(r.id, 10000 + 2*i, "expired", r.cap);
            r = Bucket{};
        }
    }

    Result datagramForwardHook(inet::Packet *packet) override {
        auto ip = packet->peekAtFront<inet::Ipv4Header>();
        if (ip->getProtocolId() != inet::IP_PROT_UDP || ip->getDestAddress() != target)
            return ACCEPT;
        if (ip->isFragment()) throw omnetpp::cRuntimeError("Unexpected target UDP fragment");
        auto udp = packet->peekDataAt<inet::UdpHeader>(ip->getChunkLength());
        int port = udp->getSrcPort();
        if (udp->getDestPort() != 5000 || port < 10000 || port >= 10100 || port % 2)
            return ACCEPT;
        int i = (port - 10000) / 2;
        int bytes = inet::B(udp->getTotalLengthField() - udp->getChunkLength()).get();
        auto now = omnetpp::simTime().inUnit(omnetpp::SIMTIME_NS);
        offered[i] += 8 * bytes;
        auto& r = rules[i];
        bool denied = false;
        if (r.cap) {
            r.refill(now);
            denied = r.credit < bytes * 8 * NS;
            if (!denied) r.credit -= bytes * 8 * NS;
        }
        // Read the audit key only after making the forwarding decision.
        int auditPort, seq;
        if (std::sscanf(packet->getName(), "flow%d-%d", &auditPort, &seq) != 2 || port != auditPort)
            throw omnetpp::cRuntimeError("Audit port does not match UDP header");
        ingress << now << ',' << port << ',' << seq << ',' << bytes << ',' << r.id << ',' << denied << '\n';
        return denied ? DROP : ACCEPT;
    }
    Result datagramPreRoutingHook(inet::Packet *) override { return ACCEPT; }
    Result datagramLocalInHook(inet::Packet *) override { return ACCEPT; }
    Result datagramLocalOutHook(inet::Packet *) override { return ACCEPT; }
    Result datagramPostRoutingHook(inet::Packet *) override { return ACCEPT; }

    void finish() {
        ingress.close();
        events.close();
        if (!ingress || !events || !transmit("E"))
            throw omnetpp::cRuntimeError("Control or recording failed. See rules.csv");
    }
};
