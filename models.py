"""
Data models, enums, and configuration classes
"""

import base64
import re
import logging
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional, Dict, List

logger = logging.getLogger(__name__)

# ================== Enums ==================

class ConnectionProfile(Enum):
    """Security profiles with different connection chains"""
    VPN_ONLY = "VPN Only (SSL→VPN)"
    TOR_ONLY = "Tor Only"
    VPN_TOR = "VPN + Tor (SSL→VPN→Tor)"
    FULL_SECURE = "Full Chain (SSL→VPN→Tor→SSH)"

# ================== Data Classes ==================

@dataclass
class SSHServer:
    """SSH Server configuration for exit node"""
    ip: str
    port: int = 22
    user: str = "root"
    password: str = ""
    socks_port: int = 8080
    location: str = "Custom SSH"
    
    def to_dict(self):
        return {
            'ip': self.ip,
            'port': self.port,
            'user': self.user,
            'password': base64.b64encode(self.password.encode()).decode() if self.password else "",
            'socks_port': self.socks_port,
            'location': self.location
        }
    
    @classmethod
    def from_dict(cls, data):
        data['password'] = base64.b64decode(data['password']).decode() if data.get('password') else ""
        return cls(**data)

@dataclass
class LayerInfo:
    """Information about each connection layer"""
    name: str
    enabled: bool = False
    status: str = "Inactive"
    ip_address: str = "—"
    port: int = 0
    location: str = "—"
    latency: str = "—"
    protocol: str = "—"
    color: str = "#444444"  # Dark gray for inactive
    bytes_sent: int = 0
    bytes_recv: int = 0
    interface: str = ""  # Network interface to monitor
    
    def activate(self):
        self.enabled = True
        self.status = "Connecting..."
        self.color = "#FFA500"  # Orange for connecting
    
    def connected(self, ip: str, port: int, location: str = "Unknown", interface: str = ""):
        self.status = "Connected"
        self.ip_address = ip
        self.port = port
        self.location = location
        self.color = "#00FF00"  # Green for connected
        self.interface = interface
    
    def disconnect(self):
        self.enabled = False
        self.status = "Inactive"
        self.ip_address = "—"
        self.port = 0
        self.location = "—"
        self.color = "#444444"  # Dark gray
        self.bytes_sent = 0
        self.bytes_recv = 0
        self.interface = ""
    
    def format_bytes(self, bytes_val: int) -> str:
        """Format bytes to human readable format"""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if bytes_val < 1024.0:
                return f"{bytes_val:.1f} {unit}"
            bytes_val /= 1024.0
        return f"{bytes_val:.1f} TB"

@dataclass
class VPNProfile:
    """VPN configuration profile"""
    name: str
    path: str
    country: str = "Unknown"
    city: str = "Unknown"
    server_ip: str = ""
    port: int = 1194
    protocol: str = "UDP"
    
    @classmethod
    def from_ovpn(cls, filepath: str):
        """Parse OVPN file"""
        name = Path(filepath).stem
        profile = cls(name=name, path=filepath)
        
        try:
            with open(filepath, 'r') as f:
                content = f.read()
                
                # Look for ALL remote entries
                all_remotes = []
                for line in content.split('\n'):
                    if 'remote' in line.lower():
                        match = re.search(r'remote\s+([^\s#]+)\s+(\d+)', line)
                        if match:
                            ip = match.group(1)
                            port = match.group(2)
                            all_remotes.append((ip, port, line))
                            logger.info(f"Found remote: {ip}:{port}")
                
                # Find first non-localhost remote
                real_server = None
                for ip, port, line in all_remotes:
                    if not ip.startswith('127.'):
                        real_server = (ip, port)
                        break
                
                # If all remotes are localhost, use the first one
                if not real_server and all_remotes:
                    real_server = (all_remotes[0][0], all_remotes[0][1])
                    
                    # Try to extract real server from filename
                    ip_pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'
                    ip_match = re.search(ip_pattern, name)
                    if ip_match:
                        profile.server_ip = ip_match.group(1)
                    else:
                        # Look for server patterns in filename
                        server_patterns = [
                            r'([a-zA-Z0-9\-]+)_SSL-(\d+)',
                            r'([a-zA-Z0-9\-]+)_UDP-(\d+)',
                            r'([a-zA-Z0-9\-]+)_TCP-(\d+)',
                        ]
                        for pattern in server_patterns:
                            match = re.search(pattern, name)
                            if match:
                                profile.server_ip = match.group(1)
                                break
                
                if real_server:
                    profile.server_ip = real_server[0]
                    profile.port = int(real_server[1])
                
                # Extract protocol
                if 'proto tcp' in content.lower():
                    profile.protocol = "TCP"
                elif 'proto udp' in content.lower():
                    profile.protocol = "UDP"
                
                # Parse location from filename
                patterns = [
                    r'_([A-Z]{2})-([^_]+)_',
                    r'([A-Z]{2})-([^_\s]+)',
                ]
                
                for pattern in patterns:
                    location = re.search(pattern, name)
                    if location:
                        profile.country = location.group(1).upper()
                        profile.city = location.group(2).replace('-', ' ').title()
                        break
                    
        except Exception as e:
            logger.error(f"Error parsing OVPN file {filepath}: {e}")
        
        return profile
