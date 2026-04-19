# Traffic-Classification-SDN

**Student:** CHIRRA Yuktha Praneel | PES2UG24AM049  
**Course:** Computer Networks  
 

---

## Problem Statement
Modern networks carry mixed traffic (ICMP, HTTP, TCP, UDP) each with different
QoS needs. This project builds a POX SDN controller that classifies traffic by
protocol in real time, installs prioritised OpenFlow rules, blocks h1 ↔ h4 at
the switch level, and reports per-protocol statistics.

---

## SDN Architecture
- **Application Layer:** traffic_classifier.py  
- **Control Layer:** POX 0.7.0 over OpenFlow 1.0 on TCP port 6633  
- **Data Layer:** OVS switch executing flow rules  

---

## Topology
Single-switch star topology:
- h1 — 10.0.0.1
- h2 — 10.0.0.2
- h3 — 10.0.0.3
- h4 — 10.0.0.4 **(BLOCKED — h1 ↔ h4 traffic dropped)**
- s1 — OVS Switch
- c0 — POX RemoteController at 127.0.0.1:6633

---

## Setup & Installation

### Prerequisites
```bash
sudo apt install mininet openvswitch-switch iperf3 wireshark -y
git clone https://github.com/noxrepo/pox
```

### Run the Project

**Terminal 1 — Start POX Controller:**
```bash
cd ~/pox
cp ~/traffic_classification/traffic_classifier.py ext/
python3 pox.py log.level --DEBUG traffic_classifier
```

**Terminal 2 — Start Mininet Topology:**
```bash
sudo python3 ~/traffic_classification/topology.py
```

---

## Test Commands

```bash
mininet> pingall                        # connectivity test
mininet> h1 ping -c 4 h2               # allowed (0% loss)
mininet> h1 ping -c 4 h4               # blocked (100% loss)
mininet> h4 ping -c 4 h1               # blocked (100% loss)
mininet> h2 iperf -s &
mininet> h1 iperf -c 10.0.0.2 -t 5     # ~9.2 Mbits/sec
mininet> sh ovs-ofctl dump-flows s1    # view flow table
```

---

## Expected Output
- h1, h2, h3 can ping each other freely (0% loss)
- h1 ↔ h4 is completely blocked (100% loss both directions)
- pingall shows 16% packet loss (only h1↔h4 pair blocked)
- Flow table shows priority=65535 DROP rules for h4
- iperf shows ~9.2 Mbits/sec between h1 and h2

---

## Flow Rules Installed
| Priority | Match | Action |
|---|---|---|
| 65535 | ip, nw_src=10.0.0.4 | DROP |
| 65535 | ip, nw_dst=10.0.0.4 | DROP |
| 65535 | ip, nw_src=10.0.0.1, nw_dst=10.0.0.4 | DROP |
| 65535 | ip, nw_dst=10.0.0.1, nw_src=10.0.0.4 | DROP |
| 20 | TCP port 8000 (HTTP) | forward |
| 30 | ICMP | forward |
| 15 | UDP | forward |
| 10 | TCP | forward |
| 1 | default | forward |
| 0 | table-miss | CONTROLLER |

---

