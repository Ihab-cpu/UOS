#!/usr/bin/env python3
"""
Test script to verify Tor circuit information is working
Run after setting up Tor control port
"""

import sys
import os

try:
    from stem.control import Controller
except ImportError:
    print("Error: stem library not installed")
    print("Install with: pip3 install stem")
    sys.exit(1)

def test_tor_circuit():
    """Test Tor circuit information retrieval"""
    print("="*50)
    print("Testing Tor Circuit Information")
    print("="*50)
    
    # Check if we need sudo
    if os.geteuid() != 0:
        print("⚠️  Not running as root. If authentication fails, try: sudo python3 test_tor_circuit.py")
    
    try:
        # Try to connect with multiple methods
        controller = None
        auth_method = None
        
        # Method 1: Cookie authentication (default)
        try:
            controller = Controller.from_port(port=9051)
            controller.authenticate()
            auth_method = "cookie"
            print("✓ Connected to Tor control port (cookie auth)")
        except Exception as e1:
            # Method 2: No authentication
            try:
                controller = Controller.from_port(port=9051)
                controller.authenticate("")
                auth_method = "none"
                print("✓ Connected to Tor control port (no auth)")
            except Exception as e2:
                # Method 3: Password authentication
                try:
                    controller = Controller.from_port(port=9051)
                    controller.authenticate(password="")
                    auth_method = "password"
                    print("✓ Connected to Tor control port (password auth)")
                except Exception as e3:
                    print(f"✗ Authentication failed with all methods")
                    print(f"   Cookie auth error: {e1}")
                    raise e1
        
        if not controller:
            raise Exception("Could not establish controller connection")
        
        print(f"✓ Authentication successful (method: {auth_method})")
        
        # Get circuits
        circuits = list(controller.get_circuits())
        print(f"\nFound {len(circuits)} circuit(s)")
        
        # Display each circuit
        for circ in circuits:
            if circ.status != 'BUILT':
                print(f"\nCircuit {circ.id}: {circ.status} (skipping)")
                continue
            
            print(f"\n{'='*30}")
            print(f"Circuit ID: {circ.id}")
            print(f"Status: {circ.status}")
            print(f"Purpose: {circ.purpose}")
            print("-"*30)
            
            # Display the path (3-hop circuit)
            for i, entry in enumerate(circ.path):
                if i >= 3:  # Only show first 3 hops
                    break
                
                fingerprint, nickname = entry
                
                # Get detailed info about the relay
                try:
                    desc = controller.get_network_status(fingerprint)
                    if desc:
                        role = ["Guard", "Middle", "Exit"][i]
                        print(f"{role:6} → {desc.address:15} | {nickname:20} | Port: {desc.or_port}")
                        
                        # Try to get location info
                        try:
                            relay_info = controller.get_info(f"ip-to-country/{desc.address}")
                            if relay_info:
                                print(f"         Country: {relay_info}")
                        except:
                            pass
                except Exception as e:
                    print(f"Could not get info for {nickname}: {e}")
            
            print("="*30)
            
            # Usually we only need the first built circuit
            if circ.purpose == "GENERAL":
                print("\n✓ This is your main circuit for browsing")
                break
        
        # Additional Tor status info
        print("\n" + "="*50)
        print("Tor Status Information")
        print("="*50)
        
        try:
            # Get Tor version
            version = controller.get_version()
            print(f"Tor Version: {version}")
            
            # Get bandwidth
            bw = controller.get_info("traffic/read")
            if bw:
                print(f"Bytes Read: {bw}")
            
            bw = controller.get_info("traffic/written")
            if bw:
                print(f"Bytes Written: {bw}")
                
        except Exception as e:
            print(f"Could not get additional info: {e}")
        
        controller.close()
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        print("\nTroubleshooting:")
        print("1. Make sure Tor is running: sudo systemctl status tor")
        print("2. Check control port: sudo netstat -tlnp | grep 9051")
        print("3. Fix permissions: sudo ./fix_tor_permissions.sh")
        print("4. Try running with sudo: sudo python3 test_tor_circuit.py")
        print("\nPermission fix commands:")
        print("  sudo chmod 644 /run/tor/control.authcookie")
        print("  sudo usermod -a -G debian-tor $USER")
        print("  Then logout and login again")
        return False
    
    return True

if __name__ == "__main__":
    print("\nTor Circuit Information Test")
    print("This will display your current Tor circuit (Guard → Middle → Exit)\n")
    
    if test_tor_circuit():
        print("\n✓ Test completed successfully!")
        print("Tor circuit information is working and will be displayed in Privacy Suite")
    else:
        print("\n✗ Test failed. Please fix the issues above.")
        sys.exit(1)
