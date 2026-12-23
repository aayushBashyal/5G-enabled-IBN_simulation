#pragma once
#include "LiveGate.h"
#include "SessionPorts.h"
#include "ServiceReports.h"
#include <chrono>
#include <set>

// One protected (router, destination, UDP/5000) routing domain. Binding lifetime
// is a single epoch in this experiment. Unknown addresses never inherit a cap.
class Gate4B : public inet::NetfilterBase::HookBase {
    using Clock = std::chrono::steady_clock;
    static constexpr int64_t NS = 1000000000LL;
    static constexpr int64_t BURST = 3200LL * 8 * NS;
    static int64_t stamp() { return omnetpp::simTime().inUnit(omnetpp::SIMTIME_NS); }
    static int64_t elapsed(Clock::time_point start) {
        return std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count();
    }
    struct Meter {
        int id = 0, rate = 0;
        int64_t since = 0, tokens = BURST;
        void refill(int64_t now) {
            tokens = std::min(BURST, tokens + std::min(NS, now-since) * rate);
            since = now;
        }
    };
    std::vector<Meter> meters;
    std::vector<int64_t> demand;
    std::map<inet::Ipv4Address,int> owner;
    std::map<std::pair<int,int>,int> flow;
    std::map<int,std::vector<int>> pending;
    bool intent = false;
    std::map<int,std::pair<int,int64_t>> authority;
    std::ofstream receipts;
    std::ofstream ingress, events, snapshots;
    int channel = -1, n = 0, tick = 0, installed = 0, drops = 0, depth = 0;
    int64_t area = 0, changed = 0, until = 0, expiry = 0;
    inet::Ipv4Address target;

    void send(const std::string& message) {
        if (::send(channel,message.data(),message.size(),MSG_NOSIGNAL) != (ssize_t)message.size())
            throw omnetpp::cRuntimeError("4B control send failed");
    }
    void log(int id, const char *status, int index=-1, int rate=0, int64_t wall=0) {
        events << id << ',' << stamp() << ',' << status << ',' << index << ',' << rate << ',' << wall << '\n';
    }
  public:
    ~Gate4B() override { if (channel>=0) ::close(channel); }

