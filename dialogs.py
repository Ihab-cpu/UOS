"""
Dialog windows, notifications, and user interaction components
"""

import tkinter as tk
from tkinter import messagebox, filedialog, simpledialog
import subprocess
import shutil
import logging
from models import SSHServer
from theme import DarkTheme

logger = logging.getLogger(__name__)

# ================== SSH Server Dialog ==================

class SSHServerDialog(tk.Toplevel):
    """Dialog for adding custom SSH servers"""
    
    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.result = None
        
        self.title("Add SSH Server")
        self.geometry("400x300")
        self.configure(bg=DarkTheme.BG_PRIMARY)
        
        # Make dialog modal
        self.transient(parent)
        self.grab_set()
        
        self.create_widgets()
        
    def create_widgets(self):
        """Create dialog widgets"""
        # Title
        title = tk.Label(self, text="Configure SSH Exit Server", 
                        font=("Arial", 14, "bold"),
                        bg=DarkTheme.BG_PRIMARY, fg=DarkTheme.FG_PRIMARY)
        title.pack(pady=10)
        
        # Form frame
        form = tk.Frame(self, bg=DarkTheme.BG_PRIMARY)
        form.pack(padx=20, pady=10, fill="both", expand=True)
        
        # Server IP
        tk.Label(form, text="Server IP:", bg=DarkTheme.BG_PRIMARY, 
                fg=DarkTheme.FG_PRIMARY).grid(row=0, column=0, sticky="w", pady=5)
        self.ip_entry = tk.Entry(form, bg=DarkTheme.BG_TERTIARY, 
                                fg=DarkTheme.FG_PRIMARY, width=30)
        self.ip_entry.grid(row=0, column=1, pady=5)
        
        # SSH Port
        tk.Label(form, text="SSH Port:", bg=DarkTheme.BG_PRIMARY, 
                fg=DarkTheme.FG_PRIMARY).grid(row=1, column=0, sticky="w", pady=5)
        self.port_entry = tk.Entry(form, bg=DarkTheme.BG_TERTIARY, 
                                  fg=DarkTheme.FG_PRIMARY, width=30)
        self.port_entry.insert(0, "22")
        self.port_entry.grid(row=1, column=1, pady=5)
        
        # SSH User
        tk.Label(form, text="SSH User:", bg=DarkTheme.BG_PRIMARY, 
                fg=DarkTheme.FG_PRIMARY).grid(row=2, column=0, sticky="w", pady=5)
        self.user_entry = tk.Entry(form, bg=DarkTheme.BG_TERTIARY, 
                                  fg=DarkTheme.FG_PRIMARY, width=30)
        self.user_entry.insert(0, "root")
        self.user_entry.grid(row=2, column=1, pady=5)
        
        # SSH Password
        tk.Label(form, text="SSH Password:", bg=DarkTheme.BG_PRIMARY, 
                fg=DarkTheme.FG_PRIMARY).grid(row=3, column=0, sticky="w", pady=5)
        self.pass_entry = tk.Entry(form, bg=DarkTheme.BG_TERTIARY, 
                                  fg=DarkTheme.FG_PRIMARY, width=30, show="*")
        self.pass_entry.grid(row=3, column=1, pady=5)
        
        # SOCKS Port
        tk.Label(form, text="SOCKS Port:", bg=DarkTheme.BG_PRIMARY, 
                fg=DarkTheme.FG_PRIMARY).grid(row=4, column=0, sticky="w", pady=5)
        self.socks_entry = tk.Entry(form, bg=DarkTheme.BG_TERTIARY, 
                                   fg=DarkTheme.FG_PRIMARY, width=30)
        self.socks_entry.insert(0, "8080")
        self.socks_entry.grid(row=4, column=1, pady=5)
        
        # Location (optional)
        tk.Label(form, text="Location:", bg=DarkTheme.BG_PRIMARY, 
                fg=DarkTheme.FG_PRIMARY).grid(row=5, column=0, sticky="w", pady=5)
        self.location_entry = tk.Entry(form, bg=DarkTheme.BG_TERTIARY, 
                                      fg=DarkTheme.FG_PRIMARY, width=30)
        self.location_entry.insert(0, "Custom SSH Server")
        self.location_entry.grid(row=5, column=1, pady=5)
        
        # Buttons
        btn_frame = tk.Frame(self, bg=DarkTheme.BG_PRIMARY)
        btn_frame.pack(pady=20)
        
        tk.Button(btn_frame, text="Save & Configure", command=self.save,
                 bg=DarkTheme.SUCCESS, fg="white", width=15).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Cancel", command=self.destroy,
                 bg=DarkTheme.ERROR, fg="white", width=10).pack(side="left", padx=5)
    
    def save(self):
        """Save the SSH server configuration"""
        try:
            self.result = SSHServer(
                ip=self.ip_entry.get(),
                port=int(self.port_entry.get()),
                user=self.user_entry.get(),
                password=self.pass_entry.get(),
                socks_port=int(self.socks_entry.get()),
                location=self.location_entry.get() or "Custom SSH"
            )
            self.destroy()
        except ValueError:
            messagebox.showerror("Error", "Invalid port number")

