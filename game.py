import tkinter as tk
from tkinter import scrolledtext, simpledialog, ttk
import json
import requests
import io
import os
from PIL import Image, ImageTk

MAP_FILE = os.path.join('data', 'map.json')
DEFAULT_IMAGE_SIZE = (450, 300)
IMAGE_CACHE = {}
COLORS = {
    'bg': '#1e1e1e',
    'bg_alt': '#2b2b2b',
    'fg': '#e0e0e0',
    'accent': '#88c0d0',
    'success': '#a3be8c',
    'warning': '#ebcb8b',
    'error': '#bf616a',
    'info': '#81a1c1'
}

# --- Class Definitions ---



class Player:
    """Player state: health, inventory, location, and achievements."""
    def __init__(self, start_room_name):
        self.max_health = 100
        self.health = self.max_health
        self.inventory = []
        self.score = 0
        self.current_room_name = start_room_name
        self.achievements = {
            'explorer': {'name': 'Explorer', 'desc': 'Visit 5 different rooms', 'earned': False, 'progress': {start_room_name}},
            'collector': {'name': 'Collector', 'desc': 'Collect 5 different items', 'earned': False, 'progress': set()},
            'puzzle_master': {'name': 'Puzzle Master', 'desc': 'Solve 3 puzzles', 'earned': False, 'progress': 0},
            'conversationalist': {'name': 'Conversationalist', 'desc': 'Talk to 3 different NPCs', 'earned': False, 'progress': set()}
        }
        
    def add_score(self, points):
        self.score += points
        
    def check_achievements(self, game):
        """Check and award earned achievements."""
        achievement_checks = [
            ('explorer', lambda a: len(a['progress']) >= 5, 50),
            ('collector', lambda a: len(a['progress']) >= 5, 50),
            ('puzzle_master', lambda a: a['progress'] >= 3, 100),
            ('conversationalist', lambda a: len(a['progress']) >= 3, 30)
        ]
        
        for key, check, points in achievement_checks:
            achievement = self.achievements[key]
            if not achievement['earned'] and check(achievement):
                achievement['earned'] = True
                self.add_score(points)
                game.display_message(f"🌟 Achievement Unlocked: {achievement['name']}! (+{points} score)", "success")
                game.show_achievement_popup(achievement['name'], achievement['desc'])

    def take_damage(self, amount):
        self.health = max(0, self.health - amount)
        return self.is_alive()

    def heal(self, amount):
        self.health = min(self.max_health, self.health + amount)

    def is_alive(self):
        return self.health > 0

    def has_item(self, item_name):
        return item_name in self.inventory

class Room:
    """Game location with items, NPCs, and state."""
    def __init__(self, name, data):
        self.name = name
        self.data = data
        self.states = {}

    def __getattr__(self, key):
        return self.data.get(key)

    def get_items(self):
        return self.data.get('items', [])

    def add_item(self, item_name):
        self.data.setdefault('items', []).append(item_name)
    
    def remove_item(self, item_name):
        items = self.data.get('items', [])
        if item_name in items:
            items.remove(item_name)
            
    def get_description(self):
        """Get description based on room state."""
        if self.requires_lit and not self.states.get('is_lit'):
            return self.description
        if self.description_lit and self.states.get('is_lit'):
            return self.description_lit
        return self.description

    def is_accessible(self):
        """Check if room contents are visible."""
        return not (self.requires_lit and not self.states.get('is_lit'))

    def get_look_details(self, player):
        """Get contextual look details."""
        look_details = self.data.get('look_details', {})
        if not look_details:
            return None
        if 'if_lit' in look_details and self.states.get('is_lit'):
            return look_details['if_lit']
        if 'if_read' in look_details and self.states.get('read'):
            return look_details['if_read']
        if 'if_has' in look_details:
            required_item = look_details['if_has'].get('item')
            if required_item and required_item in player.inventory:
                return look_details['if_has']['text']
        return look_details.get('default')

    def on_read(self, game):
        """Handle special effects when reading in this room."""
        if 'on_read' not in self.data:
            return
        
        read_data = self.data['on_read']
        self.states['read'] = True
        
        if 'spawn_item' in read_data:
            self.add_item(read_data['spawn_item'])
        if 'message' in read_data:
            game.display_message(read_data['message'], "success")

