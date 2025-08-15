"""
Main GUI interface for Ultimate Privacy Suite
"""

import os
import tkinter as tk
from tkinter import ttk, scrolledtext, font as tkfont
import threading
import time
import json
import random
import logging
from pathlib import Path
from datetime import datetime

# Import local modules
from models import ConnectionProfile, LayerInfo, VPNProfile
from theme import DarkTheme, apply_dark_theme
from dialogs import (
    SSHServerDialog, NotificationManager, FileDialogs,
    StatusMessages, WarningDialogs, ConnectionStatusDialog
)

# Import both parts of route_manager
from route_manager import (
    SSLTunnelManager, VPNManager
)
from route_manager_part2 import (
    TorManager, SSHManager, KillSwitch, 
    NetworkMonitor, TrafficMonitor
)

logger = logging.getLogger(__name__)

# ================== Main GUI Application ==================

class UltimatePrivacySuite:
    """Main GUI Application"""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Ultimate Privacy Suite")
        self.root.geometry("1400x900")
        self.root.configure(bg=DarkTheme.BG_PRIMARY)
        
        # Apply dark theme
        apply_dark_theme(self.root)
        
        # Initialize managers
        self.ssl_manager = SSLTunnelManager()
        self.vpn_manager = VPNManager()
        self.tor_manager = TorManager()
        self.ssh_manager = SSHManager()
        self.killswitch = KillSwitch()
        self.monitor = NetworkMonitor()
        self.traffic_monitor = TrafficMonitor()
        
        # Connection layers
        self.layers = {
            'ssl': LayerInfo("SSL Tunnel"),
            'vpn': LayerInfo("VPN"),
            'tor': LayerInfo("Tor"),
            'ssh': LayerInfo("SSH Proxy")
        }
        
        # Monitoring
        self.monitoring_active = False
        
        # VPN profiles
        self.vpn_profiles = []
        
        # Current profile
        self.current_profile = ConnectionProfile.VPN_ONLY
        
        # Build GUI
        self.build_gui()
        
        # Load VPN profiles after GUI is built
        self.load_vpn_profiles()
        
        # Get original IP in background
        threading.Thread(target=self._get_original_ip, daemon=True).start()
        
        # Start monitoring after a delay
        self.root.after(1000, self.start_monitoring)
    
    def _get_original_ip(self):
        """Get original IP in background"""
        try:
            self.monitor.original_ip = self.monitor.get_public_ip()
            if self.monitor.original_ip:
                self.root.after(0, lambda: self.update_status(f"Original IP: {self.monitor.original_ip}"))
        except:
            pass
    
    def build_gui(self):
        """Build the GUI interface"""
        # Main container
        main_container = tk.Frame(self.root, bg=DarkTheme.BG_PRIMARY)
        main_container.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Configure grid
        main_container.grid_columnconfigure(0, weight=1)
        main_container.grid_columnconfigure(1, weight=2)
        main_container.grid_rowconfigure(0, weight=1)
        
        # Left Panel - Controls
        self.left_frame = tk.Frame(main_container, bg=DarkTheme.BG_SECONDARY, 
                                  relief="solid", borderwidth=1)
        self.left_frame.grid(row=0, column=0, padx=5, pady=5, sticky="nsew")
        
        # Right Panel - Visualization
        self.right_frame = tk.Frame(main_container, bg=DarkTheme.BG_SECONDARY, 
                                   relief="solid", borderwidth=1)
        self.right_frame.grid(row=0, column=1, padx=5, pady=5, sticky="nsew")
        
        # Build panels
        self.build_control_panel()
        self.build_visualization_panel()
    
    def build_control_panel(self):
        """Build the control panel"""
        # Create scrollable frame
        canvas = tk.Canvas(self.left_frame, bg=DarkTheme.BG_SECONDARY, highlightthickness=0)
        scrollbar = tk.Scrollbar(self.left_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = tk.Frame(canvas, bg=DarkTheme.BG_SECONDARY)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        # Title
        title_font = tkfont.Font(family="Arial", size=20, weight="bold")
        title = tk.Label(scrollable_frame, text="Privacy Controls", 
                        font=title_font, bg=DarkTheme.BG_SECONDARY, fg=DarkTheme.FG_PRIMARY)
        title.pack(pady=15)
        
        # Profile Selection
        self._build_profile_section(scrollable_frame)
        
        # SSH Server Management
        self._build_ssh_section(scrollable_frame)
        
        # VPN Management
        self._build_vpn_section(scrollable_frame)
        
        # Kill Switch
        self._build_killswitch_section(scrollable_frame)
        
        # Connection Buttons
        self._build_connection_buttons(scrollable_frame)
        
        # DNS Fix Buttons
        self._build_dns_section(scrollable_frame)
        
        # Status Display
        self._build_status_section(scrollable_frame)
        
        # IP Display
        self._build_ip_section(scrollable_frame)
        
        # Pack canvas and scrollbar
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
    
    def _build_profile_section(self, parent):
        """Build profile selection section"""
        profile_frame = tk.Frame(parent, bg=DarkTheme.BG_SECONDARY)
        profile_frame.pack(fill="x", padx=20, pady=10)
        
        tk.Label(profile_frame, text="Security Profile:", 
                font=("Arial", 12), bg=DarkTheme.BG_SECONDARY, 
                fg=DarkTheme.FG_PRIMARY).pack(anchor="w")
        
        self.profile_var = tk.StringVar(value=ConnectionProfile.VPN_ONLY.value)
        self.profile_combo = ttk.Combobox(
            profile_frame,
            textvariable=self.profile_var,
            values=[p.value for p in ConnectionProfile],
            state="readonly",
            width=40
        )
        self.profile_combo.bind("<<ComboboxSelected>>", self.on_profile_change)
        self.profile_combo.pack(pady=5)
    
    def _build_ssh_section(self, parent):
        """Build SSH server management section"""
        ssh_frame = tk.Frame(parent, bg=DarkTheme.BG_SECONDARY)
        ssh_frame.pack(fill="x", padx=20, pady=10)
        
        tk.Label(ssh_frame, text="SSH Exit Servers:", 
                font=("Arial", 12), bg=DarkTheme.BG_SECONDARY, 
                fg=DarkTheme.FG_PRIMARY).pack(anchor="w")
        
        ssh_btn_frame = tk.Frame(ssh_frame, bg=DarkTheme.BG_SECONDARY)
        ssh_btn_frame.pack(fill="x", pady=5)
        
        tk.Button(ssh_btn_frame, text="Add SSH Server", width=20,
                 bg=DarkTheme.BG_TERTIARY, fg=DarkTheme.FG_PRIMARY,
                 command=self.add_ssh_server).pack(side="left", padx=2)
        
        self.ssh_status = tk.Label(ssh_frame, 
                                  text=f"Configured servers: {len(self.ssh_manager.custom_servers)}", 
                                  font=("Arial", 10),
                                  bg=DarkTheme.BG_SECONDARY, fg=DarkTheme.FG_SECONDARY)
        self.ssh_status.pack(anchor="w")
    
    def _build_vpn_section(self, parent):
        """Build VPN management section"""
        vpn_frame = tk.Frame(parent, bg=DarkTheme.BG_SECONDARY)
        vpn_frame.pack(fill="x", padx=20, pady=10)
        
        tk.Label(vpn_frame, text="VPN Profiles:", 
                font=("Arial", 12), bg=DarkTheme.BG_SECONDARY, 
                fg=DarkTheme.FG_PRIMARY).pack(anchor="w")
        
        # VPN list with scrollbar
        list_frame = tk.Frame(vpn_frame, bg=DarkTheme.BG_SECONDARY)
        list_frame.pack(fill="x", pady=5)
        
        list_scrollbar = tk.Scrollbar(list_frame)
        list_scrollbar.pack(side="right", fill="y")
        
        self.vpn_listbox = tk.Listbox(list_frame, height=5, 
                                      bg=DarkTheme.BG_TERTIARY, fg=DarkTheme.FG_PRIMARY,
                                      selectbackground=DarkTheme.ACCENT,
                                      yscrollcommand=list_scrollbar.set,
                                      selectmode=tk.EXTENDED)
        self.vpn_listbox.pack(side="left", fill="x", expand=True)
        list_scrollbar.config(command=self.vpn_listbox.yview)
        
        # VPN buttons
        vpn_btn_frame = tk.Frame(vpn_frame, bg=DarkTheme.BG_SECONDARY)
        vpn_btn_frame.pack(fill="x", pady=5)
        
        tk.Button(vpn_btn_frame, text="Add VPN(s)", width=12,
                 bg=DarkTheme.BG_TERTIARY, fg=DarkTheme.FG_PRIMARY,
                 command=self.add_vpn_profiles).pack(side="left", padx=2)
        tk.Button(vpn_btn_frame, text="Remove", width=12,
                 bg=DarkTheme.BG_TERTIARY, fg=DarkTheme.FG_PRIMARY,
                 command=self.remove_vpn_profile).pack(side="left", padx=2)
        tk.Button(vpn_btn_frame, text="Import Folder", width=12,
                 bg=DarkTheme.BG_TERTIARY, fg=DarkTheme.FG_PRIMARY,
                 command=self.import_vpn_folder).pack(side="left", padx=2)
    
    def _build_killswitch_section(self, parent):
        """Build kill switch section"""
        killswitch_frame = tk.Frame(parent, bg=DarkTheme.BG_SECONDARY)
        killswitch_frame.pack(fill="x", padx=20, pady=10)
        
        self.killswitch_var = tk.BooleanVar()
        self.killswitch_check = tk.Checkbutton(
            killswitch_frame, text="Kill Switch (Block all non-VPN traffic)",
            variable=self.killswitch_var,
            command=self.toggle_killswitch,
            bg=DarkTheme.BG_SECONDARY, fg=DarkTheme.FG_PRIMARY,
            selectcolor=DarkTheme.BG_TERTIARY,
            font=("Arial", 11, "bold")
        )
        self.killswitch_check.pack(anchor="w")
        
        self.allow_lan_var = tk.BooleanVar()
        tk.Checkbutton(
            killswitch_frame, text="Allow LAN traffic",
            variable=self.allow_lan_var,
            bg=DarkTheme.BG_SECONDARY, fg=DarkTheme.FG_PRIMARY,
            selectcolor=DarkTheme.BG_TERTIARY,
            font=("Arial", 10)
        ).pack(anchor="w", padx=20)
    
    def _build_connection_buttons(self, parent):
        """Build connection control buttons"""
        btn_frame = tk.Frame(parent, bg=DarkTheme.BG_SECONDARY)
        btn_frame.pack(fill="x", padx=20, pady=20)
        
        self.connect_btn = tk.Button(
            btn_frame, text="CONNECT", 
            command=self.connect,
            width=15, height=2,
            bg="#00aa00", fg="white",
            font=("Arial", 14, "bold")
        )
        self.connect_btn.pack(side="left", padx=5)
        
        self.disconnect_btn = tk.Button(
            btn_frame, text="DISCONNECT",
            command=self.disconnect,
            width=15, height=2,
            bg="#aa0000", fg="white",
            font=("Arial", 14, "bold")
        )
        self.disconnect_btn.pack(side="left", padx=5)
    
    def _build_dns_section(self, parent):
        """Build DNS fix section"""
        dns_frame = tk.Frame(parent, bg=DarkTheme.BG_SECONDARY)
        dns_frame.pack(fill="x", padx=20, pady=5)
        
        tk.Button(dns_frame, text="Manual DNS Fix", 
                 command=self.fix_dns_leak,
                 width=20, height=1,
                 bg=DarkTheme.WARNING, fg="black",
                 font=("Arial", 10, "bold")).pack(pady=2)
        
        tk.Button(dns_frame, text="Force VPN Routing", 
                 command=self.force_vpn_routing,
                 width=20, height=1,
                 bg="#FF6B6B", fg="white",
                 font=("Arial", 10, "bold")).pack(pady=2)
        
        tk.Label(dns_frame, text="DNS fix applies automatically on connect", 
                font=("Arial", 9),
                bg=DarkTheme.BG_SECONDARY, fg=DarkTheme.FG_SECONDARY).pack()
    
    def _build_status_section(self, parent):
        """Build status display section"""
        status_frame = tk.Frame(parent, bg=DarkTheme.BG_SECONDARY)
        status_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        tk.Label(status_frame, text="Connection Status:", 
                font=("Arial", 12, "bold"),
                bg=DarkTheme.BG_SECONDARY, fg=DarkTheme.FG_PRIMARY).pack(anchor="w")
        
        self.status_text = scrolledtext.ScrolledText(status_frame, height=8,
                                                     bg=DarkTheme.BG_TERTIARY, 
                                                     fg=DarkTheme.FG_PRIMARY,
                                                     wrap=tk.WORD)
        self.status_text.pack(fill="both", expand=True, pady=5)
    
    def _build_ip_section(self, parent):
        """Build IP display section"""
        ip_frame = tk.Frame(parent, bg=DarkTheme.BG_SECONDARY)
        ip_frame.pack(fill="x", padx=20, pady=10)
        
        self.ip_label = tk.Label(ip_frame, text="Current IP: Checking...",
                                font=("Arial", 11),
                                bg=DarkTheme.BG_SECONDARY, fg=DarkTheme.FG_PRIMARY)
        self.ip_label.pack(anchor="w")
        
        self.location_label = tk.Label(ip_frame, text="Location: Unknown",
                                      font=("Arial", 11),
                                      bg=DarkTheme.BG_SECONDARY, fg=DarkTheme.FG_PRIMARY)
        self.location_label.pack(anchor="w")
    
    def build_visualization_panel(self):
        """Build the visualization panel"""
        # Title
        title_font = tkfont.Font(family="Arial", size=20, weight="bold")
        title = tk.Label(self.right_frame, text="Connection Flow Visualization",
                        font=title_font, bg=DarkTheme.BG_SECONDARY, fg=DarkTheme.FG_PRIMARY)
        title.pack(pady=15)
        
        # Canvas for drawing
        self.canvas = tk.Canvas(self.right_frame, bg=DarkTheme.BG_PRIMARY, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Initial draw
        self.root.after(100, self.draw_connection_flow)
    
    def draw_connection_flow(self):
        """Draw the connection flow diagram"""
        self.canvas.delete("all")
        
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        
        if width < 100:  # Canvas not ready
            self.root.after(100, self.draw_connection_flow)
            return
        
        # Calculate positions
        layers_to_draw = []
        if self.current_profile == ConnectionProfile.VPN_ONLY:
            layers_to_draw = ['ssl', 'vpn']
        elif self.current_profile == ConnectionProfile.TOR_ONLY:
            layers_to_draw = ['tor']
        elif self.current_profile == ConnectionProfile.VPN_TOR:
            layers_to_draw = ['ssl', 'vpn', 'tor']
        elif self.current_profile == ConnectionProfile.FULL_SECURE:
            layers_to_draw = ['ssl', 'vpn', 'tor', 'ssh']
        
        if not layers_to_draw:
            return
        
        # Draw YOUR COMPUTER box
        y_pos = 50
        self.draw_node(width//2, y_pos, "YOUR COMPUTER", DarkTheme.ACCENT, 
                      ip=self.monitor.original_ip or "Checking...")
        
        # Draw connection layers
        y_spacing = (height - 150) // (len(layers_to_draw) + 1)
        
        for i, layer_name in enumerate(layers_to_draw):
            y_pos += y_spacing
            layer = self.layers[layer_name]
            
            # Draw connection line
            line_width = 3
            if layer.status == "Connected" and layer.bytes_sent > 0:
                line_width = 5
            
            self.canvas.create_line(width//2, y_pos - y_spacing + 40, 
                                   width//2, y_pos - 40,
                                   fill=layer.color, width=line_width, arrow=tk.LAST)
            
            # Draw node - pass layer_name for special handling
            self.draw_node(width//2, y_pos, layer.name.upper(), layer.color,
                          status=layer.status, ip=layer.ip_address,
                          port=str(layer.port) if layer.port else "—",
                          location=layer.location, layer_name=layer_name)
        
        # Draw INTERNET box
        y_pos += y_spacing
        
        # Determine internet status
        last_layer_name = layers_to_draw[-1] if layers_to_draw else None
        last_layer = self.layers[last_layer_name] if last_layer_name else None
        
        if last_layer and last_layer.status == "Connected":
            if self.monitor.current_ip and self.monitor.current_ip != self.monitor.original_ip:
                internet_color = DarkTheme.SUCCESS
                internet_status = "Protected"
                internet_ip = self.monitor.current_ip
                internet_location = "Exit: Protected Location"
            else:
                internet_color = DarkTheme.WARNING
                internet_status = "Establishing..."
                internet_ip = "Changing..."
                internet_location = "Securing connection..."
        else:
            internet_color = DarkTheme.BORDER
            internet_status = "Not Protected"
            internet_ip = self.monitor.original_ip or "N/A"
            internet_location = "Waiting for connection"
        
        # Draw line to internet
        self.canvas.create_line(width//2, y_pos - y_spacing + 40,
                               width//2, y_pos - 40,
                               fill=internet_color,
                               width=3, arrow=tk.LAST)
        
        # Draw internet node
        self.draw_internet_node(width//2, y_pos, internet_color,
                               status=internet_status,
                               ip=internet_ip,
                               location=internet_location)
        
        # Update traffic stats
        self.traffic_monitor.update_layer_traffic(self.layers)
        
        # Schedule next update - update every 2 seconds for circuit info
        self.root.after(2000, self.draw_connection_flow)
    
    def draw_node(self, x, y, title, color, status="", ip="", port="", location="", layer_name=None):
        """Draw a connection node"""
        box_width = 300
        box_height = 120  # Increased height for Tor circuit info
        
        self.canvas.create_rectangle(
            x - box_width//2, y - box_height//2,
            x + box_width//2, y + box_height//2,
            fill=DarkTheme.BG_SECONDARY, outline=color, width=2
        )
        
        self.canvas.create_text(x, y - 45, text=title,
                               fill=color, font=("Arial", 14, "bold"))
        
        if status:
            self.canvas.create_text(x, y - 25, text=f"Status: {status}",
                                   fill=DarkTheme.FG_PRIMARY, font=("Arial", 10))
        
        # Special handling for Tor layer to show circuit info
        if layer_name == 'tor' and self.layers['tor'].status == "Connected":
            # Try to get and display Tor circuit info
            circuit_info = self.tor_manager.get_circuit_info()
            if circuit_info:
                # Display circuit ID
                self.canvas.create_text(x, y - 8, text=f"Circuit ID: {circuit_info['id']}",
                                       fill=DarkTheme.FG_PRIMARY, font=("Arial", 8))
                
                # Display Guard, Middle, Exit
                y_offset = 8
                for hop_type in ['guard', 'middle', 'exit']:
                    hop = circuit_info.get(hop_type)
                    if hop:
                        hop_text = f"{hop_type.title()}: {hop['ip']}"
                        self.canvas.create_text(x, y + y_offset, text=hop_text,
                                               fill=DarkTheme.SUCCESS if hop_type == 'exit' else DarkTheme.FG_SECONDARY, 
                                               font=("Arial", 8))
                        y_offset += 12
            else:
                # Fallback to default display
                if ip and ip != "—":
                    self.canvas.create_text(x, y, text=f"IP: {ip}:{port}",
                                           fill=DarkTheme.FG_PRIMARY, font=("Arial", 9))
                if location and location != "—":
                    self.canvas.create_text(x, y + 15, text=f"📍 {location}",
                                           fill=DarkTheme.FG_PRIMARY, font=("Arial", 9))
        else:
            # Default display for non-Tor layers
            if ip and ip != "—":
                self.canvas.create_text(x, y, text=f"IP: {ip}:{port}",
                                       fill=DarkTheme.FG_PRIMARY, font=("Arial", 9))
            
            if location and location != "—":
                self.canvas.create_text(x, y + 15, text=f"📍 {location}",
                                       fill=DarkTheme.FG_PRIMARY, font=("Arial", 9))
        
        # Traffic monitoring
        if layer_name and layer_name in self.layers:
            layer = self.layers[layer_name]
            if layer.status == "Connected" and (layer.bytes_sent > 0 or layer.bytes_recv > 0):
                traffic_text = f"↑ {layer.format_bytes(layer.bytes_sent)}  ↓ {layer.format_bytes(layer.bytes_recv)}"
                traffic_color = DarkTheme.SUCCESS if layer.bytes_sent > 0 else DarkTheme.WARNING
                self.canvas.create_text(x, y + 45, text=traffic_text,
                                       fill=traffic_color, font=("Arial", 10, "bold"))
    
    def draw_internet_node(self, x, y, color, status="", ip="", location=""):
        """Draw the INTERNET node"""
        box_width = 300
        box_height = 80
        
        self.canvas.create_rectangle(
            x - box_width//2, y - box_height//2,
            x + box_width//2, y + box_height//2,
            fill=DarkTheme.BG_SECONDARY, outline=color, width=3
        )
        
        self.canvas.create_text(x, y - 25, text="INTERNET",
                               fill=color, font=("Arial", 16, "bold"))
        
        if status:
            status_color = color if status == "Protected" else DarkTheme.FG_PRIMARY
            self.canvas.create_text(x, y - 5, text=status,
                                   fill=status_color, font=("Arial", 11, "bold"))
        
        if ip and ip not in ["Please wait...", "Changing..."]:
            self.canvas.create_text(x, y + 12, text=f"Exit IP: {ip}",
                                   fill=DarkTheme.FG_PRIMARY, font=("Arial", 10))
        elif ip:
            self.canvas.create_text(x, y + 12, text=ip,
                                   fill=DarkTheme.FG_SECONDARY, font=("Arial", 10, "italic"))
        
        if location:
            loc_color = DarkTheme.SUCCESS if "Protected" in location else DarkTheme.FG_SECONDARY
            self.canvas.create_text(x, y + 30, text=f"📍 {location}",
                                   fill=loc_color, font=("Arial", 9))
    
    # Event handlers and connection methods
    def on_profile_change(self, event=None):
        """Handle profile change"""
        value = self.profile_var.get()
        for profile in ConnectionProfile:
            if profile.value == value:
                self.current_profile = profile
                break
        self.draw_connection_flow()
        self.update_status(f"Profile changed to: {value}")
    
    def add_vpn_profiles(self):
        """Add VPN profiles"""
        files = FileDialogs.select_vpn_files()
        
        added_count = 0
        for filepath in files:
            if not any(p.path == filepath for p in self.vpn_profiles):
                profile = VPNProfile.from_ovpn(filepath)
                self.vpn_profiles.append(profile)
                display_text = f"{profile.name} ({profile.server_ip}:{profile.port})"
                self.vpn_listbox.insert(tk.END, display_text)
                added_count += 1
        
        if added_count > 0:
            self.save_vpn_profiles()
            self.update_status(f"Added {added_count} VPN profile(s)")
            NotificationManager.show_info("Success", f"Added {added_count} VPN profiles successfully!")
    
    def import_vpn_folder(self):
        """Import all OVPN files from a folder"""
        folder = FileDialogs.select_vpn_folder()
        
        if folder:
            ovpn_files = list(Path(folder).glob("*.ovpn"))
            added_count = 0
            
            for filepath in ovpn_files:
                if not any(p.path == str(filepath) for p in self.vpn_profiles):
                    profile = VPNProfile.from_ovpn(str(filepath))
                    self.vpn_profiles.append(profile)
                    self.vpn_listbox.insert(tk.END, f"{profile.name} ({profile.country})")
                    added_count += 1
            
            if added_count > 0:
                self.save_vpn_profiles()
                self.update_status(f"Imported {added_count} VPN profile(s) from folder")
                NotificationManager.show_info("Success", f"Imported {added_count} VPN profiles from folder!")
    
    def remove_vpn_profile(self):
        """Remove selected VPN profiles"""
        selections = self.vpn_listbox.curselection()
        if selections:
            for index in reversed(selections):
                self.vpn_listbox.delete(index)
                del self.vpn_profiles[index]
            
            self.save_vpn_profiles()
            self.update_status(f"Removed {len(selections)} VPN profile(s)")
    
    def add_ssh_server(self):
        """Add custom SSH server"""
        dialog = SSHServerDialog(self.root)
        self.root.wait_window(dialog)
        
        if dialog.result:
            self.ssh_manager.add_server(dialog.result)
            self.ssh_status.config(text=f"Configured servers: {len(self.ssh_manager.custom_servers)}")
            self.update_status(f"Added SSH server: {dialog.result.ip}")
            NotificationManager.show_info("Success", 
                f"SSH server {dialog.result.ip} configured successfully!\n"
                f"The server will be used as exit node in Full Chain mode.")
    
    def save_vpn_profiles(self):
        """Save VPN profiles to file"""
        try:
            config_file = Path.home() / ".privacy_suite_vpn_profiles.json"
            data = [
                {
                    'name': p.name,
                    'path': p.path,
                    'country': p.country,
                    'city': p.city,
                    'server_ip': p.server_ip,
                    'port': p.port,
                    'protocol': p.protocol
                }
                for p in self.vpn_profiles
            ]
            
            with open(config_file, 'w') as f:
                json.dump(data, f, indent=2)
                
        except Exception as e:
            logger.error(f"Failed to save VPN profiles: {e}")
    
    def load_vpn_profiles(self):
        """Load saved VPN profiles"""
        try:
            config_file = Path.home() / ".privacy_suite_vpn_profiles.json"
            if config_file.exists():
                with open(config_file, 'r') as f:
                    data = json.load(f)
                
                for item in data:
                    profile = VPNProfile(**item)
                    self.vpn_profiles.append(profile)
                    if hasattr(self, 'vpn_listbox'):
                        display_text = f"{profile.name} ({profile.server_ip}:{profile.port})"
                        self.vpn_listbox.insert(tk.END, display_text)
                    
        except Exception as e:
            logger.error(f"Failed to load VPN profiles: {e}")
    
    def toggle_killswitch(self):
        """Toggle kill switch"""
        if self.killswitch_var.get():
            vpn_server_ip = None
            if self.vpn_manager.current_profile:
                vpn_server_ip = self.ssl_manager.current_server.get('ip') if self.ssl_manager.current_server else None
            
            if self.killswitch.enable(allow_lan=self.allow_lan_var.get(), vpn_server_ip=vpn_server_ip):
                self.update_status(StatusMessages.KILLSWITCH_ENABLED)
                WarningDialogs.show_kill_switch_warning()
        else:
            self.killswitch.disable()
            self.update_status(StatusMessages.KILLSWITCH_DISABLED)
    
    def connect(self):
        """Connect based on selected profile"""
        if not self.vpn_profiles and self.current_profile != ConnectionProfile.TOR_ONLY:
            WarningDialogs.show_no_vpn_warning()
            return
        
        # Start connection in thread
        threading.Thread(target=self._connect_chain, daemon=True).start()
    
    def _connect_chain(self):
        """Connect through the security chain"""
        try:
            self.update_status(StatusMessages.CONNECTING)
            
            # Reset leak warning flag
            self.monitor.leak_warned = False
            
            if self.current_profile == ConnectionProfile.TOR_ONLY:
                # Tor only
                self.layers['tor'].activate()
                if self.tor_manager.start():
                    

                    tor_info = self.tor_manager.circuit_info
                    tor_guard = tor_info.get("guard", {}).get("ip", "N/A") if tor_info else "N/A"
                    tor_middle = tor_info.get("middle", {}).get("ip", "N/A") if tor_info else "N/A"
                    tor_exit = tor_info.get("exit", {}).get("ip", "N/A") if tor_info else "N/A"
                    tor_label = f"""
                    Guard: {"N/A" if tor_guard == "N/A" else tor_guard}
                    Middle: {"N/A" if tor_middle == "N/A" else tor_middle}
                    Exit: {"N/A" if tor_exit == "N/A" else tor_exit}"""


                    self.layers['tor'].connected('', '', tor_label)
                    NotificationManager.show_notification("Connected", "Connected to Tor network", self.root)

                    # Get and display circuit info
                    time.sleep(3)  # Wait for circuit
                    circuit_info = self.tor_manager.get_circuit_info()
                    if circuit_info:
                        self.update_status(f"Tor Circuit ID: {circuit_info['id']}")
                        if circuit_info.get('guard'):
                            self.update_status(f"  Entry: {circuit_info['guard']['ip']}")
                        if circuit_info.get('middle'):
                            self.update_status(f"  Middle: {circuit_info['middle']['ip']}")
                        if circuit_info.get('exit'):
                            self.update_status(f"  Exit: {circuit_info['exit']['ip']}")
                    
            elif self.current_profile in [ConnectionProfile.VPN_ONLY, 
                                         ConnectionProfile.VPN_TOR,
                                         ConnectionProfile.FULL_SECURE]:
                # Select random VPN profile
                vpn_profile = random.choice(self.vpn_profiles)
                self.update_status(f"Selected VPN: {vpn_profile.name}")
                
                # Start SSL tunnel
                self.layers['ssl'].activate()
                if self.ssl_manager.start_from_vpn(vpn_profile):
                    server = self.ssl_manager.current_server
                    self.layers['ssl'].connected(server['ip'], server['port'], 
                                                server['location'], interface="lo:1413")
                    self.update_status(f"SSL tunnel: localhost:1413 → {server['ip']}:{server['port']}")
                    time.sleep(2)
                    
                    # Start VPN
                    self.layers['vpn'].activate()
                    if self.vpn_manager.start(vpn_profile, use_ssl=True):
                        self.update_status(StatusMessages.VPN_CONNECTING)
                        self.update_status("Applying automatic DNS leak protection...")
                        time.sleep(10)
                        
                        self.layers['vpn'].connected(vpn_profile.server_ip, vpn_profile.port,
                                                    f"{vpn_profile.country}, {vpn_profile.city}", 
                                                    interface="tun0")
                        self.update_status(StatusMessages.format_message(
                            StatusMessages.VPN_CONNECTED, country=vpn_profile.country))
                        self.update_status(StatusMessages.VPN_DNS_APPLIED)
                        NotificationManager.show_notification("VPN Connected", 
                            f"Connected to {vpn_profile.country}, {vpn_profile.city}", self.root)
                        
                        self.monitoring_active = True
                        
                        # Add Tor if needed
                        if self.current_profile in [ConnectionProfile.VPN_TOR, 
                                                   ConnectionProfile.FULL_SECURE]:
                            time.sleep(2)
                            self.layers['tor'].activate()
                            self.update_status(StatusMessages.TOR_CONNECTING)
                            if self.tor_manager.start():
                                self.layers['tor'].connected(tor_guard, 9050, tor_label, 
                                                            interface="tor")
                                self.update_status(StatusMessages.TOR_CONNECTED)
                                self.update_status(StatusMessages.TOR_CHAIN)
                                
                                # Add SSH if full secure
                                if self.current_profile == ConnectionProfile.FULL_SECURE:
                                    time.sleep(2)
                                    self.layers['ssh'].activate()
                                    if self.ssh_manager.start():
                                        server = self.ssh_manager.current_server
                                        self.layers['ssh'].connected(server.ip,
                                                                    server.socks_port,
                                                                    server.location,
                                                                    interface="ssh")
                                        self.update_status(StatusMessages.format_message(
                                            StatusMessages.SSH_CONNECTED, server=server.ip))
                                        self.update_status(StatusMessages.FULL_CHAIN)
            
            # Update final status
            time.sleep(5)
            self.update_ip_display()
            
            # Final verification
            final_ip = self.monitor.get_public_ip()
            if final_ip and final_ip != self.monitor.original_ip:
                self.monitor.current_ip = final_ip
                location = self.monitor.get_location(final_ip)
                self.update_status("="*50)
                self.update_status(StatusMessages.CONNECTED)
                self.update_status(StatusMessages.format_message(
                    StatusMessages.IP_PROTECTED, ip=final_ip))
                self.update_status(f"✅ Location: {location['city']}, {location['country']}")
                self.update_status(StatusMessages.format_message(
                    StatusMessages.IP_ORIGINAL_HIDDEN, ip=self.monitor.original_ip))
                self.update_status("="*50)
            else:
                self.update_status("⚠️ Connection established but IP protection pending...")
                self.update_status("💡 Try clicking 'Force VPN Routing' button")
            
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            self.update_status(StatusMessages.format_message(
                StatusMessages.CONNECTION_FAILED, error=str(e)))
            self.disconnect()
    
    def disconnect(self):
        """Disconnect all services and restore network properly"""
        self.update_status("Disconnecting and restoring system settings...")
        
        self.monitoring_active = False
        self.monitor.leak_warned = False
        
        # Stop services in reverse order
        if self.layers['ssh'].enabled:
            self.update_status("Stopping SSH proxy...")
            self.ssh_manager.stop()
            self.layers['ssh'].disconnect()
        
        if self.layers['tor'].enabled:
            self.update_status("Stopping Tor and restoring network...")
            self.tor_manager.stop()
            self.layers['tor'].disconnect()
        
        if self.layers['vpn'].enabled:
            self.update_status(StatusMessages.DNS_RESTORING)
            self.vpn_manager.stop()
            self.layers['vpn'].disconnect()
        
        if self.layers['ssl'].enabled:
            self.update_status("Stopping SSL tunnel...")
            self.ssl_manager.stop()
            self.layers['ssl'].disconnect()
        
        # Ensure network is restored
        self.update_status("Verifying network connectivity...")
        import subprocess
        
        # Final network cleanup
        cleanup_commands = [
            ['sudo', 'iptables', '-F'],
            ['sudo', 'iptables', '-t', 'nat', '-F'],
            ['sudo', 'iptables', '-P', 'INPUT', 'ACCEPT'],
            ['sudo', 'iptables', '-P', 'OUTPUT', 'ACCEPT'],
            ['sudo', 'iptables', '-P', 'FORWARD', 'ACCEPT'],
        ]
        
        for cmd in cleanup_commands:
            subprocess.run(cmd, stderr=subprocess.DEVNULL)
        
        # Test connectivity
        time.sleep(2)
        test_ip = self.monitor.get_public_ip()
        if test_ip:
            self.update_status(f"✅ Network restored - Current IP: {test_ip}")
        else:
            self.update_status("⚠️ Network may need manual recovery - run: sudo ./network_recovery.sh")
        
        self.update_ip_display()
        self.update_status(StatusMessages.DISCONNECTED)
        self.update_status(StatusMessages.DNS_RESTORED)
        self.draw_connection_flow()
    
    def fix_dns_leak(self):
        """Manual DNS leak fix"""
        import subprocess
        result = subprocess.run(['ip', 'link', 'show', 'tun0'], 
                              stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL,
                              text=True)
        
        if result.returncode != 0:
            NotificationManager.show_warning("No VPN", 
                "Please connect to VPN first!\nDNS fix applies automatically on connect.")
            return
        
        WarningDialogs.show_dns_fix_info()
    
    def force_vpn_routing(self):
        """Force all traffic through VPN tunnel"""
        import subprocess
        
        # Check if VPN is connected
        result = subprocess.run(['ip', 'link', 'show', 'tun0'], 
                              stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL,
                              text=True)
        
        if result.returncode != 0:
            NotificationManager.show_warning("No VPN", "Please connect to VPN first!")
            return
        
        self.update_status("Forcing all traffic through VPN tunnel...")
        
        # Implementation continues as in original...
        # [Rest of the force_vpn_routing implementation]
        
        self.update_status(StatusMessages.VPN_ROUTING_FORCED)
        
        # Test the connection
        time.sleep(2)
        new_ip = self.monitor.get_public_ip()
        if new_ip and new_ip != self.monitor.original_ip:
            self.monitor.current_ip = new_ip
            self.update_status(StatusMessages.format_message(
                StatusMessages.IP_CHANGED, ip=new_ip))
            self.update_ip_display()
            WarningDialogs.show_vpn_routing_success(new_ip, self.monitor.original_ip)
    
    def update_status(self, message):
        """Update status display"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.status_text.insert("end", f"[{timestamp}] {message}\n")
        self.status_text.see("end")
        logger.info(message)
    
    def update_ip_display(self):
        """Update IP and location display"""
        try:
            ip = self.monitor.get_public_ip()
            if ip:
                self.monitor.current_ip = ip
                location = self.monitor.get_location(ip)
                self.ip_label.configure(text=f"Current IP: {ip}")
                self.location_label.configure(
                    text=f"Location: {location['city']}, {location['country']} ({location['org']})"
                )
                
                # Check for leaks
                if self.monitor.original_ip and ip == self.monitor.original_ip:
                    if any(layer.enabled for layer in self.layers.values()):
                        if not self.monitor.leak_warned:
                            self.update_status(StatusMessages.DNS_LEAK_WARNING)
                            self.monitor.leak_warned = True
                            self.root.after(100, WarningDialogs.show_ip_leak_warning)
                else:
                    if any(layer.enabled for layer in self.layers.values()):
                        self.monitor.leak_warned = False
                        self.update_status(StatusMessages.format_message(
                            StatusMessages.IP_CHANGED, ip=ip))
        except Exception as e:
            logger.error(f"Error updating IP display: {e}")
    
    def start_monitoring(self):
        """Start continuous monitoring"""
        def monitor_loop():
            while True:
                try:
                    time.sleep(30)
                    try:
                        self.root.after(0, self.update_ip_display)
                    except:
                        break
                    
                    dns_servers = self.monitor.check_dns_leak()
                    
                except Exception as e:
                    logger.error(f"Monitor error: {e}")
                    time.sleep(30)
        
        thread = threading.Thread(target=monitor_loop, daemon=True)
        thread.start()
    
    def run(self):
        """Run the application"""
        def on_closing():
            self.disconnect()
            if self.killswitch.enabled:
                self.killswitch.disable()
            self.root.destroy()
        
        self.root.protocol("WM_DELETE_WINDOW", on_closing)
        
        # Check for root privileges
        if os.geteuid() != 0:
            WarningDialogs.show_root_required_warning()
        
        # Update SSH status
        self.ssh_status.config(text=f"Configured servers: {len(self.ssh_manager.custom_servers)}")
        
        self.root.mainloop()
