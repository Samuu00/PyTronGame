# pyrefly: ignore [missing-import]
import pygame
import random
import concurrent.futures
from src.core.config import (
    CELL_SIZE, COLS, ROWS, C_BG, C_GRID, C_BORDER, C_TEXT, 
    PLAYER_COLORS, AGENT_TIMEOUT, UP, DOWN, LEFT, RIGHT, HUD_HEIGHT
)

W = COLS * CELL_SIZE
H = ROWS * CELL_SIZE

def in_bounds(pos):
    return 0 <= pos[0] < COLS and 0 <= pos[1] < ROWS

class Bike:
    def __init__(self, player_id, start_pos, start_dir, colors, agent):
        self.player_id = player_id
        self.head = start_pos
        self.dir = start_dir
        self.trail = {start_pos}
        self.trail_list = [start_pos]
        self.color, self.head_color = colors
        self.agent = agent
        self.alive = True

    def get_next_move(self, game_state):
        if not self.alive:
            return self.dir
        
        try:
            new_dir = self.agent.get_move(game_state)
            # Basic validation: cannot reverse direction
            if (new_dir[0] == -self.dir[0] and new_dir[1] == -self.dir[1]):
                return self.dir
            return new_dir
        except Exception as e:
            print(f"Error from agent {self.player_id}: {e}")
            return self.dir

    def step(self, next_dir, all_blocked_cells, other_heads):
        if not self.alive:
            return

        self.dir = next_dir
        nxt = (self.head[0] + self.dir[0], self.head[1] + self.dir[1])

        # Collision detection
        if not in_bounds(nxt) or nxt in all_blocked_cells or nxt in other_heads:
            self.alive = False
            self.trail.clear()
            self.trail_list.clear()
            return

        self.head = nxt
        self.trail.add(nxt)
        self.trail_list.append(nxt)