# ================== Notification Manager ==================

class NotificationManager:
    """Manages desktop notifications and alerts"""
    
    @staticmethod
    def show_notification(title: str, message: str, parent=None):
        """Show desktop notification - safe version"""
        try:
            # Try system notification
            if shutil.which('notify-send'):
                subprocess.run(['notify-send', title, message, '--icon=network-vpn'], 
                             stderr=subprocess.DEVNULL)
            elif parent:
                # Fallback to tkinter messagebox
                parent.after(0, lambda: messagebox.showinfo(title, message))
        except:
            logger.debug(f"Notification: {title}: {message}")
    
    @staticmethod
    def show_warning(title: str, message: str):
        """Show warning dialog"""
        messagebox.showwarning(title, message)
    
    @staticmethod
    def show_error(title: str, message: str):
        """Show error dialog"""
        messagebox.showerror(title, message)
    
    @staticmethod
    def show_info(title: str, message: str):
        """Show info dialog"""
        messagebox.showinfo(title, message)
    
    @staticmethod
    def ask_yes_no(title: str, message: str) -> bool:
        """Ask yes/no question"""
        return messagebox.askyesno(title, message)

# ================== File Dialogs ==================

class FileDialogs:
    """File selection dialogs"""
    
    @staticmethod
    def select_vpn_files():
        """Select multiple VPN files"""
        return filedialog.askopenfilenames(
            title="Select OVPN files (Ctrl+A to select all)",
            filetypes=[("OpenVPN files", "*.ovpn"), ("All files", "*.*")]
        )
    
    @staticmethod
    def select_vpn_folder():
        """Select folder containing VPN files"""
        return filedialog.askdirectory(title="Select folder containing OVPN files")

# ================== Status Messages ==================

class StatusMessages:
    """Predefined status messages"""
    
    # Connection messages
    CONNECTING = "Starting connection chain..."
    CONNECTED = "✅ CONNECTION SUCCESSFUL!"
    DISCONNECTED = "✅ Disconnected - System and DNS restored"
    CONNECTION_FAILED = "❌ Connection failed: {error}"
    
    # VPN messages
    VPN_CONNECTING = "Waiting for VPN to establish connection..."
    VPN_CONNECTED = "VPN connected to {country} via SSL tunnel"
    VPN_DNS_APPLIED = "✅ DNS leak protection applied automatically"
    VPN_ROUTING_FORCED = "✅ Routing forced through VPN!"
    
    # Tor messages
    TOR_CONNECTING = "Adding Tor layer..."
    TOR_CONNECTED = "✅ Tor layer added - DNS now routed through Tor"
    TOR_CHAIN = "✅ All traffic now: VPN → Tor → Internet"
    
    # SSH messages
    SSH_CONNECTED = "SSH proxy established via {server}"
    FULL_CHAIN = "✅ Full chain: VPN → Tor → SSH → Internet"
    
    # Kill switch messages
    KILLSWITCH_ENABLED = "⚠️ Kill switch ENABLED - All non-VPN traffic and DNS blocked"
    KILLSWITCH_DISABLED = "Kill switch disabled"
    
    # DNS messages
    DNS_RESTORING = "Restoring DNS to system defaults..."
    DNS_RESTORED = "✅ Browser traffic restored"
    DNS_LEAK_WARNING = "⚠️ WARNING: Possible IP leak detected!"
    
    # IP messages
    IP_CHANGED = "✅ IP changed successfully to: {ip}"
    IP_PROTECTED = "✅ Protected IP: {ip}"
    IP_ORIGINAL_HIDDEN = "✅ Original IP ({ip}) is hidden"
    
    @staticmethod
    def format_message(template: str, **kwargs) -> str:
        """Format a message template with values"""
        return template.format(**kwargs)

