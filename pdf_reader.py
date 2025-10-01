import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
import fitz  # PyMuPDF
import json
import os
from PIL import Image, ImageTk
import threading
import time

class SplashScreen:
    def __init__(self, root, settings_callback):
        self.root = root
        self.settings_callback = settings_callback
        self.show_again = tk.BooleanVar(value=True)
        
        # Create splash window
        self.splash = tk.Toplevel(root)
        self.splash.title("Welcome to Albert The Wrench PDF Reader")
        self.splash.geometry("600x500")
        self.splash.resizable(False, False)
        self.splash.transient(root)
        self.splash.grab_set()
        
        # Center the splash screen
        self.splash.update_idletasks()
        x = (root.winfo_screenwidth() - self.splash.winfo_width()) // 2
        y = (root.winfo_screenheight() - self.splash.winfo_height()) // 2
        self.splash.geometry(f"+{x}+{y}")
        
        self.setup_splash_gui()
    
    def setup_splash_gui(self):
        # Title
        title_label = ttk.Label(self.splash, text="Albert The Wrench PDF Reader", 
                               font=("Arial", 16, "bold"))
        title_label.pack(pady=20)
        
        # Features frame
        features_frame = ttk.Frame(self.splash)
        features_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        features_text = """
Features & Controls:

📖 PDF Navigation:
• Use Left/Right arrow keys or Page Up/Down to navigate pages
• Click on thumbnails in the left sidebar to jump to pages
• Use mouse wheel to scroll through the document
• Ctrl + Mouse Wheel to zoom in/out

📍 Markers System:
• Add colored markers to important pages
• Right-click on markers to edit or delete them
• Use the markers dropdown to quickly jump to marked pages
• Markers are saved and persist between sessions

🎨 Customization:
• Toggle between Light and Dark themes
• Zoom in/out for better readability
• Thumbnail preview with marker indicators

⚡ Performance:
• Fast loading with background thumbnail generation
• Page caching for smooth navigation
• Automatic saving of your position and settings

Keyboard Shortcuts:
→ / Page Down - Next page
← / Page Up - Previous page
Ctrl + Mouse Wheel - Zoom in/out
Mouse Wheel - Scroll document
"""
        
        text_widget = tk.Text(features_frame, wrap=tk.WORD, font=("Arial", 10), 
                             height=20, width=60, relief=tk.FLAT, bg=self.splash.cget('bg'))
        text_widget.insert(tk.END, features_text)
        text_widget.config(state=tk.DISABLED)
        text_widget.pack(fill=tk.BOTH, expand=True)
        
        # Add scrollbar for features text
        scrollbar = ttk.Scrollbar(features_frame, command=text_widget.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        text_widget.config(yscrollcommand=scrollbar.set)
        
        # Bottom frame with checkbox and button
        bottom_frame = ttk.Frame(self.splash)
        bottom_frame.pack(fill=tk.X, padx=20, pady=10)
        
        # Don't show again checkbox
        checkbox = ttk.Checkbutton(bottom_frame, text="Don't show this again on startup",
                                  variable=self.show_again)
        checkbox.pack(side=tk.LEFT)
        
        # Close button
        close_btn = ttk.Button(bottom_frame, text="Get Started!", command=self.close_splash)
        close_btn.pack(side=tk.RIGHT)
        
        # Bind Enter key to close
        self.splash.bind("<Return>", lambda e: self.close_splash())
        close_btn.focus_set()
    
    def close_splash(self):
        # Save the preference
        self.settings_callback(not self.show_again.get())
        self.splash.destroy()

class PDFReader:
    def __init__(self, root):
        self.root = root
        self.root.title("Albert The Wrench PDF Reader")
        self.root.geometry("1200x800")
        
        # Set window icon
        try:
            icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico")
            if os.path.exists(icon_path):
                self.root.iconbitmap(icon_path)
        except:
            pass
        
        # Variables
        self.current_pdf = None
        self.current_page = 0
        self.total_pages = 0
        self.zoom_level = 1.0
        self.markers = {}
        self.theme_mode = "light"
        self.marker_context_menu = None
        self.current_marker_context = None
        self.pdf_document_name = ""
        self.thumbnail_images = {}  # Cache for thumbnails
        self.page_images = {}  # Cache for page images
        self.show_splash = True  # Default to show splash screen
        
        # Get appdata path for settings
        self.appdata_path = os.path.join(os.getenv('APPDATA'), 'AlbertTheWrenchPDFReader')
        os.makedirs(self.appdata_path, exist_ok=True)
        
        # Load settings and markers
        self.load_settings()
        self.load_markers()
        
        # Show splash screen if enabled
        if self.show_splash:
            self.root.after(100, self.show_splash_screen)
        
        # Setup GUI
        self.setup_gui()
        
        # Bind events
        self.bind_events()
        
    def show_splash_screen(self):
        """Show the splash screen"""
        splash = SplashScreen(self.root, self.set_splash_preference)
    
    def set_splash_preference(self, show_splash):
        """Set whether to show splash screen on startup"""
        self.show_splash = show_splash
        self.save_settings()
        
    def setup_gui(self):
        # Create main frames
        self.main_frame = ttk.Frame(self.root)
        self.main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Left sidebar for thumbnails
        self.left_frame = ttk.Frame(self.main_frame, width=200)
        self.left_frame.pack(side=tk.LEFT, fill=tk.Y)
        self.left_frame.pack_propagate(False)
        
        # Thumbnails frame with scrollbar - FIXED SCROLLBAR VISIBILITY
        self.thumb_frame = ttk.Frame(self.left_frame)
        self.thumb_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Create a frame to hold canvas and scrollbar
        self.thumb_container = ttk.Frame(self.thumb_frame)
        self.thumb_container.pack(fill=tk.BOTH, expand=True)
        
        self.thumb_canvas = tk.Canvas(self.thumb_container, highlightthickness=0)
        self.thumb_scrollbar = ttk.Scrollbar(self.thumb_container, orient=tk.VERTICAL, command=self.thumb_canvas.yview)
        self.thumb_scrollable_frame = ttk.Frame(self.thumb_canvas)
        
        self.thumb_scrollable_frame.bind(
            "<Configure>",
            lambda e: self.thumb_canvas.configure(scrollregion=self.thumb_canvas.bbox("all"))
        )
        
        self.thumb_canvas.create_window((0, 0), window=self.thumb_scrollable_frame, anchor="nw")
        self.thumb_canvas.configure(yscrollcommand=self.thumb_scrollbar.set)
        
        # Pack with proper side parameters to make scrollbar visible
        self.thumb_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.thumb_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Bind mouse wheel to thumbnails canvas
        self.thumb_canvas.bind("<MouseWheel>", self.on_thumb_mousewheel)
        self.thumb_scrollable_frame.bind("<MouseWheel>", self.on_thumb_mousewheel)
        
        # Right main area
        self.right_frame = ttk.Frame(self.main_frame)
        self.right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        # Top toolbar
        self.toolbar_frame = ttk.Frame(self.right_frame)
        self.toolbar_frame.pack(fill=tk.X, padx=5, pady=5)
        
        # Buttons
        ttk.Button(self.toolbar_frame, text="Load PDF", command=self.load_pdf).pack(side=tk.LEFT, padx=2)
        ttk.Button(self.toolbar_frame, text="Zoom In", command=self.zoom_in).pack(side=tk.LEFT, padx=2)
        ttk.Button(self.toolbar_frame, text="Zoom Out", command=self.zoom_out).pack(side=tk.LEFT, padx=2)
        ttk.Button(self.toolbar_frame, text="Add Marker", command=self.add_marker).pack(side=tk.LEFT, padx=2)
        ttk.Button(self.toolbar_frame, text="Toggle Theme", command=self.toggle_theme).pack(side=tk.LEFT, padx=2)
        ttk.Button(self.toolbar_frame, text="Show Help", command=self.show_splash_screen).pack(side=tk.LEFT, padx=2)
        
        # Page navigation
        ttk.Button(self.toolbar_frame, text="◀ Previous", command=self.previous_page).pack(side=tk.LEFT, padx=(20, 2))
        ttk.Button(self.toolbar_frame, text="Next ▶", command=self.next_page).pack(side=tk.LEFT, padx=2)
        
        ttk.Label(self.toolbar_frame, text="Page:").pack(side=tk.LEFT, padx=(20, 2))
        self.page_var = tk.StringVar()
        self.page_entry = ttk.Entry(self.toolbar_frame, textvariable=self.page_var, width=5)
        self.page_entry.pack(side=tk.LEFT, padx=2)
        self.page_entry.bind("<Return>", self.on_page_entry_return)
        
        self.total_pages_label = ttk.Label(self.toolbar_frame, text="of 0")
        self.total_pages_label.pack(side=tk.LEFT, padx=2)
        
        # Markers dropdown
        ttk.Label(self.toolbar_frame, text="Markers:").pack(side=tk.LEFT, padx=(20, 2))
        self.marker_var = tk.StringVar()
        self.marker_dropdown = ttk.Combobox(self.toolbar_frame, textvariable=self.marker_var, 
                                           state="readonly", width=20)
        self.marker_dropdown.pack(side=tk.LEFT, padx=2)
        self.marker_dropdown.bind('<<ComboboxSelected>>', self.on_marker_selected)
        
        # PDF display area
        self.pdf_frame = ttk.Frame(self.right_frame)
        self.pdf_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Canvas for PDF display with scrollbars
        self.canvas = tk.Canvas(self.pdf_frame, highlightthickness=1)
        self.v_scrollbar = ttk.Scrollbar(self.pdf_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        self.h_scrollbar = ttk.Scrollbar(self.pdf_frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
        
        self.canvas.configure(yscrollcommand=self.v_scrollbar.set, xscrollcommand=self.h_scrollbar.set)
        
        self.v_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.h_scrollbar.pack(side=tk.BOTTOM, fill=tk.X)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Apply initial theme
        self.apply_theme()
        
    def bind_events(self):
        self.root.bind("<Control-MouseWheel>", self.on_ctrl_mousewheel)
        self.root.bind("<MouseWheel>", self.on_mousewheel)
        self.canvas.bind("<Configure>", self.on_canvas_configure)
        self.canvas.bind("<Button-3>", self.on_canvas_right_click)
        
        # Bind keyboard shortcuts
        self.root.bind("<Right>", lambda e: self.next_page())
        self.root.bind("<Left>", lambda e: self.previous_page())
        self.root.bind("<Next>", lambda e: self.next_page())  # Page Down
        self.root.bind("<Prior>", lambda e: self.previous_page())  # Page Up
        
    def on_thumb_mousewheel(self, event):
        """Handle mouse wheel scrolling on thumbnails"""
        self.thumb_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        return "break"  # Prevent event propagation
        
    def on_page_entry_return(self, event):
        """Handle Enter key in page entry"""
        self.go_to_page()
        
    def previous_page(self):
        """Go to previous page"""
        if self.current_pdf and self.current_page > 0:
            self.current_page -= 1
            self.page_var.set(str(self.current_page + 1))
            self.display_page()
            
    def next_page(self):
        """Go to next page"""
        if self.current_pdf and self.current_page < self.total_pages - 1:
            self.current_page += 1
            self.page_var.set(str(self.current_page + 1))
            self.display_page()
            
    def update_window_title(self):
        """Update window title with PDF name"""
        if self.current_pdf and self.pdf_document_name:
            self.root.title(f"Albert The Wrench PDF Reader - {self.pdf_document_name}")
        else:
            self.root.title("Albert The Wrench PDF Reader")
        
    def load_pdf(self):
        file_path = filedialog.askopenfilename(
            title="Select PDF File",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")]
        )
        
        if file_path:
            try:
                # Clear caches
                self.thumbnail_images.clear()
                self.page_images.clear()
                
                if self.current_pdf:
                    self.current_pdf.close()
                
                self.current_pdf = fitz.open(file_path)
                self.total_pages = len(self.current_pdf)
                self.pdf_document_name = os.path.basename(file_path)
                
                # Update window title
                self.update_window_title()
                
                # Get saved page position
                self.current_page = self.settings.get(self.pdf_document_name, {}).get('last_page', 0)
                if self.current_page >= self.total_pages:
                    self.current_page = 0
                
                # Update page entry and label
                self.page_var.set(str(self.current_page + 1))
                self.total_pages_label.config(text=f"of {self.total_pages}")
                
                # Load thumbnails in background
                threading.Thread(target=self.load_thumbnails_thread, daemon=True).start()
                
                # Display current page
                self.display_page()
                
                # Update markers dropdown
                self.update_markers_dropdown()
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to load PDF: {str(e)}")
    
    def load_thumbnails_thread(self):
        """Load thumbnails in background thread"""
        if not self.current_pdf:
            return
            
        # Pre-load first few thumbnails immediately
        for page_num in range(min(5, self.total_pages)):
            self.load_single_thumbnail(page_num)
            time.sleep(0.01)  # Small delay to keep UI responsive
        
        # Load remaining thumbnails
        for page_num in range(5, self.total_pages):
            self.load_single_thumbnail(page_num)
    
    def load_single_thumbnail(self, page_num):
        """Load a single thumbnail"""
        try:
            if page_num in self.thumbnail_images:
                return
                
            page = self.current_pdf[page_num]
            pix = page.get_pixmap(matrix=fitz.Matrix(0.15, 0.15))  # Smaller for performance
            img_data = pix.tobytes("ppm")
            
            # Create thumbnail in main thread
            self.root.after(0, self.create_thumbnail, page_num, img_data, pix.width, pix.height)
            self.thumbnail_images[page_num] = img_data
            
        except Exception as e:
            print(f"Error loading thumbnail for page {page_num}: {e}")
    
    def create_thumbnail(self, page_num, img_data, width, height):
        """Create thumbnail in main thread"""
        try:
            # Check if thumbnail frame already exists
            for widget in self.thumb_scrollable_frame.winfo_children():
                if hasattr(widget, 'page_num') and widget.page_num == page_num:
                    return
            
            thumb_frame = ttk.Frame(self.thumb_scrollable_frame, relief="solid", borderwidth=1)
            thumb_frame.page_num = page_num  # Store page number
            thumb_frame.pack(fill=tk.X, padx=2, pady=2)
            
            # Create image from PPM data
            photo = tk.PhotoImage(data=img_data)
            
            label = ttk.Label(thumb_frame, image=photo)
            label.image = photo  # Keep a reference
            label.pack(padx=2, pady=2)
            
            page_label = ttk.Label(thumb_frame, text=f"Page {page_num + 1}")
            page_label.pack(padx=2, pady=2)
            
            # Bind click event
            label.bind("<Button-1>", lambda e, p=page_num: self.thumbnail_click(p))
            page_label.bind("<Button-1>", lambda e, p=page_num: self.thumbnail_click(p))
            thumb_frame.bind("<Button-1>", lambda e, p=page_num: self.thumbnail_click(p))
            
            # Highlight current page
            if page_num == self.current_page:
                thumb_frame.configure(relief="solid", borderwidth=2)
                if self.theme_mode == "dark":
                    thumb_frame.configure(style="SelectedThumb.TFrame")
            
            # Add markers if any
            self.draw_marker_on_thumbnail(thumb_frame, page_num)
            
        except Exception as e:
            print(f"Error creating thumbnail for page {page_num}: {e}")
    
    def draw_marker_on_thumbnail(self, thumb_frame, page_num):
        """Draw marker indicator on thumbnail"""
        if not self.current_pdf:
            return
            
        pdf_name = self.pdf_document_name
        if pdf_name and pdf_name in self.markers:
            for marker in self.markers[pdf_name]:
                if marker['page'] == page_num:
                    # Create marker indicator frame
                    marker_frame = ttk.Frame(thumb_frame)
                    marker_frame.pack(fill=tk.X, padx=2, pady=1)
                    
                    # Color indicator
                    color_indicator = tk.Frame(marker_frame, height=3, bg=marker['color'])
                    color_indicator.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 5))
                    
                    # Marker text (truncated if too long)
                    marker_text = marker['text']
                    if len(marker_text) > 15:
                        marker_text = marker_text[:15] + "..."
                    
                    marker_label = ttk.Label(marker_frame, text=marker_text, font=("Arial", 7))
                    marker_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
                    
                    # Delete button for marker
                    delete_btn = ttk.Button(marker_frame, text="×", width=2,
                                          command=lambda m=marker: self.delete_marker_from_thumbnail(m))
                    delete_btn.pack(side=tk.RIGHT, padx=(2, 0))
                    break
    
    def delete_marker_from_thumbnail(self, marker):
        """Delete marker from thumbnail view"""
        pdf_name = self.pdf_document_name
        if pdf_name in self.markers:
            # Find and remove the marker
            for i, m in enumerate(self.markers[pdf_name]):
                if (m['page'] == marker['page'] and 
                    m['text'] == marker['text'] and 
                    m['color'] == marker['color']):
                    
                    if messagebox.askyesno("Delete Marker", 
                                         f"Are you sure you want to delete the marker '{marker['text']}'?"):
                        del self.markers[pdf_name][i]
                        self.save_markers()
                        self.update_markers_dropdown()
                        self.display_page()  # Refresh main view
                        # Refresh thumbnails - FIXED: Use update_thumbnails_markers instead
                        self.update_thumbnails_markers()
                    break
    
    def refresh_thumbnails(self):
        """Refresh all thumbnails to update marker displays - FIXED VERSION"""
        # Instead of destroying all thumbnails, just update the marker displays
        self.update_thumbnails_markers()
    
    def update_thumbnails_markers(self):
        """Update marker displays on existing thumbnails without recreating them"""
        if not self.current_pdf:
            return
            
        # Clear existing marker frames from all thumbnails
        for widget in self.thumb_scrollable_frame.winfo_children():
            if hasattr(widget, 'page_num'):
                # Find and remove any existing marker frames
                for child in widget.winfo_children():
                    if isinstance(child, ttk.Frame) and len(child.winfo_children()) > 0:
                        # Check if this is a marker frame by looking for color indicator
                        for grandchild in child.winfo_children():
                            if isinstance(grandchild, tk.Frame):
                                child.destroy()
                                break
                
                # Add updated markers
                self.draw_marker_on_thumbnail(widget, widget.page_num)
    
    def thumbnail_click(self, page_num):
        """Handle thumbnail click"""
        self.current_page = page_num
        self.page_var.set(str(page_num + 1))
        self.display_page()
        
        # Update thumbnail highlights
        self.update_thumbnail_highlights()
    
    def update_thumbnail_highlights(self):
        """Update thumbnail highlights to show current page"""
        for widget in self.thumb_scrollable_frame.winfo_children():
            if hasattr(widget, 'page_num'):
                if widget.page_num == self.current_page:
                    widget.configure(relief="solid", borderwidth=2)
                    if self.theme_mode == "dark":
                        widget.configure(style="SelectedThumb.TFrame")
                else:
                    widget.configure(relief="solid", borderwidth=1)
                    widget.configure(style="TFrame")
    
    def display_page(self):
        """Display current page with caching for performance"""
        if not self.current_pdf:
            return
            
        self.canvas.delete("all")
        
        try:
            # Check cache first
            cache_key = f"{self.current_page}_{self.zoom_level}"
            if cache_key in self.page_images:
                # Use cached image
                self.current_image = self.page_images[cache_key]
            else:
                # Render new page
                page = self.current_pdf[self.current_page]
                mat = fitz.Matrix(self.zoom_level, self.zoom_level)
                pix = page.get_pixmap(matrix=mat)
                img_data = pix.tobytes("ppm")
                
                # Create PhotoImage from PPM data
                self.current_image = tk.PhotoImage(data=img_data)
                
                # Cache the image (limit cache size)
                if len(self.page_images) > 10:
                    # Remove oldest entry
                    oldest_key = next(iter(self.page_images))
                    del self.page_images[oldest_key]
                self.page_images[cache_key] = self.current_image
            
            # Add image to canvas
            self.canvas.create_image(0, 0, anchor=tk.NW, image=self.current_image, tags="pdf_image")
            
            # Get image dimensions for scroll region
            image_width = self.current_image.width()
            image_height = self.current_image.height()
            self.canvas.configure(scrollregion=(0, 0, image_width, image_height))
            
            # Draw markers for this page
            self.draw_markers()
            
            # Update thumbnail highlights
            self.update_thumbnail_highlights()
            
            # Save current page
            self.save_settings()
            
        except Exception as e:
            print(f"Error displaying page: {e}")
    
    def draw_markers(self):
        """Draw markers on current page"""
        if not self.current_pdf:
            return
            
        pdf_name = self.pdf_document_name
        if pdf_name in self.markers:
            for i, marker in enumerate(self.markers[pdf_name]):
                if marker['page'] == self.current_page:
                    # Calculate text size to adapt marker
                    temp_text = self.canvas.create_text(0, 0, text=marker['text'], font=("Arial", 10))
                    text_bbox = self.canvas.bbox(temp_text)
                    self.canvas.delete(temp_text)
                    
                    text_width = text_bbox[2] - text_bbox[0] if text_bbox else 60
                    text_height = text_bbox[3] - text_bbox[1] if text_bbox else 20
                    
                    # Marker position (staggered to avoid overlap)
                    x, y = 50 + (i % 3) * 150, 50 + (i // 3) * 80
                    
                    # Create marker with adaptive size
                    padding = 10
                    marker_id = self.canvas.create_rectangle(
                        x - padding, y - padding, 
                        x + text_width + padding, y + text_height + padding,
                        fill=marker['color'], outline='black', width=2, tags=f"marker_{i}"
                    )
                    
                    text_id = self.canvas.create_text(
                        x + text_width/2, y + text_height/2, 
                        text=marker['text'], fill='white', font=("Arial", 10, "bold"),
                        tags=f"marker_text_{i}"
                    )
                    
                    # Delete button for marker
                    btn_id = self.canvas.create_text(
                        x + text_width + padding - 5, y - padding + 5,
                        text="×", fill='white', font=("Arial", 12, "bold"),
                        tags=f"marker_delete_{i}"
                    )
                    
                    # Bind click event to delete button
                    self.canvas.tag_bind(btn_id, "<Button-1>", 
                                       lambda e, m=marker: self.delete_marker_directly(m))
                    
                    # Store marker info for context menu
                    self.canvas.marker_info = getattr(self.canvas, 'marker_info', {})
                    self.canvas.marker_info[marker_id] = {'index': i, 'pdf_name': pdf_name, 'marker_data': marker}
                    self.canvas.marker_info[text_id] = {'index': i, 'pdf_name': pdf_name, 'marker_data': marker}
    
    def delete_marker_directly(self, marker):
        """Delete marker directly from canvas click"""
        pdf_name = self.pdf_document_name
        if pdf_name in self.markers:
            # Find and remove the marker
            for i, m in enumerate(self.markers[pdf_name]):
                if (m['page'] == marker['page'] and 
                    m['text'] == marker['text'] and 
                    m['color'] == marker['color']):
                    
                    if messagebox.askyesno("Delete Marker", 
                                         f"Are you sure you want to delete the marker '{marker['text']}'?"):
                        del self.markers[pdf_name][i]
                        self.save_markers()
                        self.update_markers_dropdown()
                        self.display_page()  # Refresh main view
                        # Refresh thumbnails - FIXED: Use update_thumbnails_markers instead
                        self.update_thumbnails_markers()
                    break
    
    def on_canvas_right_click(self, event):
        """Handle right-click on canvas for marker context menu"""
        # Find clicked item
        item = self.canvas.find_closest(event.x, event.y)
        if item:
            tags = self.canvas.gettags(item[0])
            # Check if it's a marker or marker text
            if any(tag.startswith('marker_') for tag in tags):
                if hasattr(self.canvas, 'marker_info') and item[0] in self.canvas.marker_info:
                    self.current_marker_context = self.canvas.marker_info[item[0]]
                    self.show_marker_context_menu(event.x_root, event.y_root)
    
    def show_marker_context_menu(self, x, y):
        """Show context menu for marker operations"""
        if self.marker_context_menu:
            self.marker_context_menu.destroy()
        
        self.marker_context_menu = tk.Menu(self.root, tearoff=0)
        self.marker_context_menu.add_command(label="Edit Marker", command=self.edit_marker)
        self.marker_context_menu.add_command(label="Delete Marker", command=self.delete_marker)
        self.marker_context_menu.tk_call('tk_popup', self.marker_context_menu, x, y)
    
    def edit_marker(self):
        """Edit selected marker"""
        if self.current_marker_context:
            marker_data = self.current_marker_context['marker_data']
            pdf_name = self.current_marker_context['pdf_name']
            marker_index = self.current_marker_context['index']
            
            self.show_marker_dialog(marker_data, pdf_name, marker_index, edit_mode=True)
    
    def delete_marker(self):
        """Delete selected marker"""
        if self.current_marker_context:
            marker_data = self.current_marker_context['marker_data']
            pdf_name = self.current_marker_context['pdf_name']
            marker_index = self.current_marker_context['index']
            
            if messagebox.askyesno("Delete Marker", f"Are you sure you want to delete the marker '{marker_data['text']}'?"):
                # Remove marker from list
                if pdf_name in self.markers and marker_index < len(self.markers[pdf_name]):
                    del self.markers[pdf_name][marker_index]
                    self.save_markers()
                    self.update_markers_dropdown()
                    self.display_page()  # Refresh to remove marker
                    self.update_thumbnails_markers()  # Refresh thumbnails
    
    def go_to_page(self):
        """Go to specified page"""
        try:
            page_num = int(self.page_var.get()) - 1
            if 0 <= page_num < self.total_pages:
                self.current_page = page_num
                self.display_page()
            else:
                messagebox.showwarning("Warning", f"Page number must be between 1 and {self.total_pages}")
        except ValueError:
            messagebox.showwarning("Warning", "Please enter a valid page number")
    
    def zoom_in(self):
        """Zoom in"""
        self.zoom_level = min(3.0, self.zoom_level * 1.2)
        self.display_page()
    
    def zoom_out(self):
        """Zoom out"""
        self.zoom_level = max(0.5, self.zoom_level / 1.2)
        self.display_page()
    
    def on_ctrl_mousewheel(self, event):
        """Handle Ctrl+Mouse wheel for zooming"""
        if event.delta > 0:
            self.zoom_in()
        else:
            self.zoom_out()
    
    def on_mousewheel(self, event):
        """Handle mouse wheel for scrolling"""
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
    
    def on_canvas_configure(self, event):
        """Handle canvas resize"""
        if hasattr(self, 'current_image'):
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
    
    def add_marker(self):
        """Add new marker"""
        if not self.current_pdf:
            messagebox.showwarning("Warning", "Please load a PDF first")
            return
        self.show_marker_dialog()
    
    def show_marker_dialog(self, existing_marker=None, pdf_name=None, marker_index=None, edit_mode=False):
        """Show marker dialog"""
        marker_dialog = tk.Toplevel(self.root)
        marker_dialog.title("Edit Marker" if edit_mode else "Add Marker")
        marker_dialog.geometry("400x250")
        marker_dialog.transient(self.root)
        marker_dialog.grab_set()
        
        # Apply theme to dialog
        self.apply_theme_to_window(marker_dialog)
        
        # Marker Text
        ttk.Label(marker_dialog, text="Marker Text:").pack(pady=10)
        marker_text = tk.StringVar()
        if existing_marker:
            marker_text.set(existing_marker['text'])
        marker_entry = ttk.Entry(marker_dialog, textvariable=marker_text, width=40)
        marker_entry.pack(pady=5, padx=20, fill=tk.X)
        
        # Marker Color
        ttk.Label(marker_dialog, text="Marker Color:").pack(pady=10)
        color_var = tk.StringVar(value=existing_marker['color'] if existing_marker else "#FF0000")
        
        def choose_color():
            color = colorchooser.askcolor(title="Choose marker color")[1]
            if color:
                color_var.set(color)
        
        color_frame = ttk.Frame(marker_dialog)
        color_frame.pack(pady=5)
        
        color_entry = ttk.Entry(color_frame, textvariable=color_var, width=10)
        color_entry.pack(side=tk.LEFT, padx=5)
        ttk.Button(color_frame, text="Choose Color", command=choose_color).pack(side=tk.LEFT, padx=5)
        
        # Color preview
        color_preview = tk.Frame(marker_dialog, height=20, width=50, relief="solid", borderwidth=1)
        color_preview.pack(pady=5)
        
        def update_color_preview(*args):
            try:
                color_preview.configure(bg=color_var.get())
            except:
                pass
        
        color_var.trace('w', update_color_preview)
        update_color_preview()
        
        def save_marker():
            text = marker_text.get().strip()
            color = color_var.get()
            
            if not text:
                messagebox.showwarning("Warning", "Please enter marker text")
                return
            
            current_pdf_name = pdf_name or self.pdf_document_name
            
            if current_pdf_name not in self.markers:
                self.markers[current_pdf_name] = []
            
            if edit_mode and marker_index is not None:
                # Update existing marker
                self.markers[current_pdf_name][marker_index] = {
                    'page': self.current_page,
                    'text': text,
                    'color': color
                }
            else:
                # Add new marker
                self.markers[current_pdf_name].append({
                    'page': self.current_page,
                    'text': text,
                    'color': color
                })
            
            self.save_markers()
            self.update_markers_dropdown()
            self.display_page()
            # FIXED: Use update_thumbnails_markers instead of refresh_thumbnails
            self.update_thumbnails_markers()
            
            marker_dialog.destroy()
        
        button_frame = ttk.Frame(marker_dialog)
        button_frame.pack(pady=10)
        
        ttk.Button(button_frame, text="Save Marker", command=save_marker).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="Cancel", command=marker_dialog.destroy).pack(side=tk.LEFT, padx=5)
        
        # Set focus to text entry
        marker_entry.focus()
        
        # Bind Enter key to save
        marker_dialog.bind("<Return>", lambda e: save_marker())
    
    def on_marker_selected(self, event):
        """Handle marker selection from dropdown"""
        selected = self.marker_var.get()
        if selected and self.current_pdf:
            pdf_name = self.pdf_document_name
            if pdf_name in self.markers:
                for marker in self.markers[pdf_name]:
                    if f"Page {marker['page'] + 1}: {marker['text']}" == selected:
                        self.current_page = marker['page']
                        self.page_var.set(str(marker['page'] + 1))
                        self.display_page()
                        break
    
    def update_markers_dropdown(self):
        """Update markers dropdown"""
        if not self.current_pdf:
            self.marker_dropdown['values'] = []
            return
            
        pdf_name = self.pdf_document_name
        if pdf_name in self.markers and self.markers[pdf_name]:
            marker_list = [f"Page {marker['page'] + 1}: {marker['text']}" for marker in self.markers[pdf_name]]
            self.marker_dropdown['values'] = marker_list
        else:
            self.marker_dropdown['values'] = []
    
    def toggle_theme(self):
        """Toggle between light and dark themes"""
        self.theme_mode = "dark" if self.theme_mode == "light" else "light"
        self.apply_theme()
        self.save_settings()
    
    def apply_theme(self):
        """Apply current theme"""
        if self.theme_mode == "dark":
            bg_color = "#2b2b2b"
            fg_color = "#ffffff"
            canvas_bg = "#3c3f41"
            entry_bg = "#4b4b4b"
            entry_fg = "#ffffff"
            thumb_selected_bg = "#4b4b4b"
            scrollbar_bg = "#404040"
        else:
            bg_color = "#f0f0f0"
            fg_color = "#000000"
            canvas_bg = "#ffffff"
            entry_bg = "#ffffff"
            entry_fg = "#000000"
            thumb_selected_bg = "#e1e1e1"
            scrollbar_bg = "#d0d0d0"
        
        # Configure styles
        style = ttk.Style()
        
        # Configure main window
        self.root.configure(bg=bg_color)
        self.main_frame.configure(style="Main.TFrame")
        self.left_frame.configure(style="Main.TFrame")
        self.right_frame.configure(style="Main.TFrame")
        self.toolbar_frame.configure(style="Main.TFrame")
        self.pdf_frame.configure(style="Main.TFrame")
        self.thumb_frame.configure(style="Main.TFrame")
        self.thumb_container.configure(style="Main.TFrame")
        
        # Configure canvas
        self.canvas.configure(bg=canvas_bg, highlightbackground=bg_color)
        self.thumb_canvas.configure(bg=bg_color, highlightbackground=bg_color)
        
        # Configure scrollbars - FIXED: Make scrollbars visible
        style.configure("Vertical.TScrollbar", background=scrollbar_bg, troughcolor=bg_color)
        style.configure("Horizontal.TScrollbar", background=scrollbar_bg, troughcolor=bg_color)
        
        self.v_scrollbar.configure(style="Vertical.TScrollbar")
        self.h_scrollbar.configure(style="Horizontal.TScrollbar")
        self.thumb_scrollbar.configure(style="Vertical.TScrollbar")
        
        # Configure entry widgets
        self.page_entry.configure(background=entry_bg, foreground=entry_fg)
        
        # Create style for selected thumbnail
        style.configure("SelectedThumb.TFrame", background=thumb_selected_bg)
        style.configure("Main.TFrame", background=bg_color)
        
        # Apply to all existing widgets
        self.apply_theme_to_window(self.root)
        
        # Redisplay current page to update markers
        if hasattr(self, 'current_page'):
            self.display_page()
    
    def apply_theme_to_window(self, window):
        """Recursively apply theme to all widgets in a window"""
        try:
            bg_color = "#2b2b2b" if self.theme_mode == "dark" else "#f0f0f0"
            fg_color = "#ffffff" if self.theme_mode == "dark" else "#000000"
            canvas_bg = "#3c3f41" if self.theme_mode == "dark" else "white"
            
            # Configure the window itself
            window.configure(bg=bg_color)
            
            # Get all widgets and apply theme
            for widget in window.winfo_children():
                widget_type = widget.winfo_class()
                
                if widget_type in ('TFrame', 'Frame'):
                    widget.configure(bg=bg_color)
                    self.apply_theme_to_window(widget)
                elif widget_type in ('TLabel', 'Label'):
                    widget.configure(background=bg_color, foreground=fg_color)
                elif widget_type in ('TButton', 'Button'):
                    widget.configure(style="TButton")
                elif widget_type in ('TCanvas', 'Canvas'):
                    widget.configure(bg=canvas_bg)
                elif widget_type in ('TEntry', 'Entry'):
                    entry_bg = "#4b4b4b" if self.theme_mode == "dark" else "white"
                    entry_fg = "#ffffff" if self.theme_mode == "dark" else "black"
                    widget.configure(background=entry_bg, foreground=entry_fg, 
                                   insertbackground=fg_color)
                elif widget_type in ('TCombobox', 'Combobox'):
                    widget.configure(style="TCombobox")
        except Exception as e:
            print(f"Theme application error: {e}")
    
    def save_settings(self):
        """Save application settings"""
        settings = {
            'theme': self.theme_mode,
            'show_splash': self.show_splash
        }
        
        # Save current page position if PDF is loaded
        if self.current_pdf and self.pdf_document_name:
            if self.pdf_document_name not in settings:
                settings[self.pdf_document_name] = {}
            settings[self.pdf_document_name]['last_page'] = self.current_page
        
        try:
            with open(os.path.join(self.appdata_path, 'settings.json'), 'w') as f:
                json.dump(settings, f)
        except Exception as e:
            print(f"Error saving settings: {e}")
    
    def load_settings(self):
        """Load application settings"""
        self.settings = {}
        try:
            settings_path = os.path.join(self.appdata_path, 'settings.json')
            if os.path.exists(settings_path):
                with open(settings_path, 'r') as f:
                    self.settings = json.load(f)
                    self.theme_mode = self.settings.get('theme', 'light')
                    self.show_splash = self.settings.get('show_splash', True)
        except Exception as e:
            print(f"Error loading settings: {e}")
    
    def save_markers(self):
        """Save markers to file"""
        try:
            with open(os.path.join(self.appdata_path, 'markers.json'), 'w') as f:
                json.dump(self.markers, f)
        except Exception as e:
            print(f"Error saving markers: {e}")
    
    def load_markers(self):
        """Load markers from file"""
        self.markers = {}
        try:
            markers_path = os.path.join(self.appdata_path, 'markers.json')
            if os.path.exists(markers_path):
                with open(markers_path, 'r') as f:
                    self.markers = json.load(f)
        except Exception as e:
            print(f"Error loading markers: {e}")
    
    def on_closing(self):
        """Handle application closing"""
        self.save_settings()
        if self.current_pdf:
            self.current_pdf.close()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = PDFReader(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()