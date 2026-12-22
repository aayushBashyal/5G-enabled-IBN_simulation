#include <map>
#include "inet/applications/udpapp/UdpSink.h"
#include "inet/applications/base/ApplicationPacket_m.h"
#include "inet/common/TimeTag_m.h"
#include "inet/networklayer/common/L3AddressTag_m.h"
#include "inet/transportlayer/common/L4PortTag_m.h"

using namespace omnetpp;

// Sample every target flow identically. Echo the original creation time over
// the simulated reverse path so each sender can measure a round trip.
class FeedbackSink : public inet::UdpSink
{
    std::map<int, simtime_t> nextReport;
    long reports = 0;

    void processPacket(inet::Packet *packet) override {
        int port = packet->getTag<inet::L4PortInd>()->getSrcPort();
        if (simTime() >= nextReport[port]) {
            auto address = packet->getTag<inet::L3AddressInd>()->getSrcAddress();
            auto sent = packet->peekData()->getTag<inet::CreationTimeTag>()->getCreationTime();
            auto payload = inet::makeShared<inet::ApplicationPacket>();
            payload->setChunkLength(inet::B(32));
            payload->addTag<inet::CreationTimeTag>()->setCreationTime(sent);
            auto reply = new inet::Packet("receiverReport");
            reply->insertAtBack(payload);
            socket.sendTo(reply, address, port);
            nextReport[port] = simTime() + par("reportInterval");
            ++reports;
        }
        UdpSink::processPacket(packet);
    }

    void finish() override {
        recordScalar("reportsSent", reports);
        UdpSink::finish();
    }
};

Define_Module(FeedbackSink);
