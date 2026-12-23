#include <set>
#include "ServiceReports.h"
#include "inet/applications/tcpapp/TcpSessionApp.h"
#include "inet/common/packet/Packet.h"

using namespace omnetpp;

// One TCP session per selected UE and one dedicated sink per file. Measure
// completion at the receiver, even if the last ACK arrives much later.
class FileUpload : public inet::TcpSessionApp, public cListener
{
    std::set<uint64_t> starts;
    long repeats = 0, samples = 0, delivered = 0;
    double rttSum = 0;
    simtime_t attempted = -1, established = -1, completed = -1, failed = -1;

    void initialize(int stage) override {
        TcpSessionApp::initialize(stage);
        if (stage == inet::INITSTAGE_LOCAL) {
            auto ue = getParentModule();
            auto target = ue->getParentModule()->getSubmodule("target");
            auto sink = target->getSubmodule("app", par("sinkIndex").intValue());
            sink->subscribe("packetReceived", this);
            ue->subscribe("rtt", this);
            ue->subscribe("sndNxt", this);
        }
    }

    void connect() override {
        attempted = simTime();
        ServiceReports::local().upload(par("sinkIndex").intValue(),simTime().inUnit(SIMTIME_NS),sendBytes,true);
        TcpSessionApp::connect();
    }

    void socketEstablished(inet::TcpSocket *socket) override {
        established = simTime();
        TcpSessionApp::socketEstablished(socket);
    }

    void socketFailure(inet::TcpSocket *socket, int code) override {
        failed = simTime();
        TcpSessionApp::socketFailure(socket, code);
    }

    void receiveSignal(cComponent *, simsignal_t, cObject *value, cObject *) override {
        auto bytes = check_and_cast<inet::Packet *>(value)->getByteLength();
        delivered += bytes;
        ServiceReports::local().upload(par("sinkIndex").intValue(),simTime().inUnit(SIMTIME_NS),bytes,false);
        if (delivered == sendBytes)
            completed = simTime();
    }

    void receiveSignal(cComponent *, simsignal_t, const SimTime& value, cObject *) override {
        rttSum += value.dbl();
        ++samples;
    }

    void receiveSignal(cComponent *, simsignal_t, double value, cObject *) override {
        rttSum += value;
        ++samples;
    }

    void receiveSignal(cComponent *, simsignal_t, uintval_t sequence, cObject *) override {
        if (!starts.insert(sequence).second)
            ++repeats;
    }

    void receiveSignal(cComponent *, simsignal_t, intval_t sequence, cObject *) override {
        if (!starts.insert(sequence).second)
            ++repeats;
    }

    void finish() override {
        recordScalar("attempted_s", attempted.dbl());
        recordScalar("established_s", established.dbl());
        recordScalar("completed_s", completed.dbl());
        recordScalar("failed_s", failed.dbl());
        recordScalar("deliveredBytes", delivered);
        recordScalar("rttSamples", samples);
        recordScalar("rttSum_s", rttSum);
        recordScalar("dataSegments", starts.size() + repeats);
        recordScalar("repeatedDataStarts", repeats);
        TcpSessionApp::finish();
    }
};

Define_Module(FileUpload);
