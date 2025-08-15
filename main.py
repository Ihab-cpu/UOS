#!/usr/bin/env python3
"""
Ultimate Privacy Suite - Main Entry Point
This file handles application initialization and dependency checking
"""

import os
import sys
import shutil
import logging
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/tmp/privacy_suite.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def check_dependencies():
    """Check for required system tools"""
    required_tools = ['socat', 'openvpn', 'tor', 'ssh', 'iptables']
    missing = []
    
    for tool in required_tools:
        if not shutil.which(tool):
            missing.append(tool)
    
    # Check for sshpass (optional but recommended)
    if not shutil.which('sshpass'):
        print("Note: 'sshpass' not found. Install it for password-based SSH: sudo apt install sshpass")
    
    if missing:
        print(f"Missing required tools: {', '.join(missing)}")
        print("Install with: sudo apt install socat openvpn tor openssh-client iptables")
        sys.exit(1)
    
    # Check for Python packages
    try:
        import psutil
        import requests
        import netifaces
        from PIL import Image
    except ImportError as e:
        print(f"Please install required packages: pip install psutil requests netifaces pillow")
        sys.exit(1)
    
    # Check for stem (optional but recommended for Tor circuit info)
    try:
        import stem
    except ImportError:
        print("Note: 'stem' library not found. Install it for Tor circuit details: pip install stem")
        print("Also configure Tor control port: sudo nano /etc/tor/torrc")
        print("Add: ControlPort 9051 and CookieAuthentication 1")

def main():
    """Main entry point"""
    # Check dependencies first
    check_dependencies()
    
    # Check for root privileges
    if os.geteuid() != 0:
        print("WARNING: This application requires root privileges.")
        print("Please run with sudo for full functionality.")
    
    # Import and run GUI
    try:
        from gui import UltimatePrivacySuite
        app = UltimatePrivacySuite()
        app.run()
    except Exception as e:
        logger.error(f"Failed to start application: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