# ================== Warning Dialogs ==================

class WarningDialogs:
    """Security and warning dialogs"""
    
    @staticmethod
    def show_kill_switch_warning():
        """Show kill switch activation warning"""
        return messagebox.showwarning(
            "Kill Switch Active", 
            "Kill switch is now active!\n\n"
            "✓ All non-VPN traffic is blocked\n"
            "✓ DNS leak protection is active\n"
            "✓ IPv6 is disabled\n\n"
            "Your real IP and DNS are now protected."
        )
    
    @staticmethod
    def show_ip_leak_warning():
        """Show IP leak warning"""
        return messagebox.showwarning(
            "IP Leak",
            "Your real IP may be visible!\n\n"
            "This could mean:\n"
            "1. VPN is still connecting\n"
            "2. Kill switch is not enabled\n"
            "3. Connection failed\n\n"
            "Try disconnecting and reconnecting."
        )
    
    @staticmethod
    def show_no_vpn_warning():
        """Show no VPN configured warning"""
        return messagebox.showerror(
            "Error",
            "Please add VPN profiles first!"
        )
    
    @staticmethod
    def show_root_required_warning():
        """Show root privileges required warning"""
        return messagebox.showwarning(
            "Root Required",
            "This application requires root privileges.\n"
            "Please run with sudo."
        )
    
    @staticmethod
    def show_dns_fix_info():
        """Show DNS fix information"""
        return messagebox.showinfo(
            "DNS Fix",
            "DNS leak protection is already applied automatically when VPN connects.\n\n"
            "If you're still seeing leaks:\n"
            "1. Disconnect and reconnect\n"
            "2. Clear browser cache\n"
            "3. Use a new browser session"
        )
    
    @staticmethod
    def show_vpn_routing_success(new_ip: str, original_ip: str):
        """Show VPN routing success message"""
        return messagebox.showinfo(
            "Success",
            f"VPN routing fixed!\n\n"
            f"Your IP has changed to:\n{new_ip}\n\n"
            f"Original IP ({original_ip}) is now hidden."
        )

# ================== Progress Dialogs ==================

