"""
Connection managers, routing, and network security functions
Part 2: Tor, SSH, Kill Switch, and Network Monitoring
"""

import os
import subprocess
import time
import shutil
import logging
import random
import json
import requests
import psutil
from pathlib import Path
from typing import Optional, Dict, List, Tuple
from models import SSHServer

# Try to import stem for Tor circuit info
try:
    from stem.control import Controller
    STEM_AVAILABLE = True
except ImportError:
    STEM_AVAILABLE = False
    logging.warning("Stem library not installed. Tor circuit details will not be available.")

logger = logging.getLogger(__name__)

# ================== Tor Manager ==================

class TorManager:
    """Manages Tor service and routing"""
    
    def __init__(self):
        self.running = False
        self.circuit_info = None
        self._configure_tor_control()
    
    def _configure_tor_control(self):
        """Configure Tor control port for circuit information"""
        try:
            # Check if torrc needs configuration
            torrc_path = '/etc/tor/torrc'
            if os.path.exists(torrc_path):
                with open(torrc_path, 'r') as f:
                    content = f.read()
                
                # Check if ControlPort is already configured
                if 'ControlPort 9051' not in content:
                    logger.info("Configuring Tor control port...")
                    # Add control port configuration
                    config_lines = "\n# Added by Privacy Suite for circuit info\nControlPort 9051\nCookieAuthentication 1\nCookieAuthFileGroupReadable 1\n"
                    
                    # Write configuration
                    subprocess.run(['sudo', 'bash', '-c', f'echo "{config_lines}" >> {torrc_path}'], 
                                 check=True)
                    
                    # Restart Tor to apply changes
                    subprocess.run(['sudo', 'systemctl', 'restart', 'tor'], check=True)
                    time.sleep(3)
                    logger.info("Tor control port configured successfully")
        except Exception as e:
            logger.warning(f"Could not configure Tor control port: {e}")
    
    def get_circuit_info(self) -> Optional[Dict]:
        """Get current Tor circuit information (Guard, Middle, Exit)"""
        if not STEM_AVAILABLE:
            return None
        
        try:
            # Use exact same logic as working test script
            controller = None
            
            # Method 1: Cookie authentication (default)
            try:
                controller = Controller.from_port(port=9051)
                controller.authenticate()
            except Exception as e1:
                # Method 2: No authentication
                try:
                    controller = Controller.from_port(port=9051)
                    controller.authenticate("")
                except Exception as e2:
                    # Method 3: Password authentication
                    try:
                        controller = Controller.from_port(port=9051)
                        controller.authenticate(password="")
                    except Exception as e3:
                        logger.debug(f"Could not authenticate: {e1}")
                        return None
            
            if not controller:
                return None
            
            # Get circuits - exact same as test script
            circuits = list(controller.get_circuits())
            
            for circ in circuits:
                if circ.status != 'BUILT':
                    continue
                
                circuit_info = {
                    'id': circ.id,
                    'guard': None,
                    'middle': None,
                    'exit': None
                }
                
                # Get the path info
                for i, entry in enumerate(circ.path):
                    if i >= 3:  # Only first 3 hops
                        break
                    
                    fingerprint, nickname = entry
                    
                    try:
                        desc = controller.get_network_status(fingerprint)
                        if desc:
                            hop_info = {
                                'ip': desc.address,
                                'nickname': nickname,
                                'port': desc.or_port
                            }
                            
                            if i == 0:
                                circuit_info['guard'] = hop_info
                            elif i == 1:
                                circuit_info['middle'] = hop_info
                            elif i == 2:
                                circuit_info['exit'] = hop_info
                    except Exception as e:
                        logger.debug(f"Could not get info for {nickname}: {e}")
                
                # Return first GENERAL purpose circuit
                if circ.purpose == "GENERAL":
                    controller.close()
                    return circuit_info
            
            controller.close()
            return None
                
        except Exception as e:
            logger.debug(f"Could not get Tor circuit info: {e}")
            return None
    
    def start(self) -> bool:
        """Start Tor and configure routing"""
        try:
            # Start Tor service
            subprocess.run(['sudo', 'systemctl', 'start', 'tor'], check=True)
            time.sleep(5)
            
            # Get Tor UID
            result = subprocess.run(['id', '-u', 'debian-tor'], capture_output=True, text=True)
            tor_uid = result.stdout.strip()
            
            # Clear existing DNS rules
            subprocess.run(['sudo', 'iptables', '-t', 'nat', '-D', 'OUTPUT', 
                          '-p', 'udp', '--dport', '53', '-j', 'DNAT', 
                          '--to-destination', '10.4.0.1:53'], stderr=subprocess.DEVNULL)
            subprocess.run(['sudo', 'iptables', '-t', 'nat', '-D', 'OUTPUT', 
                          '-p', 'tcp', '--dport', '53', '-j', 'DNAT', 
                          '--to-destination', '10.4.0.1:53'], stderr=subprocess.DEVNULL)
            
            # Configure iptables for Tor
            commands = [
                f'sudo iptables -t nat -A OUTPUT -m owner --uid-owner {tor_uid} -j RETURN',
                'sudo iptables -t nat -A OUTPUT -p udp --dport 53 -j REDIRECT --to-ports 5353',
                'sudo iptables -t nat -A OUTPUT -p tcp --dport 53 -j REDIRECT --to-ports 5353',
                'sudo iptables -t nat -A OUTPUT -p tcp -j REDIRECT --to-ports 9040',
            ]
            
            for cmd in commands:
                subprocess.run(cmd.split(), check=True)
            
            # Update DNS configuration
            dns_content = """# Tor DNS Only
nameserver 127.0.0.1
options edns0
"""
            with open('/tmp/resolv.conf.tor', 'w') as f:
                f.write(dns_content)
            subprocess.run(['sudo', 'cp', '/tmp/resolv.conf.tor', '/etc/resolv.conf'])
            
            self.running = True
            
            # Try to get initial circuit info
            time.sleep(2)
            self.circuit_info = self.get_circuit_info()
            
            logger.info("Tor started and configured with DNS protection")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start Tor: {e}")
            return False
    
    def stop(self):
        """Stop Tor service and restore network"""
        try:
            # Stop Tor service
            subprocess.run(['sudo', 'systemctl', 'stop', 'tor'], stderr=subprocess.DEVNULL)
            
            # CRITICAL: Properly restore iptables to allow normal traffic
            logger.info("Restoring network after Tor...")
            
            # Remove Tor-specific NAT rules
            tor_rules = [
                ['sudo', 'iptables', '-t', 'nat', '-F', 'OUTPUT'],
                ['sudo', 'iptables', '-t', 'nat', '-F', 'PREROUTING'],
                ['sudo', 'iptables', '-t', 'nat', '-F', 'POSTROUTING'],
            ]
            
            for rule in tor_rules:
                subprocess.run(rule, stderr=subprocess.DEVNULL)
            
            # Restore default policies
            subprocess.run(['sudo', 'iptables', '-P', 'INPUT', 'ACCEPT'])
            subprocess.run(['sudo', 'iptables', '-P', 'OUTPUT', 'ACCEPT'])
            subprocess.run(['sudo', 'iptables', '-P', 'FORWARD', 'ACCEPT'])
            
            # Clear filter table rules
            subprocess.run(['sudo', 'iptables', '-F'])
            subprocess.run(['sudo', 'iptables', '-X'])
            
            # Restore DNS to system default
            if os.path.exists('/etc/resolv.conf.backup-vpn'):
                subprocess.run(['sudo', 'cp', '/etc/resolv.conf.backup-vpn', '/etc/resolv.conf'])
            else:
                # Restore default DNS
                default_dns = """# Default DNS
nameserver 127.0.0.53
options edns0 trust-ad
"""
                with open('/tmp/resolv.conf.default', 'w') as f:
                    f.write(default_dns)
                subprocess.run(['sudo', 'cp', '/tmp/resolv.conf.default', '/etc/resolv.conf'])
            
            # Restart network manager to ensure connectivity
            subprocess.run(['sudo', 'systemctl', 'restart', 'NetworkManager'], stderr=subprocess.DEVNULL)
            
            self.running = False
            self.circuit_info = None
            logger.info("Tor stopped and network restored")
        except Exception as e:
            logger.error(f"Error stopping Tor: {e}")
            self.running = False
            self.circuit_info = None