    void start(omnetpp::cModule *network, int64_t end, int limit, bool useIntent) {
        intent=useIntent;
        ServiceReports::local()=ServiceReports{};
        ServiceReports::local().enabled=intent;
        if (intent) {
            std::ifstream tape("results/authority.txt");
            int id, version;
            int64_t stop;
            while (tape >> id >> version >> stop) {
                if (id!=int(authority.size())+1 || version<0 || stop<0)
                    throw omnetpp::cRuntimeError("Invalid authorization schedule");
                authority[id]={version,stop};
            }
            if (!tape.eof() || authority.empty()) throw omnetpp::cRuntimeError("Missing authority");
            receipts.open("results/receipts.txt");
        }
        until = end;
        n = network->par("numUe").intValue();
        if (n<1 || n>256 || until<=0 || limit<1 || limit>8) throw omnetpp::cRuntimeError("Bad session profile");
        auto resolver = inet::L3AddressResolver();
        target = resolver.resolve("target").toIpv4();
        std::ofstream bindings("results/bindings.csv");
        bindings << "slot,session,address,port,epoch,until_ns\n";
        for (int i=0; i<n; ++i) {
            auto ue = network->getSubmodule("ue",i);
            auto ip = resolver.addressOf(ue).toIpv4();
            if (ip.isUnspecified() || !owner.emplace(ip,i).second)
                throw omnetpp::cRuntimeError("Ambiguous session binding");
            auto ports = sessionPorts(ue->getSubmodule("app",0));
            if (ports.empty()) throw omnetpp::cRuntimeError("Missing flow bindings");
            std::sort(ports.begin(),ports.end());
            // Simulate limited discovery without exposing roles or creating unbounded entries.
            if (ports.size() > static_cast<size_t>(limit)) ports.resize(limit);
            for (int p: ports) {
                int index = n + flow.size();
                flow.emplace(std::make_pair(i,p),index);
                bindings << index << ',' << i << ',' << ip << ',' << p << ",1," << until << '\n';
            }
        }
        bindings.close();
        if (!bindings) throw omnetpp::cRuntimeError("Binding write failed");
        demand.resize(n+flow.size());
        meters.resize(demand.size());
        auto ip = network->getSubmodule("router")->getSubmodule("ipv4")->getSubmodule("ip");
        omnetpp::check_and_cast<inet::INetfilter *>(ip)->registerHook(0,this);
        ingress.open("results/ingress.csv");
        events.open("results/rules.csv");
        snapshots.open("results/tokens.csv");
        ingress << "time_ns,session,address,port,slot,trace,seq,bytes,ip_bytes,rule_id,child_id,cause\n";
        events << "command,time_ns,event,slot,cap_bps,wall_ns\n";
        snapshots << "command,slot,rule_id,credit_bit_ns,last_ns\n";
        sockaddr_un addr{};
        addr.sun_family = AF_UNIX;
        std::strcpy(addr.sun_path,"/tmp/ibn/control.sock");
        channel = ::socket(AF_UNIX, SOCK_SEQPACKET, 0);
        timeval timeout{30,0};
        if (channel<0 || ::connect(channel,(sockaddr *)&addr,sizeof(addr)) ||
                setsockopt(channel,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof(timeout)) ||
                setsockopt(channel,SOL_SOCKET,SO_SNDTIMEO,&timeout,sizeof(timeout)))
            throw omnetpp::cRuntimeError("4B control unavailable");
    }
    void queueEvent(int64_t now,int delta,bool drop) {
        area += depth*(now-changed);
        changed = now;
        depth += delta;
        drops += drop;
    }
    int observe() {
        auto begin = Clock::now();
        ++tick;
        queueEvent(stamp(),0,false);
        const bool valid = stamp()<until;
        std::ostringstream msg;
        msg << (intent ? "V5 " : "V3 ") << tick << ' ' << valid << ' ' << pending.size() << ' '
            << std::max<int64_t>(0,expiry-stamp()) << ' ' << area << ' ' << drops;
        for (auto v: demand) msg << ' ' << v;
        for (size_t j=0; j<meters.size(); ++j) {
            auto& r=meters[j];
            msg << ' ' << r.rate;
            snapshots << tick << ',' << j << ',' << r.id << ',' << r.tokens << ',' << r.since << '\n';
        }
        if (intent) {
            if (ServiceReports::local().learning && tick>=2)
                send(ServiceReports::local().report(tick-2));
            auto closed=ServiceReports::local().close(tick-2);
            msg << ' ' << closed.first << ' ' << closed.second;
        }
        std::fill(demand.begin(),demand.end(),0);
        area = drops = 0;
        log(tick,"observed",-1,0,elapsed(begin));
        auto io = Clock::now();
        send(msg.str());
        char buf[65536];
        auto count = ::recv(channel,buf,sizeof(buf),0);
        if (count<=0 || count>=(ssize_t)sizeof(buf)) throw omnetpp::cRuntimeError("4B reply failed");
        std::istringstream in(std::string(buf,count));
        int id,epoch;
        std::string kind;
        if (!(in>>kind>>id>>epoch) || id!=tick || epoch!=valid || (kind!=(intent?"C5":"C3") && kind!="SKIP"))
            throw omnetpp::cRuntimeError("Stale or invalid control reply");
        if (intent) {
            receipts << std::string(buf,count) << '\n';
            if (kind=="C5") {
                int version;
                int64_t stop;
                if (!(in>>version>>stop) || !version || authority.at(id)!=std::make_pair(version,stop)
                    || stop<=stamp()) throw omnetpp::cRuntimeError("Intent authorization mismatch");
            }
        }
        if (kind=="SKIP" || !valid) {
            log(id,"abstained",-1,0,elapsed(io));
            return 0;
        }
        auto& caps = pending[id];
        caps.resize(meters.size());
        for (int& cap: caps)
            if (!(in>>cap) || (cap && (cap<128000 || cap>10000000)))
                throw omnetpp::cRuntimeError("Invalid V3 rate");
        if (in>>kind) throw omnetpp::cRuntimeError("Extra V3 fields");
        for (auto& entry: flow)
            if (caps[entry.second] && !caps[entry.first.first])
                throw omnetpp::cRuntimeError("Child requires parent meter");
        log(id,"received",-1,0,elapsed(io));
        return id;
    }
    bool install(int id,int64_t ttl) {
        auto start = Clock::now();
        int64_t now = stamp();
        auto caps = pending.at(id);
        pending.erase(id);
        int64_t authorizedUntil=intent ? std::min(until,authority.at(id).second) : until;
        if (id<=installed || now>=authorizedUntil || now-id*NS>=ttl) {
            log(id,"stale");
            send("S "+std::to_string(id)+" "+std::to_string(now));
            return false;
        }
        for (size_t i=0; i<meters.size(); ++i) {
            auto& r=meters[i];
            if (r.rate) {
                log(r.id,caps[i] ? "superseded" : "released",i,r.rate);
                r.refill(now);
            }
            if (caps[i]) {
                r.rate=caps[i]; r.id=id; r.since=now;
                log(id,"installed",i,r.rate);
            } else r=Meter{};
        }
        installed=id;
        expiry=std::min(now+ttl,authorizedUntil);
        log(id,"ack",-1,0,elapsed(start));
        send("A "+std::to_string(id)+" "+std::to_string(now));
        return true;
    }
    int64_t expires() const { return expiry; }
    void expire() {
        for (size_t i=0; i<meters.size(); ++i) {
            if (meters[i].rate) log(meters[i].id,"expired",i,meters[i].rate);
            meters[i]=Meter{};
        }
        expiry=0;
    }
    Result datagramForwardHook(inet::Packet *packet) override {
        auto ip=packet->peekAtFront<inet::Ipv4Header>();
        if (ip->getProtocolId()!=inet::IP_PROT_UDP || ip->getDestAddress()!=target) return ACCEPT;
        if (ip->isFragment()) throw omnetpp::cRuntimeError("Fragmented UDP outside profile");
        auto udp=packet->peekDataAt<inet::UdpHeader>(ip->getChunkLength());
        if (udp->getDestPort()!=5000) return ACCEPT;
        auto now=stamp();
        auto address=ip->getSrcAddress();
        auto it=owner.find(address);
        int i=it!=owner.end() && now<until ? it->second : -1;
        int port=udp->getSrcPort();
        auto child=flow.find({i,port});
        int j=child==flow.end() ? -1 : child->second;
        int bytes=inet::B(udp->getTotalLengthField()-udp->getChunkLength()).get();
        int64_t cost=bytes*8*NS;
        int cause=0;
        for (int slot: {i,j}) if (slot>=0) {
            demand[slot]+=bytes*8;
            auto& r=meters[slot];
            if (r.rate) {
                r.refill(now);
                if (r.tokens<cost) cause=slot==i ? 1 : 2;
            }
        }
        if (!cause) for (int slot: {i,j}) if (slot>=0 && meters[slot].rate) meters[slot].tokens-=cost;
        // Audit-only identity is read after the decision, including unattributed traffic.
        int trace,seq;
        if (std::sscanf(packet->getName(),"flow%d-%d",&trace,&seq)!=2)
            throw omnetpp::cRuntimeError("Missing audit key");
        ingress << now << ',' << i << ',' << address << ',' << port << ',' << j << ',' << trace << ','
                << seq << ',' << bytes << ',' << packet->getByteLength() << ','
                << (i<0 ? 0 : meters[i].id) << ',' << (j<0 ? 0 : meters[j].id) << ',' << cause << '\n';
        return cause ? DROP : ACCEPT;
    }
    Result datagramPreRoutingHook(inet::Packet *) override {return ACCEPT;}
    Result datagramLocalInHook(inet::Packet *) override {return ACCEPT;}
    Result datagramLocalOutHook(inet::Packet *) override {return ACCEPT;}
    Result datagramPostRoutingHook(inet::Packet *) override {return ACCEPT;}
    void finish() {
        ingress.close(); events.close(); snapshots.close();
        if (!ingress || !events || !snapshots || !pending.empty())
            throw omnetpp::cRuntimeError("Incomplete V3 audit");
        auto& s=ServiceReports::local();
        if (s.learning) {
            s.files.close();
            if (!s.files) throw omnetpp::cRuntimeError("Incomplete TCP log");
            send(s.report(tick-1));
            send(s.report(tick));
        }
        send("E");
    }
};
