from pox.core import core
from pox.lib.util import dpid_to_str
from pox.lib.packet.ipv4 import ipv4
import pox.openflow.libopenflow_01 as of
from pox.lib.addresses import IPAddr

log = core.getLogger()

# Block h1 <-> h4
BLOCKED_SRC = IPAddr("10.0.0.1")
BLOCKED_DST = IPAddr("10.0.0.4")

# PRIORITIES (VERY IMPORTANT)
PRI_BLOCK = 65535
PRI_ICMP  = 30
PRI_HTTP  = 20
PRI_TCP   = 10
PRI_UDP   = 15
PRI_DEFAULT = 1


class TrafficClassifier(object):

    def __init__(self, connection):
        self.connection = connection
        self.mac_to_port = {}
        self.stats = {
            'icmp': 0, 'http': 0,
            'tcp': 0, 'udp': 0,
            'blocked': 0, 'other': 0
        }

        connection.addListeners(self)
        log.info("Switch connected: %s", dpid_to_str(connection.dpid))

        self.install_block_rule()

    # 🔴 BLOCK RULE
    def install_block_rule(self):
        for src, dst in [(BLOCKED_SRC, BLOCKED_DST),
                         (BLOCKED_DST, BLOCKED_SRC)]:

            msg = of.ofp_flow_mod()
            msg.priority = PRI_BLOCK
            msg.match.dl_type = 0x0800
            msg.match.nw_src = src
            msg.match.nw_dst = dst

            self.connection.send(msg)

        log.info("[BLOCK] Installed h1 <-> h4 drop rule")

    # 🔍 CLASSIFICATION
    def classify(self, packet, packet_in, out_port):
        ip_pkt = packet.find('ipv4')

        if not ip_pkt:
            self.send_packet(packet_in, out_port)
            return

        msg = of.ofp_flow_mod()
        msg.match = of.ofp_match.from_packet(packet, packet_in.in_port)
        msg.data = packet_in

        # ICMP
        if ip_pkt.protocol == ipv4.ICMP_PROTOCOL:
            msg.priority = PRI_ICMP
            self.stats['icmp'] += 1
            log.info("[ICMP] %s -> %s", ip_pkt.srcip, ip_pkt.dstip)

        # TCP (HTTP on port 8000)
        elif ip_pkt.protocol == ipv4.TCP_PROTOCOL:
            tcp_pkt = ip_pkt.find('tcp')

            if tcp_pkt and (tcp_pkt.dstport == 8000 or tcp_pkt.srcport == 8000):
                msg.priority = PRI_HTTP
                self.stats['http'] += 1
                log.info("[HTTP] %s -> %s", ip_pkt.srcip, ip_pkt.dstip)
            else:
                msg.priority = PRI_TCP
                self.stats['tcp'] += 1
                log.info("[TCP] %s -> %s", ip_pkt.srcip, ip_pkt.dstip)

        # UDP
        elif ip_pkt.protocol == ipv4.UDP_PROTOCOL:
            msg.priority = PRI_UDP
            self.stats['udp'] += 1
            log.info("[UDP] %s -> %s", ip_pkt.srcip, ip_pkt.dstip)

        else:
            msg.priority = PRI_DEFAULT
            self.stats['other'] += 1

        msg.actions.append(of.ofp_action_output(port=out_port))
        self.connection.send(msg)
        self.print_stats()

    def send_packet(self, packet_in, out_port):
        msg = of.ofp_packet_out()
        msg.data = packet_in
        msg.actions.append(of.ofp_action_output(port=out_port))
        self.connection.send(msg)

    def print_stats(self):
        log.info("[STATS] ICMP=%d HTTP=%d TCP=%d UDP=%d BLOCKED=%d",
                 self.stats['icmp'], self.stats['http'],
                 self.stats['tcp'], self.stats['udp'],
                 self.stats['blocked'])

    def _handle_PacketIn(self, event):
        packet = event.parsed
        packet_in = event.ofp

        if not packet.parsed:
            return

        self.mac_to_port[packet.src] = packet_in.in_port

        if packet.dst in self.mac_to_port:
            out_port = self.mac_to_port[packet.dst]
        else:
            out_port = of.OFPP_FLOOD

        # BLOCK CHECK
        ip_pkt = packet.find('ipv4')
        if ip_pkt:
            if (ip_pkt.srcip == BLOCKED_SRC and ip_pkt.dstip == BLOCKED_DST) or \
               (ip_pkt.srcip == BLOCKED_DST and ip_pkt.dstip == BLOCKED_SRC):

                self.stats['blocked'] += 1
                log.info("[BLOCKED] %s -> %s", ip_pkt.srcip, ip_pkt.dstip)
                return

        self.classify(packet, packet_in, out_port)


class TrafficClassifierApp(object):
    def __init__(self):
        core.openflow.addListeners(self)
        log.info("=== Traffic Classifier Started ===")

    def _handle_ConnectionUp(self, event):
        TrafficClassifier(event.connection)


def launch():
    core.registerNew(TrafficClassifierApp)
