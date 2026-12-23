#include <fstream>
#include <memory>
#include "inet/applications/udpapp/UdpBasicApp.h"
#include "inet/applications/base/ApplicationPacket_m.h"
#include "inet/common/TimeTag_m.h"

using namespace omnetpp;
using inet::ClockTime;

// The optional third field marks a discardable media frame. It stays at the
// source. Ordinary demand shares the socket and is never suppressed.
class TraceUdpApp : public inet::UdpBasicApp
{
    std::ifstream trace;
    std::ofstream feedback, skipped;
    std::unique_ptr<inet::UdpSocket> alternate;
    int tracePort = -1, alternatePort = -1;
    bool useAlternate = false;

    void initialize(int stage) override {
        UdpBasicApp::initialize(stage);
        if (stage == inet::INITSTAGE_LOCAL) {
            tracePort = localPort;
            alternatePort = par("alternatePort");
            if (alternatePort > 0) {
                localPort = par("wirePort");
                if (localPort < 12000 || alternatePort < 12000 || localPort == alternatePort)
                    throw cRuntimeError("Invalid Phase 3B UDP port pair");
            }
        }
    }
    long candidate = -1;
    int nextBytes = 0;
    bool reports = false, discardable = false;
    int percent = 100, credit = 0;
    simtime_t lastFrame = -2, sessionStart = -1;

    void processPacket(inet::Packet *packet) override {
        if (reports) {
            auto sent = packet->peekData()->getTag<inet::CreationTimeTag>()->getCreationTime();
            auto rtt = simTime() - sent;
            if (sessionStart >= SIMTIME_ZERO && sent >= sessionStart && simTime() - lastFrame < 1) {
                if (rtt > par("rttBudget"))
                    percent = std::max(25, percent / 2);
                else
                    percent = std::min(100, percent + 10);
            }
            feedback << simTime().inUnit(SIMTIME_NS) << ',' << rtt.inUnit(SIMTIME_NS)
                     << ',' << percent << '\n';
        }
        UdpBasicApp::processPacket(packet);
    }

    bool admit() {
        if (!discardable)
            return true;
        if (simTime() - lastFrame >= 1) {
            sessionStart = simTime();
            percent = 100;
            credit = 0;
        }
        lastFrame = simTime();
        credit += percent;
        if (credit < 100)
            return false;
        credit -= 100;
        return true;
    }

    void processSend() override {
        if (!trace.is_open()) {
            if (alternatePort > 0) {
                alternate.reset(new inet::UdpSocket());
                alternate->setOutputGate(gate("socketOut"));
                alternate->bind(alternatePort);
            }
            trace.open("results/input/" + std::to_string(tracePort) + ".txt");
            if (!trace)
                throw cRuntimeError("Missing Phase 2 input for port %d", localPort);
            reports = par("useReports");
            if (reports) {
                feedback.open("results/reports-" + std::to_string(tracePort) + ".csv");
                feedback << "received_ns,rtt_ns,percent\n";
                skipped.open("results/skipped-" + std::to_string(tracePort) + ".txt");
            }
        }
        else if (admit()) {
            auto name = "flow" + std::to_string(tracePort) + "-" + std::to_string(numSent);
            auto packet = new inet::Packet(name.c_str());
            auto payload = inet::makeShared<inet::ApplicationPacket>();
            payload->setChunkLength(inet::B(nextBytes));
            payload->setSequenceNumber(numSent++);
            payload->addTag<inet::CreationTimeTag>()->setCreationTime(simTime());
            packet->insertAtBack(payload);
            static const auto sent = registerSignal("packetSent");
            emit(sent, packet);
            (useAlternate ? *alternate : socket).sendTo(packet, destAddresses.at(0), destPort);
        }
        else
            skipped << candidate << '\n';

        trace >> std::ws;
        if (trace.eof())
            return;
        int64_t nanos;
        if (!(trace >> nanos >> nextBytes) || nextBytes <= 0 || (reports && !(trace >> discardable)) ||
                (alternate && !(trace >> useAlternate)))
            throw cRuntimeError("Invalid Phase 2 trace for port %d", localPort);
        SimTime next(nanos, SIMTIME_NS);
        ++candidate;
        if (next < simTime())
            throw cRuntimeError("Unordered input trace");
        scheduleClockEventAfter(SIMTIME_AS_CLOCKTIME(next - simTime()), selfMsg);
    }

    void finish() override {
        if (reports) {
            feedback.close();
            skipped.close();
            if (!feedback || !skipped)
                throw cRuntimeError("Failed to record receiver feedback");
        }
        UdpBasicApp::finish();
    }
};

Define_Module(TraceUdpApp);
