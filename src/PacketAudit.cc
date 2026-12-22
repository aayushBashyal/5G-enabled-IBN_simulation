#include <fstream>
#include <vector>
#include <cstdio>
#include <unordered_map>
#include "inet/common/packet/Packet.h"

#include "LiveGate.h"

using namespace omnetpp;

// The application sequence number survives forwarding in the packet name.
// It is an audit key only. Payload generation and forwarding never read this table.
class PacketAudit : public cSimpleModule, public cListener
{
    struct Record {
        int bytes;
        int64_t sent;
        int64_t queued = -1, pulled = -1, dropped = -1, received = -1;
    };
    std::vector<std::vector<Record>> flows;
    simsignal_t sent, received, pushed, pulled, dropped, transmission;
    std::ofstream links;
    std::ofstream tcp;
    std::unordered_map<int64_t, int64_t> enqueued;

    void tcpEvent(inet::Packet *packet, simsignal_t signal, int64_t now) {
        auto id = packet->getId();
        if (signal == pushed) {
            if (!enqueued.emplace(id, now).second)
                throw cRuntimeError("Duplicate queue push");
            return;
        }
        tcp << enqueued.at(id) << ',' << (signal == pulled ? now : -1)
            << ',' << (signal == dropped ? now : -1) << '\n';
        enqueued.erase(id);
    }

    std::unique_ptr<LiveGate> gateControl;
    cMessage *observe = nullptr, *apply = nullptr, *expire = nullptr;

    ~PacketAudit() override {
        cancelAndDelete(observe);
        cancelAndDelete(apply);
        cancelAndDelete(expire);
    }
    int numInitStages() const override { return inet::NUM_INIT_STAGES; }
    void initialize(int stage) override {
        if (stage == inet::INITSTAGE_LAST && par("controlSeconds").intValue() > 0) {
            gateControl.reset(new LiveGate());
            gateControl->start(getParentModule()->getSubmodule("router"));
            observe = new cMessage("observe");
            apply = new cMessage("apply");
            expire = new cMessage("expire");
            for (auto msg : {observe, apply, expire}) msg->setSchedulingPriority(-100);
            scheduleAt(1, observe);
        }
        if (stage != 0) return;
        auto network = getParentModule();
        sent = registerSignal("packetSent");
        received = registerSignal("packetReceived");
        pushed = registerSignal("packetPushStarted");
        pulled = registerSignal("packetPulled");
        dropped = registerSignal("packetDropped");
        transmission = registerSignal("transmissionStateChanged");
        links.open("results/link.csv");
        links << "service,time_ns,busy\n";
        if (par("includeTcp").boolValue()) {
            tcp.open("results/tcp_queue.csv");
            tcp << "queued_ns,pulled_ns,dropped_ns\n";
        }
        int count = network->par("numUe").intValue();
        flows.resize(2 * count);
        for (int service = 0; service < 2; ++service) {
            auto sink = network->getSubmodule(service ? "background" : "target");
            sink->getSubmodule("app", 0)->subscribe(received, this);
            for (int ue = 0; ue < count; ++ue)
                network->getSubmodule("ue", ue)->getSubmodule("app", service)->subscribe(sent, this);
            auto iface = network->getSubmodule("router")->getSubmodule("ppp", service + 1);
            auto queue = iface->getSubmodule("queue");
            for (auto signal : {pushed, pulled, dropped})
                queue->subscribe(signal, this);
            iface->getSubmodule("ppp")->subscribe(transmission, this);
        }
    }

    void handleMessage(cMessage *msg) override {
        if (msg == observe) {
            if (gateControl->observe()) {
                scheduleAt(simTime() + par("commandDelay"), apply);
                if (simTime() + 1 < par("controlSeconds").intValue())
                    scheduleAt(simTime() + 1, observe);
            }
        }
        else if (msg == apply) {
            gateControl->install();
            rescheduleAt(simTime() + par("ruleTtl"), expire);
        }
        else gateControl->expire();
    }

    void receiveSignal(cComponent *source, simsignal_t, intval_t value, cObject *) override {
        auto iface = check_and_cast<cModule *>(source)->getParentModule();
        links << iface->getIndex() - 1 << ',' << simTime().inUnit(SIMTIME_NS) << ',' << value << '\n';
    }

    void receiveSignal(cComponent *source, simsignal_t signal, cObject *value, cObject *) override {
        auto packet = check_and_cast<inet::Packet *>(value);
        auto now = simTime().inUnit(SIMTIME_NS);
        if (gateControl && signal != sent && signal != received &&
                check_and_cast<cModule *>(source)->getParentModule()->getIndex() == 1)
            gateControl->queueEvent(now, signal == pushed ? 1 : -1, signal == dropped);
        int port, seq;
        if (std::sscanf(packet->getName(), "flow%d-%d", &port, &seq) != 2) {
            if (tcp.is_open() && signal != sent && signal != received &&
                    check_and_cast<cModule *>(source)->getParentModule()->getIndex() == 1) {
                tcpEvent(packet, signal, now);
                return;
            }
            throw cRuntimeError("Unidentified Phase 2 packet %s", packet->getName());
        }
        auto& flow = flows.at(port - 10000);
        if (signal == sent) {
            if (seq != static_cast<int>(flow.size()))
                throw cRuntimeError("Nonsequential packet id");
            flow.push_back({static_cast<int>(packet->getByteLength()), now});
            return;
        }
        auto& record = flow.at(seq);
        auto& time = signal == received ? record.received :
                     signal == pushed ? record.queued :
                     signal == pulled ? record.pulled : record.dropped;
        if (time != -1)
            throw cRuntimeError("Repeated packet event for %s", packet->getName());
        time = now;
    }

    void finish() override {
        if (gateControl) gateControl->finish();
        links.close();
        if (tcp.is_open()) {
            for (const auto& entry : enqueued)
                tcp << entry.second << ",-1,-1\n";
            tcp.close();
            if (!tcp)
                throw cRuntimeError("Failed to record TCP queue events");
        }
        std::ofstream output("results/packets.csv");
        output << "port,seq,bytes,sent_ns,queued_ns,pulled_ns,dropped_ns,received_ns\n";
        for (size_t i = 0; i < flows.size(); ++i) {
            int seq = 0;
            for (const auto& record : flows[i])
                output << i + 10000 << ',' << seq++ << ',' << record.bytes << ',' << record.sent
                       << ',' << record.queued << ',' << record.pulled << ',' << record.dropped
                       << ',' << record.received << '\n';
        }
        output.close();
        if (!links || !output)
            throw cRuntimeError("Failed to write Phase 2 packet audit");
    }
};

Define_Module(PacketAudit);
