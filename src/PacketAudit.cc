#include <fstream>
#include <vector>
#include <cstdio>
#include <unordered_map>
#include "inet/common/packet/Packet.h"

#include "Gate4B.h"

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

    std::unique_ptr<Gate4B> session;
    std::map<cComponent *, int> boundary;
    std::ofstream hops, wire;
    std::ofstream path;
    std::map<cComponent *, std::string> checkpoints;
    void watch(cModule *iface, const std::string& label, bool subscribed=false) {
        auto queue = iface->getSubmodule("queue");
        checkpoints.emplace(queue,label);
        if (!subscribed)
            for (auto sig : {pushed,pulled,dropped}) queue->subscribe(sig,this);
    }
    std::set<cMessage *> inFlight;
    std::vector<int> delays;
    int step = 0;
    std::unique_ptr<LiveGate> gateControl;
    cMessage *observe = nullptr, *apply = nullptr, *expire = nullptr;

    ~PacketAudit() override {
        for (auto msg : inFlight) cancelAndDelete(msg);
        cancelAndDelete(observe);
        cancelAndDelete(apply);
        cancelAndDelete(expire);
    }
    int numInitStages() const override { return inet::NUM_INIT_STAGES; }
    void initialize(int stage) override {
        if (stage == inet::INITSTAGE_LAST && par("controlSeconds").intValue() > 0) {
            auto network = getParentModule();
            if (par("sessionControl").boolValue()) {
                session.reset(new Gate4B());
                session->start(network, SimTime(par("bindingUntil").doubleValue()).inUnit(SIMTIME_NS),
                               par("maxKnownFlows").intValue(), par("intentControl").boolValue());
                if (par("learningReports").boolValue()) {
                    auto& reports = ServiceReports::local();
                    reports.learning=true;
                    reports.clients=network->par("numUe").intValue();
                    reports.files.open("results/files6.csv");
                    reports.files << "time_ns,sink,opened,bytes\n";
                }
                std::ifstream delay("results/delays.txt");
                int ms;
                while (delay>>ms) {
                    if (ms<0 || ms>2000) throw cRuntimeError("Invalid delay");
                    delays.push_back(ms);
                }
                if ((int)delays.size()!=par("controlSeconds").intValue()-1)
                    throw cRuntimeError("Incomplete delay schedule");
                hops.open("results/boundaries.csv");
                hops << "boundary,time_ns,trace,seq,network_bytes\n";
                wire.open("results/interface.csv");
                wire << "time_ns,traffic,ip_bytes\n";
                for (int i=-1; i<network->par("numCells").intValue(); ++i) {
                    auto node=i<0 ? network->getSubmodule("upf") : network->getSubmodule("gnb",i);
                    auto queue=node->getSubmodule("pppIf")->getSubmodule("queue");
                    boundary[queue] = i;
                    queue->subscribe(pulled,this);
                }
                if (par("pathReports").boolValue()) {
                    if (!par("learningReports").boolValue()) throw cRuntimeError("Missing learning reports");
                    path.open("results/path64.csv");
                    path << "id,hop,event,time_ns\n";
                    auto& parts=ServiceReports::local().parts;
                    parts.open("results/messages64.csv");
                    parts << "session,port,sent_ns,received_ns\n";
                    watch(network->getSubmodule("router")->getSubmodule("ppp",1),"edge",true);
                    watch(network->getSubmodule("target")->getSubmodule("ppp",0),"server_out");
                    watch(network->getSubmodule("router")->getSubmodule("ppp",0),"edge_out");
                    for (int i=0; i<network->par("numCells").intValue(); ++i)
                        watch(network->getSubmodule("upf")->getSubmodule("ppp",i),"upf_out");
                }
            } else {
                gateControl.reset(new LiveGate());
                gateControl->start(network->getSubmodule("router"));
            }
            observe = new cMessage("observe");
            apply = new cMessage("apply");
            expire = new cMessage("expire");
            for (auto msg : {observe, apply, expire}) msg->setSchedulingPriority(-100);
            if (session) expire->setSchedulingPriority(-110);  // Expiry precedes an observation at the same instant.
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
        if (session) {
            if (msg == observe) {
                int id=session->observe();
                if (id) {
                    auto action = new cMessage("apply4B");
                    action->setSchedulingPriority(-90);
                    action->setKind(id);
                    inFlight.insert(action);
                    scheduleAt(simTime()+SimTime(delays.at(step),SIMTIME_MS),action);
                }
                if (++step < (int)delays.size()) scheduleAt(simTime()+1,observe);
            } else if (msg == expire) session->expire();
            else {
                if (session->install(msg->getKind(),SimTime(par("ruleTtl").doubleValue()).inUnit(SIMTIME_NS)))
                    rescheduleAt(SimTime(session->expires(),SIMTIME_NS),expire);
                inFlight.erase(msg);
                delete msg;
            }
            return;
        }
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
        if (path.is_open()) {
            const auto& point=checkpoints.find(source);
            const auto& entry=boundary.find(source);
            const char *name=packet->getName();
            if (std::strncmp(name,"reply-",6)==0) name+=6;
            if ((entry!=boundary.end() || point!=checkpoints.end()) && std::strncmp(name,"probe",5)==0) {
                std::string label=entry!=boundary.end() ? (entry->second<0 ? "upf" : "gnb") : point->second;
                path << name << ',' << label << ',' << (signal==pushed ? "in" : signal==pulled ? "out" : "drop")
                     << ',' << now << '\n';
            }
            if (point!=checkpoints.end() && point->second!="edge") return;
        }
        if (session && boundary.count(source)) {
            int port,seq;
            if (std::sscanf(packet->getName(),"flow%d-%d",&port,&seq)==2)
                hops << boundary.at(source) << ',' << now << ',' << port << ',' << seq << ','
                     << packet->getByteLength() << '\n';
            return;
        }
        if (session && signal!=sent && signal!=received &&
                check_and_cast<cModule *>(source)->getParentModule()->getIndex()==1) {
            session->queueEvent(now,signal==pushed ? 1 : -1,signal==dropped);
            if (signal==pulled) {
                const char *name=packet->getName();
                wire << now << ',' << (!std::strncmp(name,"flow",4) ? "udp" :
                       !std::strncmp(name,"probe",5) ? "request" : "other") << ','
                     << packet->getByteLength() << '\n';
            }
        }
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
        if (path.is_open()) {
            path.close();
            auto& parts=ServiceReports::local().parts;
            parts.close();
            if (!path || !parts) throw cRuntimeError("Incomplete 6B.4 telemetry");
        }
        if (session) {
            session->finish();
            hops.close(); wire.close();
            if (!hops || !wire) throw cRuntimeError("4B logging failed");
        }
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
