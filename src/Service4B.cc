#include "inet/applications/udpapp/UdpSink.h"
#include "inet/applications/base/ApplicationPacket_m.h"
#include "inet/networklayer/common/L3AddressTag_m.h"
#include "inet/transportlayer/common/L4PortTag_m.h"
#include "inet/queueing/queue/PacketQueue.h"
#include "inet/networklayer/ipv4/Ipv4Header_m.h"
#include <fstream>
#include <map>

using namespace omnetpp;

class Reply4B : public inet::UdpSink
{
    std::ofstream requests;
    void processPacket(inet::Packet *packet) override {
        if (!requests.is_open()) {
            requests.open("results/server.csv");
            requests << "request,time_ns\n";
        }
        auto addr = packet->getTag<inet::L3AddressInd>()->getSrcAddress();
        auto port = packet->getTag<inet::L4PortInd>()->getSrcPort();
        requests << packet->getName() << ',' << simTime().inUnit(SIMTIME_NS) << '\n';
        auto reply = new inet::Packet(("reply-"+std::string(packet->getName())).c_str());
        // A real reverse-path echo. The name serves as correlation ID in the audit.
        reply->insertAtBack(packet->peekData());
        socket.sendTo(reply,addr,port);
        UdpSink::processPacket(packet);
    }
    void finish() override {
        requests.close();
        if (!requests) throw cRuntimeError("Request logging failed");
        UdpSink::finish();
    }
};

Define_Module(Reply4B);

// Packet round robin over source IPv4 addresses. Shared tail-drop buffer.
// All IPv4 transports participate. Preserve FIFO within each source.
class SourceRoundRobin : public inet::queueing::PacketQueue
{
    inet::Ipv4Address last;
    inet::Packet *choose() const {
        std::map<inet::Ipv4Address,inet::Packet *> heads;
        for (int i=0; i<getNumPackets(); ++i) {
            auto packet = getPacket(i);
            heads.emplace(packet->peekAtFront<inet::Ipv4Header>()->getSrcAddress(),packet);
        }
        if (heads.empty()) return nullptr;
        auto next = heads.upper_bound(last);
        return (next==heads.end() ? heads.begin() : next)->second;
    }
    inet::Packet *canPullPacket(cGate *) const override { return choose(); }
    inet::Packet *pullPacket(cGate *gate) override {
        Enter_Method("pullPacket");
        auto next = choose();
        last = next->peekAtFront<inet::Ipv4Header>()->getSrcAddress();
        if (next!=queue.front()) {
            queue.remove(next);
            queue.insertBefore(queue.front(),next);
        }
        return PacketQueue::pullPacket(gate);
    }
};
Define_Module(SourceRoundRobin);