class Game:
    """The main game engine, managing the GUI, player, and game logic."""
    def __init__(self, root):
        self.root = root
        self.game_over = False
        self._load_game_data()
        self.player = Player(start_room_name='Tavern')
        self._setup_gui()
        self.update_display()

    def _load_game_data(self):
        try:
            with open(MAP_FILE, 'r') as f:
                data = json.load(f)
                self.item_definitions = data.get("items_definitions", {})
                self.rooms = {name: Room(name, room_data) for name, room_data in data["rooms"].items()}
        except (FileNotFoundError, json.JSONDecodeError, KeyError) as e:
            # Create a simple error window without messagebox
            error_window = tk.Toplevel()
            error_window.title("Error")
            error_window.geometry("400x200")
            error_window.configure(bg='#1e1e1e')
            tk.Label(error_window, text=f"❌ Failed to load map file '{MAP_FILE}': {e}", 
                    fg='#bf616a', bg='#1e1e1e', wraplength=350, font=('Helvetica', 11)).pack(pady=50)
            tk.Button(error_window, text="Exit", command=self.root.quit, 
                     bg='#bf616a', fg='#e0e0e0', font=('Helvetica', 12)).pack()
            return

    def _setup_gui(self):
        self.root.title("Py-Venture: The Definitive Quest")
        self.root.geometry("900x750")
        self.root.configure(bg='#2b2b2b')
        main_frame = tk.Frame(self.root, bg='#2b2b2b')
        main_frame.pack(padx=15, pady=10, fill='both', expand=True)
        
        status_frame = tk.Frame(main_frame, bg='#1e1e1e', relief='sunken', bd=1)
        status_frame.pack(fill='x', pady=(0, 10))
        help_icon = tk.Label(status_frame, text="?", font=("Helvetica", 12, "bold"), fg='#88c0d0', bg='#2e3440', width=2, relief='raised', cursor='hand2')
        help_icon.pack(side='left', padx=5, pady=3)
        help_icon.bind('<Button-1>', lambda e: self.show_detailed_help())
        self.location_label = tk.Label(status_frame, text="Location:", font=("Helvetica", 10, "bold"), fg='#e0e0e0', bg='#1e1e1e')
        self.location_label.pack(side='left', padx=10, pady=5)
        self.health_label = tk.Label(status_frame, text="Health:", font=("Helvetica", 10), fg='#ff6b6b', bg='#1e1e1e')
        self.health_label.pack(side='right', padx=10, pady=5)

        image_frame = tk.Frame(main_frame, bg='#1e1e1e', bd=2, relief='solid')
        image_frame.pack(pady=(0, 10))
        self.image_label = tk.Label(image_frame, text="Loading Image...", width=DEFAULT_IMAGE_SIZE[0]//10, height=DEFAULT_IMAGE_SIZE[1]//20, bg='#1e1e1e', fg='#e0e0e0')
        self.image_label.pack(padx=2, pady=2)

        self.display_text = scrolledtext.ScrolledText(main_frame, wrap=tk.WORD, state='disabled', font=("Consolas", 12), bg='#1e1e1e', fg='#e0e0e0', insertbackground='#e0e0e0')
        self.display_text.pack(pady=10, padx=10, fill='both', expand=True)
        self.display_text.tag_config('header', font=('Consolas', 14, 'bold'), justify='center', foreground='#88c0d0')
        self.display_text.tag_config('message', font=('Consolas', 11, 'italic'), foreground='#a3be8c')
        self.display_text.tag_config('success', font=('Consolas', 11, 'italic'), foreground='#a3be8c')
        self.display_text.tag_config('warning', font=('Consolas', 11, 'italic'), foreground='#ebcb8b')
        self.display_text.tag_config('error', font=('Consolas', 11, 'italic'), foreground='#bf616a')

        # Inventory display (no buttons, just status)
        inventory_frame = tk.LabelFrame(main_frame, text="Inventory", font=("Helvetica", 10, "bold"), bg='#1e1e1e', fg='#88c0d0', pady=5)
        inventory_frame.pack(fill='x', padx=10, pady=(0, 10))
        self.inventory_label = tk.Label(inventory_frame, text="🎒 Empty", font=("Helvetica", 10), bg='#1e1e1e', fg='#e0e0e0', padx=5, pady=5)
        self.inventory_label.pack(expand=True, fill='both')

        # Enhanced key bindings info display
        help_frame = tk.LabelFrame(main_frame, text="🎮 Keyboard Controls - Press F1 for Complete Help", 
                                 font=("Helvetica", 9, "bold"), bg='#1e1e1e', fg='#88c0d0')
        help_frame.pack(fill='x', padx=10, pady=(0, 10))
        
        # Create a grid for better organization
        controls_grid = tk.Frame(help_frame, bg='#1e1e1e')
        controls_grid.pack(fill='x', padx=5, pady=5)
        
        # Movement controls
        move_label = tk.Label(controls_grid, text="📍 Move:", font=("Helvetica", 8, "bold"), 
                             bg='#1e1e1e', fg='#81a1c1')
        move_label.grid(row=0, column=0, sticky='w', padx=(0, 5))
        move_keys = tk.Label(controls_grid, text="↑↓←→ W/S", font=("Consolas", 8, "bold"), 
                            bg='#1e1e1e', fg='#a3be8c')
        move_keys.grid(row=0, column=1, sticky='w', padx=(0, 15))
        
        # Action controls
        action_label = tk.Label(controls_grid, text="🎯 Actions:", font=("Helvetica", 8, "bold"), 
                               bg='#1e1e1e', fg='#81a1c1')
        action_label.grid(row=0, column=2, sticky='w', padx=(0, 5))
        action_keys = tk.Label(controls_grid, text="G U T L I", font=("Consolas", 8, "bold"), 
                              bg='#1e1e1e', fg='#ebcb8b')
        action_keys.grid(row=0, column=3, sticky='w', padx=(0, 15))
        
        # System controls
        system_label = tk.Label(controls_grid, text="⚙️ System:", font=("Helvetica", 8, "bold"), 
                               bg='#1e1e1e', fg='#81a1c1')
        system_label.grid(row=0, column=4, sticky='w', padx=(0, 5))
        system_keys = tk.Label(controls_grid, text="R Q F1", font=("Consolas", 8, "bold"), 
                              bg='#1e1e1e', fg='#bf616a')
        system_keys.grid(row=0, column=5, sticky='w')

        # Movement Keys: arrows for cardinal directions; W/S for up/down (no conflicts)
        movement_keys = {
            ('<Up>',): 'north',
            ('<Down>',): 'south',
            ('<Left>',): 'west',
            ('<Right>',): 'east',
            ('w', 'W'): 'up',    # W/W -> up
            ('s', 'S'): 'down',  # S/S -> down
        }
        for keys, direction in movement_keys.items():
            for key in keys:
                # bind with default arg to capture the direction correctly
                self.root.bind(key, lambda e, d=direction: self.move(d))

        # Action Keys
        action_keys = {
            ('g', 'G'): (self.get_item, "Get Item"),
            ('u', 'U'): (self.use_item, "Use Item"),
            ('i', 'I'): (self.show_inventory, "Show Inventory"),
            ('t', 'T'): (self.talk_to_npc, "Talk to NPC"),
            ('l', 'L'): (self.look_around, "Look Around"),
        }
        for keys, (func, _) in action_keys.items():
            for key in keys:
                self.root.bind(key, lambda e, f=func: f())
        
        # Add F1 key for help
        self.root.bind('<F1>', lambda e: self.show_detailed_help())

    # --- Game Logic Methods ---
    def update_display(self):
        if self.game_over: return
        current_room = self.rooms[self.player.current_room_name]
        self.location_label.config(text=f"Location: {current_room.name}")
        health_percent = self.player.health / self.player.max_health
        health_color = '#ff6b6b' if health_percent <= 0.3 else '#ebcb8b' if health_percent <= 0.6 else '#a3be8c'
        self.health_label.config(text=f"♥ {self.player.health}/{self.player.max_health}", fg=health_color)
        self._update_image(current_room.image_url)

        self.display_text.config(state='normal')
        self.display_text.delete(1.0, tk.END)
        self.display_text.insert(tk.END, f"--- {current_room.name} ---\n\n", "header")
        
        # Get the appropriate description based on room state
        description = current_room.get_description()
        self.display_text.insert(tk.END, description + "\n\n")

        # Show available exits upfront so player always knows possible directions
        exits = current_room.exits or {}
        if exits:
            symbol_map = {'north': '↑', 'south': '↓', 'east': '→', 'west': '←', 'up': '⇧', 'down': '⇩'}
            exits_list = [f"{symbol_map.get(d, d[0].upper())} {d.title()}" for d in exits.keys()]
            self.display_text.insert(tk.END, "Available exits: " + ", ".join(exits_list) + "\n\n")
        
        # Show items only if the room is accessible
        if current_room.is_accessible():
            items_here = current_room.get_items()
            if items_here:
                items_text = ", ".join(f"📦 {item}" for item in items_here)
                self.display_text.insert(tk.END, "You see here: " + items_text + "\n")
        elif current_room.requires_lit:
            self.display_text.insert(tk.END, "🌑 It's too dark to see if there's anything here.\n")
            
        if current_room.npc:
            self.display_text.insert(tk.END, f"👤 You see {current_room.npc} here.\n")
        self.display_text.config(state='disabled')
        self.inventory_label.config(text='🎒 ' + (', '.join(self.player.inventory) if self.player.inventory else 'Empty'))



    def restart_game(self):
        """Restarts the game after confirmation."""
        if self._show_confirmation_dialog("Restart Game", "Are you sure you want to restart? All progress will be lost."):
            # Clear all caches and reset game state
            self.game_over = False
            IMAGE_CACHE.clear()
            
            # Reload all game data fresh
            self._load_game_data()
            
            # Create new player in starting room
            self.player = Player(start_room_name='Tavern')
            
            # Update display and notify user
            self.display_message("Game has been restarted.", "info")
            self.update_display()

    def _update_image(self, url):
        photo = None
        # Fallback ASCII art for different room types
        ascii_art = {
            'tavern': "🏠\n ╔══╗\n ║🍺║\n ╚══╝",
            'castle': "🏰\n  ⛪\n ╔═══╗\n ║▣▣▣║\n ╚═══╝", 
            'cave': "🕳️\n ╔═══╗\n ║░░░║\n ║░░░║\n ╚═══╝",
            'library': "📚\n ╔═══╗\n ║📖📖║\n ║📖📖║\n ╚═══╝",
            'tower': "🗼\n   ▲\n  ███\n  ███\n  ███",
            'observatory': "🔭\n  ✨\n ╔═══╗\n ║🌟🌙║\n ╚═══╝",
            'laboratory': "⚗️\n ╔═══╗\n ║🧪🧪║\n ║🔬📜║\n ╚═══╝",
            'chambers': "👑\n ╔═══╗\n ║🛏️👗║\n ║📜💎║\n ╚═══╝"
        }
        
        if url:
            if url in IMAGE_CACHE: 
                photo = IMAGE_CACHE[url]
            else:
                # Try multiple image sources for better reliability
                image_urls = [url]
                # Add backup URLs based on room type
                if 'tavern' in url or 'gDCu7n4' in url:
                    image_urls.extend([
                        "https://picsum.photos/450/300?random=1",
                        "https://via.placeholder.com/450x300/8B4513/FFFFFF?text=Tavern"
                    ])
                elif 'castle' in url or 'Q2f4m6k' in url:
                    image_urls.extend([
                        "https://picsum.photos/450/300?random=2", 
                        "https://via.placeholder.com/450x300/696969/FFFFFF?text=Castle"
                    ])
                elif 'cave' in url or 'sSso82A' in url:
                    image_urls.extend([
                        "https://picsum.photos/450/300?random=3",
                        "https://via.placeholder.com/450x300/2F4F4F/FFFFFF?text=Cave"
                    ])
                elif 'library' in url or 'nJgqKqP' in url:
                    image_urls.extend([
                        "https://picsum.photos/450/300?random=4",
                        "https://via.placeholder.com/450x300/8B4513/FFFFFF?text=Library"
                    ])
                elif 'tower' in url or 'mOCiI3o' in url:
                    image_urls.extend([
                        "https://picsum.photos/450/300?random=5",
                        "https://via.placeholder.com/450x300/708090/FFFFFF?text=Tower"
                    ])
                elif 'observatory' in url or 'L3gO6XQ' in url:
                    image_urls.extend([
                        "https://picsum.photos/450/300?random=6",
                        "https://via.placeholder.com/450x300/191970/FFFFFF?text=Observatory"
                    ])
                elif 'laboratory' in url or 'bX6t4Hj' in url:
                    image_urls.extend([
                        "https://picsum.photos/450/300?random=7",
                        "https://via.placeholder.com/450x300/9932CC/FFFFFF?text=Laboratory"
                    ])
                elif 'chambers' in url or '8Q9j4yW' in url:
                    image_urls.extend([
                        "https://picsum.photos/450/300?random=8",
                        "https://via.placeholder.com/450x300/DAA520/FFFFFF?text=Royal+Chambers"
                    ])
                
                # Try each URL until one works
                for img_url in image_urls:
                    try:
                        resp = requests.get(img_url, timeout=5)
                        resp.raise_for_status()
                        img = Image.open(io.BytesIO(resp.content)).resize(DEFAULT_IMAGE_SIZE, Image.Resampling.LANCZOS)
                        photo = ImageTk.PhotoImage(img)
                        IMAGE_CACHE[url] = photo
                        break
                    except requests.RequestException:
                        continue
                
                if not photo:
                    IMAGE_CACHE[url] = None
        
        if photo: 
            self.image_label.config(image=photo, text='')
            self.image_label.image = photo
        else: 
            # Show ASCII art based on current room
            current_room_name = self.player.current_room_name.lower() if hasattr(self, 'player') else 'castle'
            art_key = next((k for k in ascii_art.keys() if k in current_room_name), 'castle')
            self.image_label.config(image='', text=ascii_art[art_key], font=("Consolas", 10), justify='center')

    def move(self, direction):
        if self.game_over: return
        current_room = self.rooms[self.player.current_room_name]
        exits = current_room.exits or {}
        next_room_name = exits.get(direction)
        if not next_room_name:
            self.display_message("You can't go that way.", "warning")
            return

        next_room = self.rooms.get(next_room_name)
        if next_room and next_room.locked:
            if next_room.name == "King's Chambers":
                self.display_message("The Royal Guard blocks your path. You'll need to find another way past.", "warning")
            else:
                self.display_message(f"The way to {next_room.name} is locked.", "warning")
            return
        
        self.player.current_room_name = next_room_name
        self.player.achievements['explorer']['progress'].add(next_room_name)

        # Unified hazard check - only triggers if room is dark
        if next_room and next_room.hazard and not next_room.states.get('is_lit'):
            self.display_message(next_room.hazard["message"], "error")
            if not self.player.take_damage(next_room.hazard["damage"]):
                self.handle_game_over("You have succumbed to your injuries.")
                return
        self.update_display()
        self.player.check_achievements(self)

    def look_around(self):
        """Show detailed room description in a silent window."""
        if self.game_over: return
        current_room = self.rooms[self.player.current_room_name]
        details = []
        look_details = current_room.get_look_details(self.player)
        if look_details:
            details.append(look_details)
        items = current_room.get_items() if hasattr(current_room, 'get_items') else []
        if items:
            details.append("You see here: " + ", ".join(f"📦 {item}" for item in items))
        if getattr(current_room, 'npc', None):
            details.append(f"👤 {current_room.npc} is here.")
        if hasattr(current_room, 'hazard') and current_room.hazard:
            details.append(f"⚠️ Hazard: {current_room.hazard.get('description', 'Unknown danger')}")
        exits = getattr(current_room, 'exits', {})
        if exits:
            details.append(f"🚪 Exits: {', '.join(d.title() for d in exits.keys())}")
        if not details:
            details.append("You look around but see nothing unusual.")
        self._show_silent_popup(f"Looking Around {current_room.name}", "\n\n".join(details), "info")

    def get_item(self):
        if self.game_over: return
        current_room = self.rooms[self.player.current_room_name]
        
        if not current_room.is_accessible():
            self.display_message("It's too dark to find anything here.", "warning")
            return
            
        items_here = current_room.get_items()
        if not items_here:
            self.display_message("There is nothing here to pick up.", "info")
            return

        chosen = items_here[0] if len(items_here) == 1 else self._choose_item_by_number("Which item do you want to get?", items_here)
        if chosen and chosen in items_here:
            self.player.inventory.append(chosen)
            current_room.remove_item(chosen)
            self.player.achievements['collector']['progress'].add(chosen)
            # Popup + in-game text update
            picked_msg = f"You picked up the {chosen}."
            try: self._show_silent_popup("Item Picked", picked_msg, "success")
            except Exception: pass
            self.display_message(picked_msg, "success")
            self.update_display()
            self.player.check_achievements(self)

    def use_item(self):
        """Handles using items from inventory."""
        if self.game_over or not self.player.inventory: return
        chosen = self._choose_item_by_number("Which item do you want to use?", self.player.inventory)
        if not chosen: return

        current_room = self.rooms[self.player.current_room_name]

        # 1. Check for healing items first
        if chosen in self.item_definitions and "heals" in self.item_definitions[chosen]:
            self.player.heal(self.item_definitions[chosen]["heals"])
            self.player.inventory.remove(chosen)
            msg = f"You use the {chosen} and recover health."
            try: self._show_silent_popup("Used Item", msg, "success")
            except Exception: pass
            self.display_message(msg, "success")
            self.update_display()
            return

        # 2. Check for environmental tools (like the torch)
        # Case-insensitive check for torch
        if chosen.lower() == "torch" and current_room.requires_lit and not current_room.states.get('is_lit'):
            current_room.states['is_lit'] = True
            if chosen in self.player.inventory: self.player.inventory.remove(chosen)
            msg = "You light the torch, illuminating the area. You can now see clearly."
            try: self._show_silent_popup("Torch", msg, "info")
            except Exception: pass
            self.display_message(msg, "success")
            self.update_display()
            return

        # 3. Check for environmental puzzles
        if current_room.environmental_puzzle and current_room.environmental_puzzle.get("item") == chosen:
            puzzle = current_room.environmental_puzzle
            direction = puzzle["unlocks"]
            target_room = puzzle["target_room"]
            current_room.data["exits"][direction] = target_room
            if "description_update" in puzzle:
                current_room.data["description"] = puzzle["description_update"]
            self.player.achievements['puzzle_master']['progress'] += 1
            msg = puzzle.get("message", "You used the item to solve the puzzle.")
            try: self._show_silent_popup("Puzzle Solved", msg, "success")
            except Exception: pass
            self.display_message(msg, "success")
            del current_room.data["environmental_puzzle"]  # Puzzle is one-time use
            self.update_display()
            self.player.check_achievements(self)
            return

        # 4. Check for crafting recipes
        if current_room.crafting:
            ingredients = current_room.crafting["ingredients"]
            if chosen in ingredients and all(item in self.player.inventory for item in ingredients):
                for item in ingredients:
                    if item in self.player.inventory: self.player.inventory.remove(item)
                self.player.inventory.append(current_room.crafting["output"])
                self.player.achievements['puzzle_master']['progress'] += 1
                msg = current_room.crafting.get("message", "You craft the item successfully.")
                try: self._show_silent_popup("Crafting", msg, "success")
                except Exception: pass
                self.display_message(msg, "success")
                del current_room.data["crafting"]  # Crafting is one-time use
                self.update_display()
                self.player.check_achievements(self)
                return

        # 5. Check for winning the game
        if current_room.win_item == chosen:
            win_message = f"You present the {chosen}. You have won with a score of {self.player.score}!"
            if current_room.name == "Observatory":
                self.player.add_score(100)  # Bonus for true ending
                win_message = f"You present the {chosen} to the spirit, fulfilling the true heir's destiny. You have won with a high score of {self.player.score}!"
            self.handle_game_over(win_message, win=True)
            return

        # 6. Check for unlocking doors (including bypassing the Guard)
        for direction, next_room_name in (current_room.exits or {}).items():
            target_room = self.rooms.get(next_room_name)
            # Allow using the appropriate key, or special-case the Invisibility Potion in the Great Hall
            can_unlock = False
            if target_room and target_room.locked:
                # Normal case: the room has a key that matches the chosen item
                if getattr(target_room, 'key', None) == chosen:
                    can_unlock = True
                # Special bypass: Invisibility Potion used in the Great Hall lets you slip past the Royal Guard
                elif (target_room.name == "King's Chambers" and chosen == "Invisibility Potion" and current_room.name == "Great Hall"):
                    can_unlock = True

            if can_unlock:
                target_room.data['locked'] = False
                if chosen in self.player.inventory: self.player.inventory.remove(chosen)
                self.player.achievements['puzzle_master']['progress'] += 1
                # Custom message for guard bypass
                if target_room.name == "King's Chambers" and chosen == "Invisibility Potion":
                    msg = "You drink the potion and feel your body fade from sight. The guard remains vigilant, unaware as you slip past him into the shadows."
                else:
                    msg = f"You use the {chosen} to unlock the way to {target_room.name}."
                try: self._show_silent_popup("Unlocked", msg, "success")
                except Exception: pass
                self.display_message(msg, "success")
                self.update_display()
                self.player.check_achievements(self)
                return

        # 7. If nothing else worked, the item can't be used here
        msg = f"You can't use the {chosen} here."
        try: self._show_silent_popup("Can't Use Item", msg, "warning")
        except Exception: pass
        self.display_message(msg, "warning")

    def drop_item(self):
        if self.game_over or not self.player.inventory: return
        chosen = self._choose_item_by_number("Which item do you want to drop?", self.player.inventory)
        if chosen:
            self.player.inventory.remove(chosen)
            self.rooms[self.player.current_room_name].add_item(chosen)
            self.display_message(f"You drop the {chosen}.", "info")
            self.update_display()
    
    def _choose_item_by_number(self, prompt, item_list):
        """Show dialog to select item from list."""
        if not item_list:
            return None
        if len(item_list) == 1:
            return item_list[0]
        item_text = "\n".join(f"{i+1}. {item}" for i, item in enumerate(item_list))
        choice = simpledialog.askinteger("Choose Item", f"{prompt}\n\n{item_text}\n\nEnter number:")
        return item_list[choice - 1] if choice and 1 <= choice <= len(item_list) else None

    def talk_to_npc(self):
        current_room = self.rooms[self.player.current_room_name]
        npc_name = current_room.npc
        if not npc_name:
            self.display_message("There's no one to talk to here.", "info")
            return

        self.player.achievements['conversationalist']['progress'].add(npc_name)
        if current_room.quiz and not current_room.quiz.get('solved'):
            quiz = current_room.quiz
            answer = simpledialog.askstring("Riddle", f"{npc_name} asks:\n\n{quiz['question']}")
            if answer and answer.lower().strip() == quiz['answer'].lower():
                self.player.achievements['puzzle_master']['progress'] += 1
                solved_msg = quiz.get('solved_dialogue', 'You have solved the riddle.')
                try: self._show_silent_popup("Correct", solved_msg, "success")
                except Exception: pass
                self.display_message(f"Correct! {solved_msg}", "success")
                current_room.add_item(quiz['reward'])
                quiz['solved'] = True
            else:
                try: self._show_silent_popup("Incorrect", "That is not the correct answer. Ponder it and return.", "warning")
                except Exception: pass
                self.display_message("That is not the correct answer. Ponder it and return.", "warning")
        else:
            dialogue = current_room.quiz.get('solved_dialogue', current_room.dialogue) if current_room.quiz else current_room.dialogue
            try: self._show_silent_popup(npc_name, dialogue, "info")
            except Exception: pass
            self.display_message(f"{npc_name} says: \"{dialogue}\"", "info")

        # Handle on_read trigger for items like the King's Diary
        if hasattr(current_room, 'on_read') and callable(current_room.on_read) and not current_room.states.get('read'):
            # Room.on_read will set 'read' state and trigger effects
            current_room.on_read(self)
        
        self.update_display()
        self.player.check_achievements(self)

    def handle_game_over(self, message, win=False):
        self.game_over = True
        self.display_message(message, "success" if win else "error")
        if win: 
            self._show_silent_popup("🎉 Congratulations! 🎉", message, "success")
        else: 
            self._show_silent_popup("Game Over", message, "error")
    
    def display_message(self, message, message_type="info"):
        """Display message in text area with icon."""
        self.display_text.config(state='normal')
        if self.display_text.get("1.0", tk.END).strip():
            self.display_text.insert(tk.END, "\n")
        icons = {"info": "ℹ️", "success": "✨", "warning": "⚠️", "error": "❌"}
        self.display_text.insert(tk.END, f"{icons.get(message_type, '>>')} ", message_type)
        self.display_text.insert(tk.END, message, message_type)
        self.display_text.yview(tk.END)
        self.display_text.config(state='disabled')



    def look_around(self):
        """Show detailed room description in a larger scrollable window."""
        if self.game_over: return
        current_room = self.rooms[self.player.current_room_name]
        details = []
        look_details = current_room.get_look_details(self.player)
        if look_details:
            details.append(look_details)
        items = current_room.get_items() if hasattr(current_room, 'get_items') else []
        if items:
            details.append("You see here: " + ", ".join(f"📦 {item}" for item in items))
        if getattr(current_room, 'npc', None):
            details.append(f"👤 {current_room.npc} is here.")
        if hasattr(current_room, 'hazard') and current_room.hazard:
            details.append(f"⚠️ Hazard: {current_room.hazard.get('description', 'Unknown danger')}")
        exits = getattr(current_room, 'exits', {})
        if exits:
            details.append(f"🚪 Exits: {', '.join(d.title() for d in exits.keys())}")
        if not details:
            details.append("You look around but see nothing unusual.")
        
        # Create larger custom window with scrollable text
        self._disable_system_sounds()
        popup = tk.Toplevel(self.root)
        popup.title(f"Looking Around {current_room.name}")
        popup.geometry("600x450")
        popup.configure(bg='#1e1e1e')
        popup.resizable(True, True)
        popup.transient(self.root)
        popup.grab_set()
        
        main_frame = tk.Frame(popup, bg='#1e1e1e', padx=15, pady=15)
        main_frame.pack(fill='both', expand=True)
        
        # Title
        title_label = tk.Label(main_frame, text=f"🔍 {current_room.name}", 
                              font=('Helvetica', 16, 'bold'), fg='#88c0d0', bg='#1e1e1e')
        title_label.pack(pady=(0, 10))
        
        # Scrollable text area
        text_frame = tk.Frame(main_frame, bg='#2b2b2b')
        text_frame.pack(fill='both', expand=True, pady=(0, 10))
        
        text_widget = tk.Text(text_frame, wrap='word', bg='#2b2b2b', fg='#e0e0e0',
                             font=('Helvetica', 11), relief='flat', padx=15, pady=15)
        scrollbar = tk.Scrollbar(text_frame, orient='vertical', command=text_widget.yview)
        text_widget.configure(yscrollcommand=scrollbar.set)
        
        text_widget.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')
        
        # Insert content
        text_widget.insert('1.0', "\n\n".join(details))
        text_widget.config(state='disabled')
        
        # Close button
        close_button = tk.Button(main_frame, text="Close", command=popup.destroy,
                                bg='#4c566a', fg='#e0e0e0', font=('Helvetica', 12, 'bold'),
                                padx=30, pady=10, relief='raised', cursor='hand2')
        close_button.pack()

    def show_inventory(self):
        """Show player inventory in popup."""
        if not self.player.inventory:
            self._show_silent_popup("Inventory", "Your inventory is empty.", "info")
        else:
            item_text = "\n".join(f"• {item}" for item in self.player.inventory)
            self._show_silent_popup("Inventory", f"You are carrying:\n\n{item_text}", "info")

    def quit_game(self):
        """Quit the game with confirmation."""
        if self._show_confirmation_dialog("Quit Game", "Are you sure you want to quit?"):
            self.root.destroy()

    def restart_game(self):
        """Restart the game with confirmation."""
        if self._show_confirmation_dialog("Restart Game", "Are you sure you want to restart? All progress will be lost."):
            self.game_over = False
            self._load_game_data()
            self.player = Player(start_room_name='Tavern')
            IMAGE_CACHE.clear()
            self.display_message("Game has been restarted.", "info")
            self.update_display()

    def show_detailed_help(self):
        # Disable system sounds temporarily
        self._disable_system_sounds()
        
        # Create custom help window
        help_window = tk.Toplevel(self.root)
        help_window.title("🏰 Castle Adventure - Complete Guide")
        help_window.geometry("800x600")
        help_window.configure(bg='#1e1e1e')
        help_window.resizable(True, True)
        
        # Center the window
        help_window.transient(self.root)
        help_window.grab_set()
        
        # Create notebook for tabs
        notebook = ttk.Notebook(help_window)
        notebook.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Configure style for dark theme
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('TNotebook', background='#1e1e1e', borderwidth=0)
        style.configure('TNotebook.Tab', background='#3b4252', foreground='#e0e0e0', 
                       padding=[12, 8], font=('Helvetica', 10, 'bold'))
        style.map('TNotebook.Tab', background=[('selected', '#4c566a')])
        
        # Tab 1: Controls
        controls_frame = tk.Frame(notebook, bg='#1e1e1e')
        notebook.add(controls_frame, text="🎮 Controls")
        
        controls_text = tk.Text(controls_frame, wrap='word', bg='#2b2b2b', fg='#e0e0e0',
                               font=('Consolas', 11), relief='flat', padx=20, pady=20)
        controls_scrollbar = tk.Scrollbar(controls_frame, orient='vertical', command=controls_text.yview)
        controls_text.configure(yscrollcommand=controls_scrollbar.set)
        
        controls_content = """🎮 KEYBOARD CONTROLS

📍 MOVEMENT
  ↑ ↓ ← →    Arrow Keys - Move North/South/East/West
  W / S      Up and Down levels (stairs, elevators, etc.)

🎯 ACTIONS
  G          Get/Pick up items
  U          Use items from inventory
  T          Talk to NPCs
  L          Look around for details
  I          Open inventory

⚙️  SYSTEM
  R          Restart game
  Q          Quit game
  F1         Show this help window

💡 TIPS
• Use the Look command (L) to get detailed descriptions
• Some rooms have hidden secrets - explore thoroughly!
• Talk to all NPCs - they might have valuable information
• Check your inventory regularly with (I)
• Save important items - you never know when you'll need them
"""
        
        controls_text.insert('1.0', controls_content)
        controls_text.config(state='disabled')
        controls_text.pack(side='left', fill='both', expand=True)
        controls_scrollbar.pack(side='right', fill='y')
        
        # Tab 2: Game Story & Objectives
        story_frame = tk.Frame(notebook, bg='#1e1e1e')
        notebook.add(story_frame, text="📖 Story")
        
        story_text = tk.Text(story_frame, wrap='word', bg='#2b2b2b', fg='#e0e0e0',
                            font=('Georgia', 11), relief='flat', padx=20, pady=20)
        story_scrollbar = tk.Scrollbar(story_frame, orient='vertical', command=story_text.yview)
        story_text.configure(yscrollcommand=story_scrollbar.set)
        
        story_content = """📖 THE LEGEND OF THE GOLDEN CROWN

🏰 Welcome to Castle Adventure, brave explorer!

You find yourself in a mysterious castle where an ancient prophecy awaits fulfillment. 
Long ago, a powerful Golden Crown was hidden within these walls, protected by puzzles, 
guardians, and magical barriers.

🎯 YOUR QUEST
Your mission is to explore the castle, solve its mysteries, and recover the legendary 
Golden Crown. But beware - the castle is full of dangers and challenges that will 
test your wit and courage.

🗝️ KEY OBJECTIVES
• Explore all areas of the castle
• Collect useful items and tools
• Solve puzzles and riddles
• Talk to NPCs for clues and assistance
• Overcome obstacles and guardians
• Find the Golden Crown
• Fulfill the ancient prophecy

⚡ SPECIAL MECHANICS
• Some areas require specific items to access
• Certain NPCs will only help if you prove yourself
• Hidden passages may be revealed through exploration
• Your choices and actions affect the story's outcome

🌟 The fate of the kingdom rests in your hands!
"""
        
        story_text.insert('1.0', story_content)
        story_text.config(state='disabled')
        story_text.pack(side='left', fill='both', expand=True)
        story_scrollbar.pack(side='right', fill='y')
        
        # Tab 3: Items & Objects
        items_frame = tk.Frame(notebook, bg='#1e1e1e')
        notebook.add(items_frame, text="🎒 Items")
        
        items_text = tk.Text(items_frame, wrap='word', bg='#2b2b2b', fg='#e0e0e0',
                            font=('Helvetica', 10), relief='flat', padx=20, pady=20)
        items_scrollbar = tk.Scrollbar(items_frame, orient='vertical', command=items_text.yview)
        items_text.configure(yscrollcommand=items_scrollbar.set)
        
        items_content = """🎒 ITEMS & OBJECTS

🗝️ KEYS & ACCESS ITEMS
• Rusty Key - Opens old castle doors and gates
• Royal Decree - Grants access to restricted royal areas
• Ancient Scroll - Contains magical writings and spells

🧪 POTIONS & CONSUMABLES
• Healing Potion - Restores health when injured
• Invisibility Potion - Makes you temporarily invisible to guards

🔦 TOOLS & EQUIPMENT
• Torch - Illuminates dark areas and reveals hidden details
• Various other tools for specific puzzles

👑 LEGENDARY ITEMS
• Golden Crown - The ultimate treasure you seek!

💡 ITEM USAGE TIPS
• Examine items carefully - their descriptions contain important clues
• Some items work together to create powerful combinations
• Don't use consumables unless necessary - they're often limited
• Key items are usually required for specific locations or NPCs
• Store important items safely - losing them could end your quest

🔍 HIDDEN ITEMS
Some items are well-hidden and require thorough exploration:
• Check behind furniture and decorations
• Look for suspicious wall markings
• Talk to NPCs - they might give you items as rewards
• Solve puzzles to unlock treasure chests
"""
        
        items_text.insert('1.0', items_content)
        items_text.config(state='disabled')
        items_text.pack(side='left', fill='both', expand=True)
        items_scrollbar.pack(side='right', fill='y')
        
        # Tab 4: Achievements
        achievements_frame = tk.Frame(notebook, bg='#1e1e1e')
        notebook.add(achievements_frame, text="🏆 Achievements")
        
        achievements_text = tk.Text(achievements_frame, wrap='word', bg='#2b2b2b', fg='#e0e0e0',
                                   font=('Helvetica', 10), relief='flat', padx=20, pady=20)
        achievements_scrollbar = tk.Scrollbar(achievements_frame, orient='vertical', command=achievements_text.yview)
        achievements_text.configure(yscrollcommand=achievements_scrollbar.set)
        
        # Get current achievement status and player stats
        earned_count = sum(1 for ach in self.player.achievements.values() if ach['earned'])
        total_count = len(self.player.achievements)
        
        # Player statistics header
        achievements_content = f"""🏆 ACHIEVEMENTS & PROGRESS ({earned_count}/{total_count} Unlocked)

📊 CURRENT STATISTICS
• Health: {self.player.health}/{self.player.max_health} HP
• Score: {self.player.score} points
• Current Location: {self.player.current_room_name}
• Items in Inventory: {len(self.player.inventory)}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

"""
        
        # Add each achievement with status
        for key, achievement in self.player.achievements.items():
            status = "✅ UNLOCKED" if achievement['earned'] else "🔒 Locked"
            progress_info = ""
            
            if key == 'explorer':
                current_rooms = len(achievement['progress'])
                progress_info = f" ({current_rooms}/5 rooms visited)"
            elif key == 'collector':
                current_items = len(achievement['progress'])
                progress_info = f" ({current_items}/5 items collected)"
            elif key == 'puzzle_master':
                current_puzzles = achievement['progress']
                progress_info = f" ({current_puzzles}/3 puzzles solved)"
            elif key == 'conversationalist':
                current_npcs = len(achievement['progress'])
                progress_info = f" ({current_npcs}/3 NPCs talked to)"
            
            achievements_content += f"""🌟 {achievement['name']} {status}
   {achievement['desc']}{progress_info}
   Reward: Points boost when unlocked

"""
        
        achievements_content += """
💫 ACHIEVEMENT TIPS
• Explore thoroughly to unlock the Explorer achievement
• Pick up every item you find for the Collector achievement
• Talk to every NPC you encounter
• Look for puzzles and interactive elements

🎯 COMPLETION REWARDS
Unlocking all achievements may reveal special endings or bonus content!
"""
        
        achievements_text.insert('1.0', achievements_content)
        achievements_text.config(state='disabled')
        achievements_text.pack(side='left', fill='both', expand=True)
        achievements_scrollbar.pack(side='right', fill='y')
        
        # Tab 5: Tips & Tricks
        tips_frame = tk.Frame(notebook, bg='#1e1e1e')
        notebook.add(tips_frame, text="💡 Tips")
        
        tips_text = tk.Text(tips_frame, wrap='word', bg='#2b2b2b', fg='#e0e0e0',
                           font=('Helvetica', 10), relief='flat', padx=20, pady=20)
        tips_scrollbar = tk.Scrollbar(tips_frame, orient='vertical', command=tips_text.yview)
        tips_text.configure(yscrollcommand=tips_scrollbar.set)
        
        tips_content = """💡 EXPERT TIPS & STRATEGIES

🗺️ EXPLORATION
• Visit every room - some contain crucial items or clues
• Use the Look command (L) in every location for hidden details
• Check all directions - some exits aren't immediately obvious
• Return to previous areas after getting new items

🎯 PUZZLE SOLVING
• Read all text carefully - clues are often hidden in descriptions
• Talk to NPCs multiple times - they may give different information
• Some puzzles require specific items to solve
• Don't be afraid to experiment with item combinations

⚔️ DEALING WITH OBSTACLES
• Guards and barriers often have specific weaknesses
• The Invisibility Potion can bypass certain guardians
• Some NPCs provide items that help overcome challenges
• Keys and special items open new paths

🎒 INVENTORY MANAGEMENT
• Don't drop important items unless absolutely necessary
• Some items are one-use only - save them for the right moment
• Carry healing potions for emergencies
• Check item descriptions for usage hints

🏆 ACHIEVEMENT HUNTING
• Talk to every NPC you encounter
• Collect every item you find (even if you don't need it immediately)
• Explore every accessible room
• Look for puzzles and interactive elements

⚡ ADVANCED STRATEGIES
• Some rooms have multiple solutions to the same problem
• NPCs may react differently based on your current items
• Certain areas become accessible only after specific actions
• The game remembers your choices - some have lasting consequences

🎭 ROLE-PLAYING
• Try different approaches to the same situation
• Your inventory affects available dialogue options
• Some NPCs respond better to certain "character types"
• Immerse yourself in the castle's atmosphere and lore!
"""
        
        tips_text.insert('1.0', tips_content)
        tips_text.config(state='disabled')
        tips_text.pack(side='left', fill='both', expand=True)
        tips_scrollbar.pack(side='right', fill='y')
        
        # Tab 6: Quick Reference
        reference_frame = tk.Frame(notebook, bg='#1e1e1e')
        notebook.add(reference_frame, text="📋 Quick Ref")
        
        # Create a grid layout for quick reference
        ref_main = tk.Frame(reference_frame, bg='#1e1e1e', padx=20, pady=20)
        ref_main.pack(fill='both', expand=True)
        
        # Left column - Controls
        left_frame = tk.Frame(ref_main, bg='#2b2b2b', relief='raised', borderwidth=2)
        left_frame.pack(side='left', fill='both', expand=True, padx=(0, 10))
        
        tk.Label(left_frame, text="🎮 CONTROLS", font=('Helvetica', 12, 'bold'), 
                fg='#88c0d0', bg='#2b2b2b').pack(pady=10)
        
        controls_ref = [
            "↑↓←→  Move North/South/East/West",
            "W/S    Go Up/Down levels", 
            "G      Get items",
            "U      Use items",
            "T      Talk to NPCs",
            "L      Look around",
            "I      Show inventory",
            "R      Restart game",
            "Q      Quit game",
            "F1     Show this help"
        ]
        
        for control in controls_ref:
            tk.Label(left_frame, text=control, font=('Consolas', 10), 
                    fg='#e0e0e0', bg='#2b2b2b', anchor='w').pack(fill='x', padx=10, pady=2)
        
        # Right column - Quick Tips
        right_frame = tk.Frame(ref_main, bg='#2b2b2b', relief='raised', borderwidth=2)
        right_frame.pack(side='right', fill='both', expand=True, padx=(10, 0))
        
        tk.Label(right_frame, text="💡 QUICK TIPS", font=('Helvetica', 12, 'bold'), 
                fg='#ebcb8b', bg='#2b2b2b').pack(pady=10)
        
        quick_tips = [
            "🗝️ Keep important keys safe",
            "🧪 Save potions for emergencies", 
            "👥 Talk to all NPCs for clues",
            "🔍 Use Look (L) in every room",
            "📦 Pick up everything you find",
            "🚪 Check all exits thoroughly",
            "🏆 Complete achievements for points",
            "💾 Your progress saves automatically",
            "🎯 The Golden Crown is your goal",
            "⚡ Some items work together"
        ]
        
        for tip in quick_tips:
            tk.Label(right_frame, text=tip, font=('Helvetica', 10), 
                    fg='#e0e0e0', bg='#2b2b2b', anchor='w').pack(fill='x', padx=10, pady=2)
        
        # Bottom frame with buttons and info
        bottom_frame = tk.Frame(help_window, bg='#1e1e1e')
        bottom_frame.pack(fill='x', padx=10, pady=5)
        
        # Version info
        version_label = tk.Label(bottom_frame, text="🏰 Castle Adventure v2.0 - Enhanced Edition", 
                                font=('Helvetica', 9, 'italic'), fg='#81a1c1', bg='#1e1e1e')
        version_label.pack(side='left')
        
        # Close button
        close_button = tk.Button(bottom_frame, text="✖ Close Help", command=help_window.destroy,
                                bg='#bf616a', fg='#e0e0e0', font=('Helvetica', 11, 'bold'),
                                padx=15, pady=8, relief='raised', cursor='hand2')
        close_button.pack(side='right')
        
        # Restore sounds when window closes
        help_window.protocol("WM_DELETE_WINDOW", lambda: self._restore_system_sounds_and_close(help_window))
    
    def _disable_system_sounds(self):
        """Disable system sounds for popups"""
        try:
            if os.name == 'nt':  # Windows
                import winsound
                # Store original setting and disable
                self._original_sound_setting = True  # Assume it was enabled
                winsound.PlaySound(None, winsound.SND_PURGE)
        except ImportError:
            pass  # Not on Windows or winsound not available
    
    def _restore_system_sounds_and_close(self, window):
        """Restore system sounds and close the window"""
        window.destroy()
        # Note: System sounds will naturally restore when the application closes or
        # when the next system event occurs
    
    def _show_silent_popup(self, title, message, popup_type="info"):
        """Show a custom popup without system sounds"""
        self._disable_system_sounds()
        
        popup = tk.Toplevel(self.root)
        popup.title(title)
        popup.geometry("400x250")
        popup.configure(bg='#1e1e1e')
        popup.resizable(False, False)
        
        # Center the popup
        popup.transient(self.root)
        popup.grab_set()
        
        main_frame = tk.Frame(popup, bg='#1e1e1e', padx=20, pady=20)
        main_frame.pack(fill='both', expand=True)
        
        # Icon based on popup type
        icon_map = {"info": "ℹ️", "warning": "⚠️", "error": "❌", "success": "✅"}
        icon = icon_map.get(popup_type, "ℹ️")
        
        # Title with icon
        title_label = tk.Label(main_frame, text=f"{icon} {title}", 
                              font=('Helvetica', 14, 'bold'), fg='#88c0d0', bg='#1e1e1e')
        title_label.pack(pady=(0, 15))
        
        # Message
        msg_label = tk.Label(main_frame, text=message, font=('Helvetica', 11), 
                            fg='#e0e0e0', bg='#1e1e1e', wraplength=350, justify='center')
        msg_label.pack(pady=(0, 20))
        
        # Close button
        close_button = tk.Button(main_frame, text="OK", command=popup.destroy,
                                bg='#4c566a', fg='#e0e0e0', font=('Helvetica', 12, 'bold'),
                                padx=20, pady=8, relief='raised', cursor='hand2')
        close_button.pack()
        
        return popup
    
    def _show_confirmation_dialog(self, title, message):
        """Show a custom confirmation dialog without system sounds"""
        self._disable_system_sounds()
        
        result = {'confirmed': False}
        
        dialog = tk.Toplevel(self.root)
        dialog.title(title)
        dialog.geometry("400x200")
        dialog.configure(bg='#1e1e1e')
        dialog.resizable(False, False)
        
        # Center the dialog
        dialog.transient(self.root)
        dialog.grab_set()
        
        main_frame = tk.Frame(dialog, bg='#1e1e1e', padx=20, pady=20)
        main_frame.pack(fill='both', expand=True)
        
        # Title
        title_label = tk.Label(main_frame, text=f"❓ {title}", 
                              font=('Helvetica', 14, 'bold'), fg='#ebcb8b', bg='#1e1e1e')
        title_label.pack(pady=(0, 15))
        
        # Message
        msg_label = tk.Label(main_frame, text=message, font=('Helvetica', 11), 
                            fg='#e0e0e0', bg='#1e1e1e', wraplength=350, justify='center')
        msg_label.pack(pady=(0, 20))
        
        # Button frame
        button_frame = tk.Frame(main_frame, bg='#1e1e1e')
        button_frame.pack()
        
        def on_yes():
            result['confirmed'] = True
            dialog.destroy()
            
        def on_no():
            result['confirmed'] = False
            dialog.destroy()
        
        # Yes button
        yes_button = tk.Button(button_frame, text="Yes", command=on_yes,
                              bg='#a3be8c', fg='#2e3440', font=('Helvetica', 11, 'bold'),
                              padx=20, pady=6, relief='raised', cursor='hand2')
        yes_button.pack(side='left', padx=(0, 10))
        
        # No button
        no_button = tk.Button(button_frame, text="No", command=on_no,
                             bg='#bf616a', fg='#e0e0e0', font=('Helvetica', 11, 'bold'),
                             padx=20, pady=6, relief='raised', cursor='hand2')
        no_button.pack(side='left')
        
        # Wait for dialog to close
        dialog.wait_window()
        return result['confirmed']
    


    def show_achievement_popup(self, name, desc):
        self._disable_system_sounds()
        
        # Create custom achievement popup
        popup = tk.Toplevel(self.root)
        popup.title("Achievement Unlocked!")
        popup.geometry("400x300")
        popup.configure(bg='#1e1e1e')
        popup.resizable(False, False)
        
        # Center the popup
        popup.transient(self.root)
        popup.grab_set()
        
        # Achievement content
        main_frame = tk.Frame(popup, bg='#1e1e1e', padx=20, pady=20)
        main_frame.pack(fill='both', expand=True)
        
        # Title with animation effect
        title_label = tk.Label(main_frame, text="🎉 ACHIEVEMENT UNLOCKED! 🎉", 
                              font=('Helvetica', 16, 'bold'), fg='#ffd700', bg='#1e1e1e')
        title_label.pack(pady=(0, 20))
        
        # Achievement name
        name_label = tk.Label(main_frame, text=f"🌟 {name} 🌟", 
                             font=('Helvetica', 14, 'bold'), fg='#88c0d0', bg='#1e1e1e')
        name_label.pack(pady=(0, 10))
        
        # Achievement description
        desc_label = tk.Label(main_frame, text=desc, font=('Helvetica', 11), 
                             fg='#e0e0e0', bg='#1e1e1e', wraplength=350, justify='center')
        desc_label.pack(pady=(0, 20))
        
        # Close button
        close_button = tk.Button(main_frame, text="Awesome!", command=popup.destroy,
                                bg='#4c566a', fg='#e0e0e0', font=('Helvetica', 12, 'bold'),
                                padx=20, pady=8, relief='raised', cursor='hand2')
        close_button.pack()
        
        # Auto-close after 5 seconds
        popup.after(5000, popup.destroy)
    
    def restart_game(self):
        """Restart the game with confirmation."""
        if self._show_confirmation_dialog("Restart Game", "Are you sure you want to restart? All progress will be lost."):
            self.game_over = False
            self._load_game_data()
            self.player = Player(start_room_name='Tavern')
            IMAGE_CACHE.clear()
            self.display_message("Game has been restarted.", "info")
            self.update_display()

if __name__ == "__main__":
    root = tk.Tk()
    app = Game(root)
    root.mainloop()