class ProgressDialog(tk.Toplevel):
    """Progress dialog for long operations"""
    
    def __init__(self, parent, title="Processing...", message="Please wait..."):
        super().__init__(parent)
        self.parent = parent
        
        self.title(title)
        self.geometry("300x100")
        self.configure(bg=DarkTheme.BG_PRIMARY)
        self.resizable(False, False)
        
        # Make modal
        self.transient(parent)
        self.grab_set()
        
        # Center the dialog
        self.center_window()
        
        # Create widgets
        self.create_widgets(message)
    
    def center_window(self):
        """Center the dialog on parent window"""
        self.update_idletasks()
        
        # Get parent position
        parent_x = self.parent.winfo_x()
        parent_y = self.parent.winfo_y()
        parent_width = self.parent.winfo_width()
        parent_height = self.parent.winfo_height()
        
        # Calculate position
        width = self.winfo_width()
        height = self.winfo_height()
        x = parent_x + (parent_width // 2) - (width // 2)
        y = parent_y + (parent_height // 2) - (height // 2)
        
        self.geometry(f"+{x}+{y}")
    
    def create_widgets(self, message):
        """Create progress dialog widgets"""
        # Message label
        self.message_label = tk.Label(
            self,
            text=message,
            bg=DarkTheme.BG_PRIMARY,
            fg=DarkTheme.FG_PRIMARY,
            font=("Arial", 11)
        )
        self.message_label.pack(pady=20)
        
        # Progress bar (indeterminate)
        from tkinter import ttk
        self.progress = ttk.Progressbar(
            self,
            mode='indeterminate',
            length=250
        )
        self.progress.pack(pady=10)
        self.progress.start(10)
    
    def update_message(self, message):
        """Update the progress message"""
        self.message_label.config(text=message)
        self.update()
    
    def close(self):
        """Close the progress dialog"""
        self.progress.stop()
        self.destroy()

# ================== Input Dialogs ==================

class InputDialogs:
    """Custom input dialogs"""
    
    @staticmethod
    def ask_string(title: str, prompt: str, initial_value: str = "") -> str:
        """Ask for string input"""
        return simpledialog.askstring(title, prompt, initialvalue=initial_value)
    
    @staticmethod
    def ask_integer(title: str, prompt: str, initial_value: int = 0) -> int:
        """Ask for integer input"""
        return simpledialog.askinteger(title, prompt, initialvalue=initial_value)

# ================== Connection Status Dialog ==================

class ConnectionStatusDialog(tk.Toplevel):
    """Dialog showing detailed connection status"""
    
    def __init__(self, parent, layers):
        super().__init__(parent)
        self.parent = parent
        self.layers = layers
        
        self.title("Connection Status Details")
        self.geometry("500x400")
        self.configure(bg=DarkTheme.BG_PRIMARY)
        
        # Make modal
        self.transient(parent)
        
        self.create_widgets()
        self.update_status()
    
    def create_widgets(self):
        """Create status dialog widgets"""
        # Title
        title = tk.Label(
            self,
            text="Connection Chain Status",
            font=("Arial", 16, "bold"),
            bg=DarkTheme.BG_PRIMARY,
            fg=DarkTheme.FG_PRIMARY
        )
        title.pack(pady=10)
        
        # Status frame
        status_frame = tk.Frame(self, bg=DarkTheme.BG_SECONDARY)
        status_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        # Create status labels for each layer
        self.status_labels = {}
        for i, (name, layer) in enumerate(self.layers.items()):
            frame = tk.Frame(status_frame, bg=DarkTheme.BG_SECONDARY)
            frame.pack(fill="x", pady=5, padx=10)
            
            # Layer name
            name_label = tk.Label(
                frame,
                text=f"{layer.name}:",
                font=("Arial", 12, "bold"),
                bg=DarkTheme.BG_SECONDARY,
                fg=layer.color,
                width=15,
                anchor="w"
            )
            name_label.pack(side="left")
            
            # Status info
            status_label = tk.Label(
                frame,
                text="",
                font=("Arial", 10),
                bg=DarkTheme.BG_SECONDARY,
                fg=DarkTheme.FG_PRIMARY,
                anchor="w"
            )
            status_label.pack(side="left", fill="x", expand=True)
            
            self.status_labels[name] = status_label
        
        # Refresh button
        tk.Button(
            self,
            text="Refresh",
            command=self.update_status,
            bg=DarkTheme.BG_TERTIARY,
            fg=DarkTheme.FG_PRIMARY,
            width=10
        ).pack(pady=10)
        
        # Close button
        tk.Button(
            self,
            text="Close",
            command=self.destroy,
            bg=DarkTheme.ERROR,
            fg="white",
            width=10
        ).pack(pady=5)
    
    def update_status(self):
        """Update status display"""
        for name, layer in self.layers.items():
            if layer.status == "Connected":
                info = f"{layer.status} | {layer.ip_address}:{layer.port} | {layer.location}"
                if layer.bytes_sent > 0 or layer.bytes_recv > 0:
                    info += f" | ↑ {layer.format_bytes(layer.bytes_sent)} ↓ {layer.format_bytes(layer.bytes_recv)}"
            else:
                info = layer.status
            
            self.status_labels[name].config(text=info)
        
        # Schedule next update
        self.after(1000, self.update_status)