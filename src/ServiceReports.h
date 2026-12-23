#pragma once
#include <map>
#include <utility>
#include <vector>
#include <array>
#include <sstream>
#include <fstream>

// Trusted aggregate client reporting fixture, one network per simulation.
// Cohorts leave the table only after every request deadline has elapsed.
struct ServiceReports {
    using Counts = std::pair<int,int>;
    std::map<int, Counts> cohorts;
    bool enabled = false;
    // Opt-in instrumented applications. No purpose flags or flow names.
    bool learning = false;
    // A synthetic application update contains the datagrams of one socket
    // in a 100 ms capture interval. No purpose, role or attacker flag.
    std::ofstream parts;
    void fragment(int client, int port, int64_t sent, int64_t received = -1) {
        if (parts.is_open())
            parts << client << ',' << port << ',' << sent << ',' << received << '\n';
    }
    int clients = 0;
    using PerSession = std::map<int,std::pair<int64_t,int64_t>>;
    std::map<int,PerSession> udp;
    std::map<int,std::map<int,int64_t>> progress;
    std::map<int,std::pair<int,int64_t>> opened;
    std::map<int,int64_t> delivered;
    std::ofstream files;
    void upload(int id, int64_t now, int64_t bytes, bool start) {
        if (!learning) return;
        int sec = now/1000000000LL;
        if (start) opened[id]={sec,bytes};
        else progress[sec][id]+=bytes;
        files << now << ',' << id << ',' << start << ',' << bytes << '\n';
    }
    std::string report(int sec) {
        std::ostringstream msg;
        auto counts=cohorts[sec];
        msg << "F6 " << sec << ' ' << counts.first << ' ' << counts.second;
        for (int i=0;i<clients;++i) {
            auto u=udp[sec][i];
            msg << ' ' << u.first << ' ' << u.second;
        }
        for (const auto& item:opened) {
            auto id=item.first;
            auto bytes=item.second.second;
            if (item.second.first>sec || delivered[id]>=bytes) continue;
            auto delta=progress[sec][id];
            msg << ' ' << delta << ' ' << bytes;
            delivered[id]+=delta;
        }
        progress.erase(sec);
        udp.erase(sec);
        return msg.str();
    }
    static ServiceReports& local() {
        static ServiceReports store;
        return store;
    }
    void request(int64_t sent) {
        if (enabled) ++cohorts[sent/1000000000LL].first;
    }
    void reply(int64_t sent, int64_t now) {
        if (enabled && now >= sent && now - sent <= 200000000)
            ++cohorts[sent/1000000000LL].second;
    }
    Counts close(int second) {
        auto counts = cohorts[second];
        cohorts.erase(second);
        return counts;
    }
};