class TronGame:
    def __init__(self, agents):
        self.agents = agents
        self.bikes = []
        
        # Generate dynamic, symmetric starting positions and directions
        x_offset = random.randint(5, COLS // 2 - 5)
        y_offset = random.randint(5, ROWS // 2 - 5)

        dir0 = random.choice([UP, DOWN, LEFT, RIGHT])
        dir1 = (-dir0[0], dir0[1])
        dir2 = (dir0[0], -dir0[1])
        dir3 = (-dir0[0], -dir0[1])

        starts = [
            ((x_offset, y_offset), dir0),
            ((COLS - 1 - x_offset, y_offset), dir1),
            ((x_offset, ROWS - 1 - y_offset), dir2),
            ((COLS - 1 - x_offset, ROWS - 1 - y_offset), dir3),
        ]

        random.shuffle(starts)

        for i, agent in enumerate(agents):
            pos, direction = starts[i]
            self.bikes.append(Bike(i, pos, direction, PLAYER_COLORS[i], agent))

        self.done = False
        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=len(agents))

    def get_game_state(self, current_player_id):
        players_info = {}
        for bike in self.bikes:
            players_info[bike.player_id] = {
                'head': bike.head,
                'dir': bike.dir,
                'trail': bike.trail,
                'alive': bike.alive
            }
        
        return {
            'board_size': (COLS, ROWS),
            'players': players_info,
            'me': current_player_id
        }

    def update(self):
        if self.done:
            return

        # 1. Collect current states
        current_states = {bike.player_id: self.get_game_state(bike.player_id) for bike in self.bikes if bike.alive}

        # 2. Request moves in parallel
        futures = {}
        for bike in self.bikes:
            if bike.alive:
                futures[bike.player_id] = self.executor.submit(bike.get_next_move, current_states[bike.player_id])

        # 3. Collect moves with a timeout
        next_moves = {}
        for bike in self.bikes:
            if bike.alive:
                try:
                    next_moves[bike.player_id] = futures[bike.player_id].result(timeout=AGENT_TIMEOUT)
                except Exception as e:
                    print(f"Timeout/Error for player {bike.player_id}: {e}")
                    next_moves[bike.player_id] = bike.dir

        # 4. Collect all blocked cells
        all_blocked = set()
        for bike in self.bikes:
            all_blocked.update(bike.trail)

        # 5. Move everyone simultaneously
        for bike in self.bikes:
            if bike.alive:
                other_heads = [b.head for b in self.bikes if b.player_id != bike.player_id and b.alive]
                bike.step(next_moves[bike.player_id], all_blocked, other_heads)

        # 6. Check if game is over
        alive_count = sum(1 for b in self.bikes if b.alive)
        if alive_count <= 1:
            self.done = True
            self.executor.shutdown(wait=False)

class Renderer:
    def __init__(self, screen):
        self.screen = screen
        self.font_logo = pygame.font.SysFont("consolas", 96, bold=True)
        self.font_big = pygame.font.SysFont("consolas", 48, bold=True)
        self.font = pygame.font.SysFont("consolas", 20, bold=True)
        self.font_hud = pygame.font.SysFont("consolas", 14, bold=True)
        
        self.particles = []
        self.shockwaves = []
        self.prev_alive = {}
        
        # Pre-render grid background surface
        self.grid_surf = pygame.Surface((W, H + HUD_HEIGHT))
        self.grid_surf.fill(C_BG)
        
        # Draw grid lines
        for c in range(0, W, CELL_SIZE):
            pygame.draw.line(self.grid_surf, C_GRID, (c, HUD_HEIGHT), (c, H + HUD_HEIGHT), 1)
        for r in range(0, H, CELL_SIZE):
            pygame.draw.line(self.grid_surf, C_GRID, (0, r + HUD_HEIGHT), (W, r + HUD_HEIGHT), 1)
            
        # Draw intersection crosshairs/dots every 5 cells (subtle, desaturated gray-blue)
        for c in range(0, W, CELL_SIZE * 5):
            for r in range(0, H, CELL_SIZE * 5):
                pygame.draw.rect(self.grid_surf, (45, 48, 56), (c - 1, r + HUD_HEIGHT - 1, 2, 2))
                
        # Draw glowing borders around the play area
        # Outer glow border
        pygame.draw.rect(self.grid_surf, (0, 80, 150), (0, HUD_HEIGHT, W, H), 4)
        # Inner neon border
        pygame.draw.rect(self.grid_surf, (0, 180, 255), (0, HUD_HEIGHT, W, H), 2)
        # Core white highlight border
        pygame.draw.rect(self.grid_surf, (255, 255, 255), (0, HUD_HEIGHT, W, H), 1)

        # Pre-render CRT scanlines surface
        self.scanline_surf = pygame.Surface((W, H + HUD_HEIGHT), pygame.SRCALPHA)
        for y in range(0, H + HUD_HEIGHT, 3):
            pygame.draw.line(self.scanline_surf, (0, 0, 0, 35), (0, y), (W, y))
            
        # Pre-render CRT vignette shadow surface with diagonal glass sheen reflections
        self.vignette_surf = pygame.Surface((W, H + HUD_HEIGHT), pygame.SRCALPHA)
        # 1. Curve corners shadow
        for i in range(30):
            alpha = int(75 * (1.0 - i / 30.0) ** 1.5)
            pygame.draw.rect(self.vignette_surf, (0, 0, 0, alpha), (0, i, W, 1))
            pygame.draw.rect(self.vignette_surf, (0, 0, 0, alpha), (0, H + HUD_HEIGHT - 1 - i, W, 1))
            pygame.draw.rect(self.vignette_surf, (0, 0, 0, alpha), (i, 0, 1, H + HUD_HEIGHT))
            pygame.draw.rect(self.vignette_surf, (0, 0, 0, alpha), (W - 1 - i, 0, 1, H + HUD_HEIGHT))
        # 2. Diagonal glass sheens for curved CRT feel
        pygame.draw.polygon(self.vignette_surf, (255, 255, 255, 6), [(W - 220, 0), (W - 140, 0), (0, H + HUD_HEIGHT - 140), (0, H + HUD_HEIGHT - 220)])
        pygame.draw.polygon(self.vignette_surf, (255, 255, 255, 12), [(W - 100, 0), (W, 0), (W, 100)])

    def spawn_explosion(self, grid_pos, color):
        import math
        cx = grid_pos[0] * CELL_SIZE + CELL_SIZE // 2
        cy = grid_pos[1] * CELL_SIZE + CELL_SIZE // 2 + HUD_HEIGHT
        
        # Spawn de-res shockwave ring
        self.shockwaves.append({
            'pos': [cx, cy],
            'radius': 4.0,
            'max_radius': 45.0,
            'color': color,
            'speed': 1.8
        })
        
        # Spawn de-res particles
        for _ in range(45):
            angle = random.uniform(0, 2 * 3.14159)
            speed = random.uniform(1.5, 5.0)
            vx = speed * math.cos(angle)
            vy = speed * math.sin(angle)
            life = random.randint(20, 45)
            size = random.randint(2, 6)
            self.particles.append({
                'pos': [cx, cy],
                'vel': [vx, vy],
                'color': color,
                'life': life,
                'max_life': life,
                'size': size
            })

    def draw(self, game):
        # 1. Draw pre-rendered grid background
        self.screen.blit(self.grid_surf, (0, 0))
        
        # 2. Draw HUD Dashboard (top 60 pixels)
        hud_rect = pygame.Rect(0, 0, W, HUD_HEIGHT)
        pygame.draw.rect(self.screen, (12, 12, 22), hud_rect)
        # Tech divider line
        pygame.draw.line(self.screen, (0, 180, 255), (0, HUD_HEIGHT - 2), (W, HUD_HEIGHT - 2), 2)
        
        # Draw status panels for all players
        col_w = W // 4
        for bike in game.bikes:
            # Check if this bike just died to trigger explosion particles
            was_alive = self.prev_alive.get(bike.player_id, True)
            if was_alive and not bike.alive:
                self.spawn_explosion(bike.head, bike.color)
            self.prev_alive[bike.player_id] = bike.alive
            
            x_start = bike.player_id * col_w
            # Draw panel borders
            pygame.draw.line(self.screen, (25, 30, 50), (x_start, 0), (x_start, HUD_HEIGHT - 2), 1)
            
            # Display Team Info
            raw_name = getattr(bike.agent, 'team_name', f"TEAM {bike.player_id + 1}")
            clean_name = raw_name.replace("team_", "").replace("_", " ").upper()
            
            # Draw glowing team name
            txt_color = bike.color
            name_surf = self.font_hud.render(clean_name, True, txt_color)
            name_rect = name_surf.get_rect(topleft=(x_start + 15, 10))
            self.screen.blit(name_surf, name_rect)
            
            # Status Text and Dot
            status_text = "ACTIVE" if bike.alive else "DE-RES"
            status_color = (0, 255, 150) if bike.alive else (150, 20, 20)
            status_surf = self.font_hud.render(status_text, True, status_color)
            status_rect = status_surf.get_rect(topleft=(x_start + 30, 30))
            self.screen.blit(status_surf, status_rect)
            
            # Status Dot
            dot_color = (0, 255, 150) if bike.alive else (255, 50, 50)
            dot_pos = (x_start + 20, 37)
            # Glowing indicator dot
            if bike.alive:
                pygame.draw.circle(self.screen, (*dot_color, 80), dot_pos, 6) # Glow
            pygame.draw.circle(self.screen, dot_color, dot_pos, 4)

        # 3. Draw Trails and Light Cycles
        glow_surf = pygame.Surface((W, H + HUD_HEIGHT), pygame.SRCALPHA)
        glow_surf.fill((0, 0, 0, 0))
        
        # 3.1 Draw expanding shockwaves
        active_shockwaves = []
        for sw in self.shockwaves:
            sw['radius'] += sw['speed']
            if sw['radius'] < sw['max_radius']:
                active_shockwaves.append(sw)
                progress = sw['radius'] / sw['max_radius']
                alpha = int(180 * (1.0 - progress))
                pygame.draw.circle(glow_surf, (*sw['color'], alpha), (int(sw['pos'][0]), int(sw['pos'][1])), int(sw['radius']), 3)
        self.shockwaves = active_shockwaves
        
        # 3.2 Draw trails with seamless rounded corners
        for bike in game.bikes:
            # Convert grid path coordinates to pixels (adding HUD_HEIGHT offset)
            points = []
            for col, row in bike.trail_list:
                px = col * CELL_SIZE + CELL_SIZE // 2
                py = row * CELL_SIZE + CELL_SIZE // 2 + HUD_HEIGHT
                points.append((px, py))
            
            if len(points) >= 2:
                # Outer wide trail glow
                pygame.draw.lines(glow_surf, (*bike.color, 45), False, points, 14)
                # Inner trail glow
                pygame.draw.lines(glow_surf, (*bike.color, 120), False, points, 8)
                # Primary color trail core
                pygame.draw.lines(glow_surf, bike.color, False, points, 4)
                # Hot white inner core
                pygame.draw.lines(glow_surf, (255, 255, 255, 255), False, points, 2)
            elif len(points) == 1:
                # Single start cell rendering
                rect = pygame.Rect(points[0][0] - 4, points[0][1] - 4, 8, 8)
                pygame.draw.rect(glow_surf, bike.color, rect)
            
            # Draw active Bike Head (detailed top-down vector Light Cycle pointer)
            if bike.alive and len(points) > 0:
                cx, cy = points[-1]
                dx, dy = bike.dir
                
                # Render detailed top-down vector Light Cycle (fully colored in team color with white panel details)
                if dy == -1: # UP
                    # Body fill (encompasses wheels, chassis, canopy)
                    pygame.draw.rect(glow_surf, bike.color, (cx - 5, cy - 9, 10, 18))
                    # White outlines to define components
                    pygame.draw.rect(glow_surf, (255, 255, 255), (cx - 5, cy - 5, 10, 10), 1) # main chassis outline
                    pygame.draw.rect(glow_surf, (255, 255, 255), (cx - 3, cy - 9, 6, 4), 1)   # front wheel outline
                    pygame.draw.rect(glow_surf, (255, 255, 255), (cx - 3, cy + 5, 6, 4), 1)   # rear wheel outline
                    pygame.draw.rect(glow_surf, (255, 255, 255), (cx - 3, cy - 3, 6, 4), 1)   # canopy outline
                elif dy == 1: # DOWN
                    # Body fill
                    pygame.draw.rect(glow_surf, bike.color, (cx - 5, cy - 9, 10, 18))
                    # White outlines to define components
                    pygame.draw.rect(glow_surf, (255, 255, 255), (cx - 5, cy - 5, 10, 10), 1) # main chassis outline
                    pygame.draw.rect(glow_surf, (255, 255, 255), (cx - 3, cy + 5, 6, 4), 1)   # front wheel outline
                    pygame.draw.rect(glow_surf, (255, 255, 255), (cx - 3, cy - 9, 6, 4), 1)   # rear wheel outline
                    pygame.draw.rect(glow_surf, (255, 255, 255), (cx - 3, cy - 1, 6, 4), 1)   # canopy outline
                elif dx == -1: # LEFT
                    # Body fill
                    pygame.draw.rect(glow_surf, bike.color, (cx - 9, cy - 5, 18, 10))
                    # White outlines to define components
                    pygame.draw.rect(glow_surf, (255, 255, 255), (cx - 5, cy - 5, 10, 10), 1) # main chassis outline
                    pygame.draw.rect(glow_surf, (255, 255, 255), (cx - 9, cy - 3, 4, 6), 1)   # front wheel outline
                    pygame.draw.rect(glow_surf, (255, 255, 255), (cx + 5, cy - 3, 4, 6), 1)   # rear wheel outline
                    pygame.draw.rect(glow_surf, (255, 255, 255), (cx - 3, cy - 3, 4, 6), 1)   # canopy outline
                else: # RIGHT
                    # Body fill
                    pygame.draw.rect(glow_surf, bike.color, (cx - 9, cy - 5, 18, 10))
                    # White outlines to define components
                    pygame.draw.rect(glow_surf, (255, 255, 255), (cx - 5, cy - 5, 10, 10), 1) # main chassis outline
                    pygame.draw.rect(glow_surf, (255, 255, 255), (cx + 5, cy - 3, 4, 6), 1)   # front wheel outline
                    pygame.draw.rect(glow_surf, (255, 255, 255), (cx - 9, cy - 3, 4, 6), 1)   # rear wheel outline
                    pygame.draw.rect(glow_surf, (255, 255, 255), (cx - 1, cy - 3, 4, 6), 1)   # canopy outline
                
                # Exhaust Sparks
                opp_x, opp_y = -dx * 3, -dy * 3
                vx = opp_x + random.uniform(-1.0, 1.0)
                vy = opp_y + random.uniform(-1.0, 1.0)
                self.particles.append({
                    'pos': [cx, cy],
                    'vel': [vx, vy],
                    'color': bike.color,
                    'life': random.randint(6, 16),
                    'max_life': 16,
                    'size': random.randint(1, 3)
                })

        # 4. Update and Draw Particles
        active_particles = []
        for p in self.particles:
            p['pos'][0] += p['vel'][0]
            p['pos'][1] += p['vel'][1]
            p['vel'][0] *= 0.95
            p['vel'][1] *= 0.95
            p['life'] -= 1
            
            if p['life'] > 0:
                active_particles.append(p)
                alpha = int(255 * (p['life'] / p['max_life']))
                psize = p['size']
                rect = pygame.Rect(int(p['pos'][0] - psize//2), int(p['pos'][1] - psize//2), psize, psize)
                pygame.draw.rect(glow_surf, (*p['color'], alpha), rect)
        self.particles = active_particles

        # Blit all glows and cycle heads to screen
        self.screen.blit(glow_surf, (0, 0))
        
        # 5. CRT Scanlines (with subtle dynamic analog flicker) and Vignette overlay
        self.screen.blit(self.vignette_surf, (0, 0))
        flicker_alpha = 20 + random.randint(0, 12)
        self.scanline_surf.set_alpha(flicker_alpha)
        self.screen.blit(self.scanline_surf, (0, 0))

    def draw_start_screen(self):
        self.screen.fill(C_BG)
        t = pygame.time.get_ticks() / 1000.0
        
        # Vanishing Point
        vp_x = W // 2
        vp_y = (H + HUD_HEIGHT) // 2 - 40
        
        # Perspective grid lines
        for x in range(-W, 2 * W, 80):
            pygame.draw.line(self.screen, (15, 35, 75), (vp_x, vp_y), (x, H + HUD_HEIGHT), 1)
            
        # Horizontal moving waves (Perspective Grid Floor)
        speed = 0.4
        offset = (t * speed) % 1.0
        z_val = offset
        while z_val < 1.0:
            y = vp_y + (H + HUD_HEIGHT - vp_y) * (z_val ** 2.2)
            # Fade line brightness with distance/depth
            brightness = int(z_val * 120)
            col = (int(brightness * 0.1), int(brightness * 0.6), brightness)
            pygame.draw.line(self.screen, col, (0, int(y)), (W, int(y)), 1)
            z_val += 0.08
            
        # Draw Neon Grid Logo Box
        box_y = vp_y - 80
        # TRON Logo Glowing Text
        logo_txt = "T R O N"
        for dx, dy in [(-3,-3), (3,-3), (-3,3), (3,3), (-1,-1), (1,-1), (-1,1), (1,1)]:
            glow_text = self.font_logo.render(logo_txt, True, (0, 80, 200))
            rect = glow_text.get_rect(center=(W//2 + dx, box_y + dy))
            self.screen.blit(glow_text, rect)
            
        core_text = self.font_logo.render(logo_txt, True, (255, 255, 255))
        rect = core_text.get_rect(center=(W//2, box_y))
        self.screen.blit(core_text, rect)
        
        # Subtitle: AI Competition
        sub_txt = "A I   C O M P E T I T I O N"
        for dx, dy in [(-2,-2), (2,-2), (-2,2), (2,2)]:
            glow_sub = self.font_big.render(sub_txt, True, (180, 80, 0))
            rect_sub = glow_sub.get_rect(center=(W//2 + dx, box_y + 80 + dy))
            self.screen.blit(glow_sub, rect_sub)
            
        core_sub = self.font_big.render(sub_txt, True, (255, 160, 0))
        rect_sub = core_sub.get_rect(center=(W//2, box_y + 80))
        self.screen.blit(core_sub, rect_sub)
        
        # Flashing spacebar prompt
        flash = int(t * 2.0) % 2 == 0
        p_color = (0, 210, 255) if flash else (0, 60, 90)
        text_prompt = self.font.render("PRESS SPACE TO ENTER THE GRID", True, p_color)
        rect_prompt = text_prompt.get_rect(center=(W//2, box_y + 160))
        self.screen.blit(text_prompt, rect_prompt)
        
        # Blit CRT overlays
        self.screen.blit(self.vignette_surf, (0, 0))
        self.screen.blit(self.scanline_surf, (0, 0))

    def draw_winner(self, game):
        winners = [b for b in game.bikes if b.alive]
        t = pygame.time.get_ticks() / 1000.0
        
        overlay = pygame.Surface((W, H + HUD_HEIGHT), pygame.SRCALPHA)
        overlay.fill((5, 5, 15, 210)) # dark blue-tint transparent overlay
        
        if winners:
            winner_text = f"TEAM {winners[0].player_id + 1} SURVIVES"
            color = winners[0].color
            raw_name = getattr(winners[0].agent, 'team_name', f"TEAM {winners[0].player_id + 1}")
            team_name = raw_name.replace("team_", "").replace("_", " ").upper()
            sub_text = f"CONGRATULATIONS TO {team_name}"
        else:
            winner_text = "GRID DE-RESOLUTION (DRAW)"
            color = (255, 50, 50)
            sub_text = "ALL LIGHT CYCLES CRASHED"
            
        # Draw winner glowing title
        for dx, dy in [(-3,-3), (3,-3), (-3,3), (3,3)]:
            glow_win = self.font_big.render(winner_text, True, (color[0]//2, color[1]//2, color[2]//2))
            rect_win = glow_win.get_rect(center=(W//2 + dx, (H + HUD_HEIGHT)//2 - 40 + dy))
            overlay.blit(glow_win, rect_win)
            
        core_win = self.font_big.render(winner_text, True, color)
        rect_win = core_win.get_rect(center=(W//2, (H + HUD_HEIGHT)//2 - 40))
        overlay.blit(core_win, rect_win)
        
        # Subtext details
        sub_surf = self.font.render(sub_text, True, (200, 220, 255))
        rect_sub = sub_surf.get_rect(center=(W//2, (H + HUD_HEIGHT)//2 + 20))
        overlay.blit(sub_surf, rect_sub)
        
        # Flashing instruction prompt
        flash = int(t * 2.0) % 2 == 0
        prompt_color = (0, 210, 255) if flash else (0, 60, 90)
        inst_surf = self.font.render("PRESS R TO RESTART  |  PRESS Q TO QUIT", True, prompt_color)
        rect_inst = inst_surf.get_rect(center=(W//2, (H + HUD_HEIGHT)//2 + 80))
        overlay.blit(inst_surf, rect_inst)
        
        self.screen.blit(overlay, (0, 0))
        
        # CRT filters on top
        self.screen.blit(self.vignette_surf, (0, 0))
        self.screen.blit(self.scanline_surf, (0, 0))
