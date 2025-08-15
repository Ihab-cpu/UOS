"""
Theme configuration and styling
"""

from tkinter import ttk

class DarkTheme:
    """Dark theme colors and styles"""
    BG_PRIMARY = "#1a1a1a"
    BG_SECONDARY = "#2b2b2b"
    BG_TERTIARY = "#3a3a3a"
    FG_PRIMARY = "#ffffff"
    FG_SECONDARY = "#b0b0b0"
    ACCENT = "#0084ff"
    SUCCESS = "#00ff00"
    WARNING = "#ffa500"
    ERROR = "#ff4444"
    BORDER = "#444444"

def apply_dark_theme(root):
    """Apply dark theme to tkinter widgets"""
    style = ttk.Style(root)
    style.theme_use('clam')
    
    # Configure colors for different widget types
    style.configure("TLabel", 
                   background=DarkTheme.BG_SECONDARY, 
                   foreground=DarkTheme.FG_PRIMARY)
    
    style.configure("TFrame", 
                   background=DarkTheme.BG_SECONDARY, 
                   borderwidth=1, 
                   relief="solid")
    
    style.configure("TButton", 
                   background=DarkTheme.BG_TERTIARY, 
                   foreground=DarkTheme.FG_PRIMARY,
                   borderwidth=1, 
                   relief="solid", 
                   padding=6)
    
    style.map("TButton", 
             background=[('active', DarkTheme.ACCENT)])
    
    style.configure("TCheckbutton", 
                   background=DarkTheme.BG_SECONDARY, 
                   foreground=DarkTheme.FG_PRIMARY)
    
    style.configure("TCombobox", 
                   fieldbackground=DarkTheme.BG_TERTIARY, 
                   background=DarkTheme.BG_TERTIARY,
                   foreground=DarkTheme.FG_PRIMARY)
