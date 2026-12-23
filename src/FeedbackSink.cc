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
    std::map<int, int> feedbackPort;

    void initialize(int stage) override {
        UdpSink::initialize(stage);
        if (stage == inet::INITSTAGE_LOCAL) {
            auto network = getParentModule()->getParentModule();
            for (int ue = 0; ue < network->par("numUe").intValue(); ++ue) {
                auto app = network->getSubmodule("ue", ue)->getSubmodule("app", 0);
                int alt = app->par("alternatePort");
                if (alt > 0)
                    feedbackPort[alt] = app->par("wirePort").intValue();
            }
        }
    }

    void processPacket(inet::Packet *packet) override {
        int port = packet->getTag<inet::L4PortInd>()->getSrcPort();
        // Share the report cadence across both sockets of a UE. Echo to its
        // primary receiver so splitting one application cannot double feedback.
        auto primary = feedbackPort.find(port);
        if (primary != feedbackPort.end()) port = primary->second;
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
