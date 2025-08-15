"""
Connection managers, routing, and network security functions
Part 1: SSL, VPN, and DNS management
"""

import os
import subprocess
import time
import re
import shutil
import logging
import random
import json
from pathlib import Path
from typing import Optional, Dict, List
from models import VPNProfile, SSHServer

logger = logging.getLogger(__name__)

# ================== SSL Tunnel Manager ==================

class SSLTunnelManager:
    """Manages SSL tunnel connections (required before VPN)"""
    
    # Known AirVPN servers
    AIRVPN_SERVERS = {
        "Alkurhah": "184.75.221.206",
        "Alpherg": "79.142.69.138", 
        "Xuange": "79.142.69.163",
        "Adhara": "185.104.184.46",
        "Alruba": "37.77.56.245",
        "Beemim": "37.120.155.182",
        "Mebsuta": "194.187.251.158",
        "Wazn": "37.46.117.93",
        "Turais": "185.156.174.158",
        "Fulu": "146.70.163.94",
        "Taurus": "194.99.104.38",
        "Arion": "89.238.150.46",
        "Minchir": "146.70.94.6",
        "Bharani": "146.70.76.38",
        "Felis": "46.183.217.101",
        "Alpheratz": "134.19.179.246",
        "Camelopardalis": "82.102.27.198",
        "Fawaris": "103.231.91.62",
        "Canes": "86.105.9.70",
        "Marsic": "146.70.111.22",
        "Albali": "62.102.148.177",
        "Luyten": "92.119.178.6",
        "Giausar": "193.37.252.102"
    }
    
    def __init__(self):
        self.process = None
        self.current_server = None
        self.local_port = 1413
    
    def get_server_ip_from_name(self, vpn_name: str) -> Optional[str]:
        """Try to get server IP from VPN name"""
        for server_name, server_ip in self.AIRVPN_SERVERS.items():
            if server_name.lower() in vpn_name.lower():
                logger.info(f"Found known AirVPN server {server_name}: {server_ip}")
                return server_ip
        return None
    
    def start_from_vpn(self, vpn_profile: VPNProfile) -> bool:
        """Start SSL tunnel using server from VPN profile"""
        try:
            # Kill existing tunnels
            subprocess.run(['sudo', 'pkill', '-f', 'socat'], stderr=subprocess.DEVNULL)
            time.sleep(1)
            
            # Get the real server IP
            server_ip = vpn_profile.server_ip
            server_port = vpn_profile.port
            
            # If server_ip is localhost, try to find real server
            if not server_ip or server_ip.startswith('127.'):
                real_ip = self.get_server_ip_from_name(vpn_profile.name)
                if real_ip:
                    server_ip = real_ip
                    server_port = 443
                    logger.info(f"Using known AirVPN server: {server_ip}:443")
                else:
                    logger.error(f"Cannot determine real server for {vpn_profile.name}")
                    return False
            
            logger.info(f"Starting SSL tunnel to VPN server: {server_ip}:{server_port}")
            
            # Start socat SSL tunnel
            cmd = [
                'socat', '-d', '-d',
                f'TCP4-LISTEN:{self.local_port},reuseaddr,fork',
                f'OPENSSL:{server_ip}:{server_port},verify=0'
            ]
            
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            
            self.current_server = {
                'ip': server_ip,
                'port': server_port,
                'location': f"{vpn_profile.country}, {vpn_profile.city}"
            }
            
            time.sleep(3)
            logger.info(f"SSL tunnel established: localhost:{self.local_port} → {server_ip}:{server_port}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start SSL tunnel: {e}")
            return False
    
    def stop(self):
        """Stop SSL tunnel"""
        if self.process:
            self.process.terminate()
            self.process = None
        subprocess.run(['sudo', 'pkill', '-f', 'socat'], stderr=subprocess.DEVNULL)
        logger.info("SSL tunnel stopped")

# ================== VPN Manager ==================

