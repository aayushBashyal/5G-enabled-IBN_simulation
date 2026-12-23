#include <map>
#include "inet/applications/udpapp/UdpSink.h"
#include "inet/applications/base/ApplicationPacket_m.h"
#include "inet/common/TimeTag_m.h"
#include "inet/networklayer/common/L3AddressTag_m.h"
#include "inet/transportlayer/common/L4PortTag_m.h"

#include "SessionPorts.h"
#include "ServiceReports.h"
#include "inet/networklayer/common/L3AddressResolver.h"
using namespace omnetpp;

// Sample every target flow identically. Echo the original creation time over
// the simulated reverse path so each sender can measure a round trip.
class FeedbackSink : public inet::UdpSink
{
    std::map<std::pair<inet::L3Address,int>, simtime_t> nextReport;
    std::map<inet::L3Address,int> receivers;
    std::map<inet::L3Address,int> clientIndex;
    long reports = 0;
    std::map<int, int> feedbackPort;

    void initialize(int stage) override {
        UdpSink::initialize(stage);
        if (stage == inet::INITSTAGE_LAST) {
            auto network = getParentModule()->getParentModule();
            for (int i = 0; i < network->par("numUe").intValue(); ++i) {
                auto ue = network->getSubmodule("ue", i);
                auto ports = sessionPorts(ue->getSubmodule("app", 0));
                if (!ports.empty()) clientIndex[inet::L3AddressResolver().addressOf(ue)]=i;
                if (!ports.empty()) receivers[inet::L3AddressResolver().addressOf(ue)] = ports.front();
            }
        }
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
        auto address = packet->getTag<inet::L3AddressInd>()->getSrcAddress();
        auto& s=ServiceReports::local();
        if (s.learning) {
            auto sent=packet->peekData()->getTag<inet::CreationTimeTag>()->getCreationTime();
            s.fragment(clientIndex.at(address),port,sent.inUnit(SIMTIME_NS),simTime().inUnit(SIMTIME_NS));
            if (simTime()-sent<=SimTime(200,SIMTIME_MS))
                s.udp[sent.inUnit(SIMTIME_S)][clientIndex.at(address)].second+=packet->getByteLength();
        }
        if (!receivers.empty()) port = receivers.at(address);
        auto key = std::make_pair(address, port);
        if (simTime() >= nextReport[key]) {
            auto sent = packet->peekData()->getTag<inet::CreationTimeTag>()->getCreationTime();
            auto payload = inet::makeShared<inet::ApplicationPacket>();
            payload->setChunkLength(inet::B(32));
            payload->addTag<inet::CreationTimeTag>()->setCreationTime(sent);
            auto reply = new inet::Packet("receiverReport");
            reply->insertAtBack(payload);
            socket.sendTo(reply, address, port);
            nextReport[key] = simTime() + par("reportInterval");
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
