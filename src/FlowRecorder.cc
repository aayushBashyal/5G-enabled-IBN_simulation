#include <omnetpp.h>
#include <cmath>
#include <deque>
#include <string>
#include <unordered_map>

#include "inet/common/TimeTag_m.h"
#include "inet/common/packet/Packet.h"
#include "inet/transportlayer/common/L4PortTag_m.h"

using namespace omnetpp;

class FlowRecorder : public cSimpleModule, public cListener
{
    struct Window {
        long sent = 0, received = 0;
        long sentBytes = 0, receivedBytes = 0;
        double delaySum = 0, variationSum = 0;
        long pairs = 0;
    };

    struct Flow {
        std::string name;
        cModule *sink = nullptr;
        Window window;
        long totalReceived = 0;
        double lastDelay = -1;
        cOutVector sent, received, sentBytes, receivedBytes, delay, jitter;

        void configure(const std::string& prefix) {
            name = prefix;
            sent.setName((name + ".sentPackets").c_str());
            received.setName((name + ".receivedPackets").c_str());
            sentBytes.setName((name + ".sentBytes").c_str());
            receivedBytes.setName((name + ".receivedBytes").c_str());
            delay.setName((name + ".meanDelay").c_str());
            jitter.setName((name + ".meanAbsDelayChange").c_str());
            delay.setUnit("s");
            jitter.setUnit("s");
        }

        void flush() {
            sent.record(window.sent);
            received.record(window.received);
            sentBytes.record(window.sentBytes);
            receivedBytes.record(window.receivedBytes);
            if (window.received)
                delay.record(window.delaySum / window.received);
            if (window.pairs)
                jitter.record(window.variationSum / window.pairs);
            window = {};
        }
    };

    std::deque<Flow> flows;
    std::unordered_map<int, size_t> byPort;
    bool sessionMode = false;
    simtime_t interval, lastFlush;
    cMessage *tick = nullptr;
    simsignal_t sentSignal, receivedSignal;

    void initialize() override {
        interval = par("interval");
        if (interval <= SIMTIME_ZERO)
            throw cRuntimeError("Recording interval must be positive");
        auto *network = getParentModule();
        sentSignal = registerSignal("packetSent");
        receivedSignal = registerSignal("packetReceived");
        for (int service = 0; service < 2; ++service) {
            const char *name = service == 0 ? "target" : "background";
            auto *sink = network->getSubmodule(name)->getSubmodule("app", 0);
            sink->subscribe(receivedSignal, this);
            for (int index = 0; index < network->par("numUe").intValue(); ++index) {
                auto *ue = network->getSubmodule("ue", index);
                auto *app = ue->getSubmodule("app", service);
                if (app->hasPar("sessionPorts") && *app->par("sessionPorts").stringValue()) sessionMode = true;
                int port = app->par("localPort").intValue();
                if (!byPort.emplace(port, flows.size()).second)
                    throw cRuntimeError("Duplicate UDP source port %d", port);
                if (app->hasPar("alternatePort") && app->par("alternatePort").intValue() > 0) {
                    for (auto field : {"wirePort", "alternatePort"})
                        if (!byPort.emplace(app->par(field).intValue(), flows.size()).second)
                            throw cRuntimeError("Duplicate Phase 3B wire port");
                }
                flows.emplace_back();
                flows.back().sink = sink;
                flows.back().configure(std::string(ue->getFullName()) + "." + name);
                app->subscribe(sentSignal, this);
            }
        }
        tick = new cMessage("observation");
        tick->setSchedulingPriority(-1);
        scheduleAt(interval, tick);
    }

    void receiveSignal(cComponent *source, simsignal_t signal, cObject *value, cObject *) override {
        auto *packet = check_and_cast<inet::Packet *>(value);
        bool sending = signal == sentSignal;
        int port = sending ? source->par("localPort").intValue()
                           : packet->getTag<inet::L4PortInd>()->getSrcPort();
        // Offline vector accounting only. Router rules never use this key.
        if (!sending && sessionMode && std::sscanf(packet->getName(), "flow%d-", &port) != 1)
            throw cRuntimeError("Missing recording key");
        auto& flow = flows.at(byPort.at(port));
        auto& window = flow.window;
        if (sending) {
            ++window.sent;
            window.sentBytes += packet->getByteLength();
            return;
        }
        if (source != flow.sink)
            throw cRuntimeError("Unexpected sink for %s", flow.name.c_str());
        ++flow.totalReceived;
        ++window.received;
        window.receivedBytes += packet->getByteLength();
        auto created = packet->peekData()->getTag<inet::CreationTimeTag>()->getCreationTime();
        double delay = (simTime() - created).dbl();
        window.delaySum += delay;
        if (flow.lastDelay >= 0) {
            window.variationSum += std::abs(delay - flow.lastDelay);
            ++window.pairs;
        }
        flow.lastDelay = delay;
    }

    void handleMessage(cMessage *message) override {
        for (auto& flow : flows)
            flow.flush();
        lastFlush = simTime();
        scheduleAt(lastFlush + interval, message);
    }

    void finish() override {
        for (auto& flow : flows) {
            if (lastFlush < simTime())
                flow.flush();
            recordScalar((flow.name + ".delivered").c_str(), flow.totalReceived);
        }
        recordScalar("observedSeconds", simTime().dbl());
    }

  public:
    ~FlowRecorder() override { cancelAndDelete(tick); }
};

Define_Module(FlowRecorder);
