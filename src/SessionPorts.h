#pragma once
#include <set>
#include <sstream>
#include <vector>

// Slots are transport bindings. Numeric ordering carries no application role.
inline std::vector<int> sessionPorts(omnetpp::cModule *app)
{
    std::istringstream values(app->par("sessionPorts").stdstringValue());
    std::vector<int> ports;
    std::set<int> unique;
    int port;
    while (values >> port) {
        if (port < 12000 || port > 65535 || !unique.insert(port).second || ports.size() >= 8)
            throw omnetpp::cRuntimeError("Bad session binding");
        ports.push_back(port);
    }
    if (!values.eof()) throw omnetpp::cRuntimeError("Malformed session ports");
    return ports;
}