# ================== SSH Manager ==================

class SSHManager:
    """Manages SSH SOCKS proxy"""
    
    def __init__(self):
        self.process = None
        self.custom_servers = []
        self.current_server = None
        self.load_servers()
    
    def load_servers(self):
        """Load saved SSH servers"""
        try:
            config_file = Path.home() / ".privacy_suite_ssh_servers.json"
            if config_file.exists():
                with open(config_file, 'r') as f:
                    data = json.load(f)
                    self.custom_servers = [SSHServer.from_dict(item) for item in data]
        except Exception as e:
            logger.error(f"Failed to load SSH servers: {e}")
    
    def save_servers(self):
        """Save SSH servers"""
        try:
            config_file = Path.home() / ".privacy_suite_ssh_servers.json"
            data = [server.to_dict() for server in self.custom_servers]
            with open(config_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save SSH servers: {e}")
    
    def add_server(self, server: SSHServer):
        """Add a custom SSH server"""
        self.custom_servers.append(server)
        self.save_servers()
        self._configure_ssh_key(server)
    
    def _configure_ssh_key(self, server: SSHServer):
        """Configure SSH for passwordless access"""
        try:
            ssh_dir = Path.home() / ".ssh"
            ssh_dir.mkdir(mode=0o700, exist_ok=True)
            
            known_hosts = ssh_dir / "known_hosts"
            subprocess.run([
                'ssh-keyscan', '-p', str(server.port), '-H', server.ip
            ], stdout=open(known_hosts, 'a'), stderr=subprocess.DEVNULL)
            
            if server.password and not shutil.which('sshpass'):
                subprocess.run(['sudo', 'apt', 'install', '-y', 'sshpass'], 
                             stderr=subprocess.DEVNULL)
            
            logger.info(f"Configured SSH access for {server.ip}")
            
        except Exception as e:
            logger.error(f"Failed to configure SSH: {e}")
    
    def start(self, server: Optional[SSHServer] = None) -> bool:
        """Start SSH SOCKS tunnel"""
        try:
            subprocess.run(['pkill', '-f', 'ssh.*-D'], stderr=subprocess.DEVNULL)
            time.sleep(1)
            
            if not server and self.custom_servers:
                server = random.choice(self.custom_servers)
            
            if not server:
                server = SSHServer(
                    ip="185.216.68.99",
                    port=22,
                    user="root",
                    socks_port=8080
                )
            
            self.current_server = server
            
            if server.password:
                cmd = [
                    'sshpass', '-p', server.password,
                    'ssh', '-D', str(server.socks_port),
                    '-f', '-C', '-q', '-N',
                    '-o', 'StrictHostKeyChecking=no',
                    '-o', 'UserKnownHostsFile=/dev/null',
                    '-p', str(server.port),
                    f'{server.user}@{server.ip}'
                ]
            else:
                cmd = [
                    'ssh', '-D', str(server.socks_port),
                    '-f', '-C', '-q', '-N',
                    '-o', 'StrictHostKeyChecking=no',
                    '-p', str(server.port),
                    f'{server.user}@{server.ip}'
                ]
            
            self.process = subprocess.Popen(cmd)
            logger.info(f"SSH SOCKS proxy started on port {server.socks_port} via {server.ip}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start SSH tunnel: {e}")
            return False
    
    def stop(self):
        """Stop SSH tunnel"""
        subprocess.run(['pkill', '-f', 'ssh.*-D'], stderr=subprocess.DEVNULL)
        if self.process:
            self.process = None
        logger.info("SSH tunnel stopped")

# ================== Kill Switch ==================

class KillSwitch:
    """Manages kill switch to prevent IP/DNS leaks"""
    
    def __init__(self):
        self.enabled = False
        self.original_rules = None
    
    def enable(self, allow_lan: bool = False, vpn_server_ip: str = None) -> bool:
        """Enable kill switch - block all non-VPN traffic"""
        try:
            # Backup current rules
            self.original_rules = subprocess.check_output(['sudo', 'iptables-save']).decode()
            
            # Clear existing rules
            subprocess.run(['sudo', 'iptables', '-F'], check=True)
            subprocess.run(['sudo', 'iptables', '-t', 'nat', '-F'], check=True)
            
            # Set default policies to DROP
            subprocess.run(['sudo', 'iptables', '-P', 'INPUT', 'DROP'], check=True)
            subprocess.run(['sudo', 'iptables', '-P', 'FORWARD', 'DROP'], check=True)
            subprocess.run(['sudo', 'iptables', '-P', 'OUTPUT', 'DROP'], check=True)
            
            # Allow loopback
            subprocess.run(['sudo', 'iptables', '-A', 'INPUT', '-i', 'lo', '-j', 'ACCEPT'], check=True)
            subprocess.run(['sudo', 'iptables', '-A', 'OUTPUT', '-o', 'lo', '-j', 'ACCEPT'], check=True)
            
            # Allow VPN server connection
            if vpn_server_ip and not vpn_server_ip.startswith('127.'):
                subprocess.run(['sudo', 'iptables', '-A', 'OUTPUT', '-d', vpn_server_ip, 
                              '-j', 'ACCEPT'], check=True)
                logger.info(f"Allowing connection to VPN server: {vpn_server_ip}")
            
            # Allow localhost SSL tunnel
            subprocess.run(['sudo', 'iptables', '-A', 'OUTPUT', '-d', '127.0.0.1', 
                          '-p', 'tcp', '--dport', '1413', '-j', 'ACCEPT'], check=True)
            
            # Allow established connections
            subprocess.run(['sudo', 'iptables', '-A', 'INPUT', '-m', 'state', 
                          '--state', 'ESTABLISHED,RELATED', '-j', 'ACCEPT'], check=True)
            subprocess.run(['sudo', 'iptables', '-A', 'OUTPUT', '-m', 'state',
                          '--state', 'ESTABLISHED,RELATED', '-j', 'ACCEPT'], check=True)
            
            # Allow VPN interfaces
            for iface in ['tun0', 'tun1', 'tun+', 'tap0', 'tap1']:
                subprocess.run(['sudo', 'iptables', '-A', 'INPUT', '-i', iface, '-j', 'ACCEPT'], 
                             stderr=subprocess.DEVNULL)
                subprocess.run(['sudo', 'iptables', '-A', 'OUTPUT', '-o', iface, '-j', 'ACCEPT'],
                             stderr=subprocess.DEVNULL)
                subprocess.run(['sudo', 'iptables', '-A', 'FORWARD', '-i', iface, '-j', 'ACCEPT'],
                             stderr=subprocess.DEVNULL)
            
            # Allow LAN if requested
            if allow_lan:
                for subnet in ['192.168.0.0/16', '10.0.0.0/8', '172.16.0.0/12']:
                    subprocess.run(['sudo', 'iptables', '-A', 'OUTPUT', '-d', subnet, '-j', 'ACCEPT'],
                                 check=True)
                    subprocess.run(['sudo', 'iptables', '-A', 'INPUT', '-s', subnet, '-j', 'ACCEPT'],
                                 check=True)
            
            # Block IPv6
            subprocess.run(['sudo', 'sysctl', '-w', 'net.ipv6.conf.all.disable_ipv6=1'], 
                         stderr=subprocess.DEVNULL)
            subprocess.run(['sudo', 'sysctl', '-w', 'net.ipv6.conf.default.disable_ipv6=1'], 
                         stderr=subprocess.DEVNULL)
            
            self.enabled = True
            logger.info("Kill switch enabled - all non-VPN traffic blocked")
            return True
            
        except Exception as e:
            logger.error(f"Failed to enable kill switch: {e}")
            return False
    
    def disable(self):
        """Disable kill switch"""
        try:
            if self.original_rules:
                process = subprocess.Popen(['sudo', 'iptables-restore'], 
                                         stdin=subprocess.PIPE)
                process.communicate(input=self.original_rules.encode())
            else:
                subprocess.run(['sudo', 'iptables', '-P', 'INPUT', 'ACCEPT'])
                subprocess.run(['sudo', 'iptables', '-P', 'FORWARD', 'ACCEPT'])
                subprocess.run(['sudo', 'iptables', '-P', 'OUTPUT', 'ACCEPT'])
                subprocess.run(['sudo', 'iptables', '-F'])
            
            # Re-enable IPv6
            subprocess.run(['sudo', 'sysctl', '-w', 'net.ipv6.conf.all.disable_ipv6=0'], 
                         stderr=subprocess.DEVNULL)
            subprocess.run(['sudo', 'sysctl', '-w', 'net.ipv6.conf.default.disable_ipv6=0'], 
                         stderr=subprocess.DEVNULL)
            
            self.enabled = False
            logger.info("Kill switch disabled")
            
        except Exception as e:
            logger.error(f"Failed to disable kill switch: {e}")

# ================== Network Monitor ==================

class NetworkMonitor:
    """Monitor network status and detect leaks"""
    
    def __init__(self):
        self.original_ip = None
        self.current_ip = None
        self.leak_warned = False
    
    def get_public_ip(self) -> Optional[str]:
        """Get current public IP with timeout"""
        services = [
            'https://api.ipify.org',
            'https://icanhazip.com',
            'https://ident.me'
        ]
        
        for service in services:
            try:
                response = requests.get(service, timeout=3)
                if response.status_code == 200:
                    return response.text.strip()
            except:
                continue
        return None
    
    def get_location(self, ip: str) -> Dict[str, str]:
        """Get location for IP"""
        try:
            response = requests.get(f'https://ipinfo.io/{ip}/json', timeout=5)
            data = response.json()
            return {
                'ip': ip,
                'country': data.get('country', 'Unknown'),
                'city': data.get('city', 'Unknown'),
                'org': data.get('org', 'Unknown')
            }
        except:
            return {'ip': ip, 'country': 'Unknown', 'city': 'Unknown', 'org': 'Unknown'}
    
    def check_dns_leak(self) -> List[str]:
        """Check for DNS leaks"""
        dns_servers = []
        try:
            with open('/etc/resolv.conf', 'r') as f:
                for line in f:
                    if line.startswith('nameserver'):
                        dns = line.split()[1]
                        dns_servers.append(dns)
                        
                        # Check for potential leaks
                        if not any(dns.startswith(prefix) for prefix in 
                                 ['10.', '127.', '192.168.', '172.']):
                            if dns not in ['1.1.1.1', '9.9.9.9', '8.8.8.8', '8.8.4.4']:
                                logger.warning(f"Potential DNS leak detected: {dns}")
        except:
            pass
        return dns_servers

# ================== Traffic Monitor ==================

class TrafficMonitor:
    """Monitor network traffic for each layer"""
    
    def __init__(self):
        self.traffic_stats = {}
    
    def update_layer_traffic(self, layers: Dict):
        """Update traffic statistics for each layer"""
        try:
            net_stats = psutil.net_io_counters(pernic=True)
            
            # Monitor SSL tunnel (socat process)
            if layers['ssl'].status == "Connected":
                self._monitor_process_traffic('socat', layers['ssl'], 1413)
            
            # Monitor VPN (tun0 interface)
            if layers['vpn'].status == "Connected" and 'tun0' in net_stats:
                self._monitor_interface_traffic('tun0', layers['vpn'], net_stats)
            
            # Monitor Tor
            if layers['tor'].status == "Connected":
                self._monitor_tor_traffic(layers['tor'])
            
            # Monitor SSH
            if layers['ssh'].status == "Connected":
                self._monitor_ssh_traffic(layers['ssh'])
                
        except Exception as e:
            logger.debug(f"Error updating traffic stats: {e}")
    
    def _monitor_process_traffic(self, process_name: str, layer, port: int = None):
        """Monitor traffic for a specific process"""
        try:
            for proc in psutil.process_iter(['pid', 'name']):
                if process_name in proc.info['name']:
                    if port:
                        connections = proc.connections()
                        for conn in connections:
                            if hasattr(conn, 'laddr') and conn.laddr.port == port:
                                io = proc.io_counters()
                                layer.bytes_sent = io.write_bytes
                                layer.bytes_recv = io.read_bytes
                                break
                    else:
                        io = proc.io_counters()
                        layer.bytes_sent = io.write_bytes
                        layer.bytes_recv = io.read_bytes
                    break
        except:
            pass
    
    def _monitor_interface_traffic(self, interface: str, layer, net_stats):
        """Monitor traffic on a network interface"""
        stats = net_stats[interface]
        if interface not in self.traffic_stats:
            self.traffic_stats[interface] = {'sent': stats.bytes_sent, 'recv': stats.bytes_recv}
        
        delta_sent = stats.bytes_sent - self.traffic_stats[interface]['sent']
        delta_recv = stats.bytes_recv - self.traffic_stats[interface]['recv']
        
        layer.bytes_sent += delta_sent if delta_sent > 0 else 0
        layer.bytes_recv += delta_recv if delta_recv > 0 else 0
        
        self.traffic_stats[interface] = {'sent': stats.bytes_sent, 'recv': stats.bytes_recv}
    
    def _monitor_tor_traffic(self, layer):
        """Monitor Tor traffic"""
        try:
            for proc in psutil.process_iter(['pid', 'name', 'username']):
                if proc.info['name'] == 'tor' and proc.info.get('username') == 'debian-tor':
                    io = proc.io_counters()
                    if 'tor' not in self.traffic_stats:
                        self.traffic_stats['tor'] = {'sent': io.write_bytes, 'recv': io.read_bytes}
                    
                    delta_sent = io.write_bytes - self.traffic_stats['tor']['sent']
                    delta_recv = io.read_bytes - self.traffic_stats['tor']['recv']
                    
                    layer.bytes_sent += delta_sent if delta_sent > 0 else 0
                    layer.bytes_recv += delta_recv if delta_recv > 0 else 0
                    
                    self.traffic_stats['tor'] = {'sent': io.write_bytes, 'recv': io.read_bytes}
                    break
        except:
            pass
    
    def _monitor_ssh_traffic(self, layer):
        """Monitor SSH SOCKS proxy traffic"""
        try:
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                if proc.info['name'] == 'ssh' and proc.info['cmdline']:
                    if any('-D' in arg for arg in proc.info['cmdline']):
                        io = proc.io_counters()
                        if 'ssh' not in self.traffic_stats:
                            self.traffic_stats['ssh'] = {'sent': io.write_bytes, 'recv': io.read_bytes}
                        
                        delta_sent = io.write_bytes - self.traffic_stats['ssh']['sent']
                        delta_recv = io.read_bytes - self.traffic_stats['ssh']['recv']
                        
                        layer.bytes_sent += delta_sent if delta_sent > 0 else 0
                        layer.bytes_recv += delta_recv if delta_recv > 0 else 0
                        
                        self.traffic_stats['ssh'] = {'sent': io.write_bytes, 'recv': io.read_bytes}
                        break
        except:
            pass

# Export all managers
__all__ = [
    'SSLTunnelManager',
    'VPNManager', 
    'TorManager',
    'SSHManager',
    'KillSwitch',
    'NetworkMonitor',
    'TrafficMonitor'
]