class VPNManager:
    """Manages OpenVPN connections through SSL tunnel"""
    
    def __init__(self):
        self.process = None
        self.current_profile = None
    
    def start(self, profile: VPNProfile, use_ssl: bool = True) -> bool:
        """Start OpenVPN connection with proper routing"""
        try:
            # Kill existing VPN
            subprocess.run(['sudo', 'pkill', 'openvpn'], stderr=subprocess.DEVNULL)
            time.sleep(2)
            
            # Create temporary config if using SSL tunnel
            config_path = profile.path
            if use_ssl:
                config_path = self._create_ssl_config(profile)
            
            # Set DNS before starting VPN
            self._setup_dns_protection()
            
            # Start OpenVPN
            cmd = [
                'sudo', 'openvpn',
                '--config', config_path,
                '--daemon',
                '--log-append', '/tmp/openvpn.log',
                '--verb', '3'
            ]
            
            self.process = subprocess.Popen(cmd)
            self.current_profile = profile
            
            logger.info("Waiting for VPN tunnel to establish...")
            time.sleep(10)
            
            # Check if tun0 interface exists
            result = subprocess.run(['ip', 'link', 'show', 'tun0'], 
                                  stdout=subprocess.PIPE, 
                                  stderr=subprocess.DEVNULL,
                                  text=True)
            
            if result.returncode == 0:
                logger.info("VPN interface tun0 detected, configuring routes...")
                self._force_vpn_routing()
                self._apply_ultimate_dns_fix()
                logger.info(f"VPN started with DNS leak protection: {profile.name}")
                return True
            else:
                logger.error("VPN interface tun0 not found - connection may have failed")
                self._check_openvpn_log()
                return False
            
        except Exception as e:
            logger.error(f"Failed to start VPN: {e}")
            return False
    
    def _force_vpn_routing(self):
        """Force all traffic through VPN tunnel"""
        try:
            # Get VPN gateway
            result = subprocess.run(['ip', 'route', 'list', 'dev', 'tun0'], 
                                  capture_output=True, text=True)
            
            vpn_gateway = None
            for line in result.stdout.split('\n'):
                if line and not line.startswith('default'):
                    parts = line.split()
                    if len(parts) >= 1:
                        subnet = parts[0]
                        if '/' in subnet:
                            network = subnet.split('/')[0]
                            octets = network.split('.')
                            octets[-1] = '1'
                            vpn_gateway = '.'.join(octets)
                            break
            
            if not vpn_gateway:
                # Try alternative method
                result = subprocess.run(['ip', 'addr', 'show', 'tun0'], 
                                      capture_output=True, text=True)
                for line in result.stdout.split('\n'):
                    if 'inet ' in line:
                        parts = line.strip().split()
                        if 'peer' in parts:
                            peer_idx = parts.index('peer')
                            if peer_idx + 1 < len(parts):
                                vpn_gateway = parts[peer_idx + 1].split('/')[0]
                                break
            
            if vpn_gateway:
                logger.info(f"VPN gateway detected: {vpn_gateway}")
                
                # Add routes
                subprocess.run(['sudo', 'ip', 'route', 'add', 'default', 
                              'via', vpn_gateway, 'dev', 'tun0', 'metric', '50'],
                              stderr=subprocess.DEVNULL)
                
                subprocess.run(['sudo', 'ip', 'route', 'add', '0.0.0.0/1', 
                              'via', vpn_gateway, 'dev', 'tun0'],
                              stderr=subprocess.DEVNULL)
                subprocess.run(['sudo', 'ip', 'route', 'add', '128.0.0.0/1', 
                              'via', vpn_gateway, 'dev', 'tun0'],
                              stderr=subprocess.DEVNULL)
                
                logger.info("Routes added to force traffic through VPN")
            
        except Exception as e:
            logger.error(f"Failed to force VPN routing: {e}")
    
    def _check_openvpn_log(self):
        """Check OpenVPN log for errors"""
        try:
            if os.path.exists('/tmp/openvpn.log'):
                with open('/tmp/openvpn.log', 'r') as f:
                    lines = f.readlines()[-20:]
                    for line in lines:
                        if 'error' in line.lower() or 'fatal' in line.lower():
                            logger.error(f"OpenVPN error: {line.strip()}")
        except:
            pass
    
    def _setup_dns_protection(self):
        """Setup DNS protection before VPN starts"""
        try:
            subprocess.run(['sudo', 'cp', '/etc/resolv.conf', '/tmp/resolv.conf.backup-vpn'],
                         stderr=subprocess.DEVNULL)
            subprocess.run(['sudo', 'systemd-resolve', '--flush-caches'], stderr=subprocess.DEVNULL)
            subprocess.run(['sudo', 'killall', '-HUP', 'dnsmasq'], stderr=subprocess.DEVNULL)
        except Exception as e:
            logger.error(f"Failed to setup DNS protection: {e}")
    
    def _apply_ultimate_dns_fix(self):
        """Apply the ultimate DNS leak fix automatically when VPN connects"""
        try:
            logger.info("Applying automatic DNS leak protection...")
            
            # Stop systemd-resolved
            subprocess.run(['sudo', 'systemctl', 'stop', 'systemd-resolved'], 
                         stderr=subprocess.DEVNULL)
            subprocess.run(['sudo', 'systemctl', 'disable', 'systemd-resolved'], 
                         stderr=subprocess.DEVNULL)
            
            # Remove symlink and create real resolv.conf
            subprocess.run(['sudo', 'rm', '-f', '/etc/resolv.conf'])
            
            dns_content = """# VPN DNS Only
nameserver 10.4.0.1
nameserver 10.8.0.1
options edns0 trust-ad
"""
            with open('/tmp/resolv.conf.vpn', 'w') as f:
                f.write(dns_content)
            subprocess.run(['sudo', 'cp', '/tmp/resolv.conf.vpn', '/etc/resolv.conf'])
            subprocess.run(['sudo', 'chmod', '644', '/etc/resolv.conf'])
            
            # Configure NetworkManager
            nm_conf = """[main]
dns=none
systemd-resolved=false

[connection]
ipv6.method=ignore
"""
            with open('/tmp/99-dns-fix.conf', 'w') as f:
                f.write(nm_conf)
            subprocess.run(['sudo', 'cp', '/tmp/99-dns-fix.conf', 
                          '/etc/NetworkManager/conf.d/99-dns-fix.conf'])
            
            # Force DNS through VPN with iptables
            subprocess.run(['sudo', 'iptables', '-t', 'nat', '-F'], stderr=subprocess.DEVNULL)
            
            subprocess.run(['sudo', 'iptables', '-t', 'nat', '-A', 'OUTPUT',
                          '-p', 'udp', '--dport', '53',
                          '-j', 'DNAT', '--to-destination', '10.4.0.1:53'])
            subprocess.run(['sudo', 'iptables', '-t', 'nat', '-A', 'OUTPUT',
                          '-p', 'tcp', '--dport', '53',
                          '-j', 'DNAT', '--to-destination', '10.4.0.1:53'])
            
            subprocess.run(['sudo', 'iptables', '-A', 'OUTPUT', '!', '-o', 'tun0',
                          '-p', 'udp', '--dport', '53', '-j', 'DROP'])
            subprocess.run(['sudo', 'iptables', '-A', 'OUTPUT', '!', '-o', 'tun0',
                          '-p', 'tcp', '--dport', '53', '-j', 'DROP'])
            
            subprocess.run(['sudo', 'systemctl', 'restart', 'NetworkManager'])
            time.sleep(3)
            
            logger.info("DNS leak protection applied automatically")
            
        except Exception as e:
            logger.error(f"Failed to apply DNS fix: {e}")
    
    def _restore_dns_and_network(self):
        """Restore DNS and network to Ubuntu defaults when VPN disconnects"""
        try:
            logger.info("Restoring DNS and network to system defaults...")
            
            ts = time.strftime("%Y%m%d-%H%M%S")
            
            if os.path.exists('/etc/resolv.conf'):
                subprocess.run(['sudo', 'cp', '-a', '/etc/resolv.conf', 
                              f'/etc/resolv.conf.bak.{ts}'], stderr=subprocess.DEVNULL)
            
            # Remove NetworkManager override
            if os.path.exists('/etc/NetworkManager/conf.d/99-dns-fix.conf'):
                subprocess.run(['sudo', 'rm', '-f', 
                              '/etc/NetworkManager/conf.d/99-dns-fix.conf'])
            
            # Re-enable systemd-resolved
            subprocess.run(['sudo', 'systemctl', 'enable', 'systemd-resolved'])
            subprocess.run(['sudo', 'systemctl', 'start', 'systemd-resolved'])
            
            # Restore resolv.conf symlink
            subprocess.run(['sudo', 'rm', '-f', '/etc/resolv.conf'])
            subprocess.run(['sudo', 'ln', '-s', '/run/systemd/resolve/stub-resolv.conf', 
                          '/etc/resolv.conf'])
            
            # Flush firewall rules
            subprocess.run(['sudo', 'iptables', '-F'], stderr=subprocess.DEVNULL)
            subprocess.run(['sudo', 'iptables', '-t', 'nat', '-F'], stderr=subprocess.DEVNULL)
            subprocess.run(['sudo', 'iptables', '-t', 'mangle', '-F'], stderr=subprocess.DEVNULL)
            subprocess.run(['sudo', 'iptables', '-X'], stderr=subprocess.DEVNULL)
            
            subprocess.run(['sudo', 'ip6tables', '-F'], stderr=subprocess.DEVNULL)
            subprocess.run(['sudo', 'ip6tables', '-t', 'nat', '-F'], stderr=subprocess.DEVNULL)
            subprocess.run(['sudo', 'ip6tables', '-t', 'mangle', '-F'], stderr=subprocess.DEVNULL)
            subprocess.run(['sudo', 'ip6tables', '-X'], stderr=subprocess.DEVNULL)
            
            subprocess.run(['sudo', 'nft', 'flush', 'ruleset'], stderr=subprocess.DEVNULL)
            
            subprocess.run(['sudo', 'systemctl', 'restart', 'NetworkManager'])
            
            logger.info("DNS and network restored to system defaults")
            
        except Exception as e:
            logger.error(f"Failed to restore DNS/network: {e}")
    
    def _create_ssl_config(self, profile: VPNProfile) -> str:
        """Modify VPN config to use SSL tunnel and force routing"""
        temp_config = f"/tmp/vpn_ssl_{profile.name}.ovpn"
        
        with open(profile.path, 'r') as f:
            content = f.read()
        
        # Replace remote server with local SSL tunnel
        content = re.sub(
            r'remote\s+\S+\s+\d+',
            f'remote 127.0.0.1 1413',
            content
        )
        
        # Remove conflicting route options
        lines_to_skip = ['route-nopull', 'route-noexec', 'redirect-gateway', 'redirect-private']
        filtered_lines = []
        for line in content.split('\n'):
            if not any(skip in line for skip in lines_to_skip):
                filtered_lines.append(line)
        content = '\n'.join(filtered_lines)
        
        # Add routing directives
        routing_config = """

# Force ALL traffic through VPN
redirect-gateway def1
route-metric 1

# DNS Configuration for AirVPN
dhcp-option DNS 10.4.0.1
dhcp-option DNS 10.8.0.1

# Pull routes from server
pull

# Add catch-all routes
route 0.0.0.0 128.0.0.0
route 128.0.0.0 128.0.0.0

# Logging
verb 3
log-append /tmp/openvpn-client.log
"""
        
        content += routing_config
        
        with open(temp_config, 'w') as f:
            f.write(content)
        
        return temp_config
    
    def stop(self):
        """Stop VPN connection and restore DNS/network to defaults"""
        subprocess.run(['sudo', 'pkill', 'openvpn'], stderr=subprocess.DEVNULL)
        self._restore_dns_and_network()
        
        for temp_file in ['/tmp/vpn-up.sh', '/tmp/vpn-down.sh', '/tmp/resolv.conf.vpn']:
            if os.path.exists(temp_file):
                subprocess.run(['sudo', 'rm', temp_file], stderr=subprocess.DEVNULL)
        
        if self.process:
            self.process = None
        
        logger.info("VPN stopped and system restored")
