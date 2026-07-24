import sys
import os
# pyrefly: ignore [missing-import]
import pygame

# --- FIX DEI PERCORSI (Fondamentale!) ---
# 1. Troviamo la cartella radice del progetto (AI_Competition_25_26_Tron)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 2. Diciamo a Python che la radice del progetto esiste ed è il punto di partenza
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# 3. Aggiungiamo anche la cartella delle librerie esterne
LIB_PATH = os.path.join(BASE_DIR, "libraries")
if LIB_PATH not in sys.path:
    sys.path.append(LIB_PATH)
# -----------------------------------------

# Ora Python capirà perfettamente cosa significa "src.core..."!
from src.core.config import SOLVER_PATH, FPS, HUD_HEIGHT
from src.core.game import TronGame, Renderer, W, H
from src.teams.team_Kali.agent import KaliAgent
from src.teams.team_Bivongi.agent import BivongiAgent
from src.teams.team_Paonessa_Caligiuri.agent import PaonessaCaligiuriAgent
from src.teams.team_Albert_and_Einstein.agent import AlbertEinsteinAgent

def main():
    pygame.init()
    screen = pygame.display.set_mode((W, H + HUD_HEIGHT))
    pygame.display.set_caption("Tron AI Competition")
    clock = pygame.time.Clock()
    
    renderer = Renderer(screen)
    
    # Instantiate agents
    agents = [
        KaliAgent(player_id=0, solver_path=SOLVER_PATH),
        BivongiAgent(player_id=1, solver_path=SOLVER_PATH),
        PaonessaCaligiuriAgent(player_id=2, solver_path=SOLVER_PATH),
        AlbertEinsteinAgent(player_id=3, solver_path=SOLVER_PATH)
    ]
    
    game = TronGame(agents)
    
    STATE_START = "start"
    STATE_PLAYING = "playing"
    STATE_OVER = "over"
    state = STATE_START
    
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            
            if event.type == pygame.KEYDOWN:
                if state == STATE_START and event.key == pygame.K_SPACE:
                    state = STATE_PLAYING
                elif state == STATE_OVER and event.key == pygame.K_r:
                    game = TronGame(agents)
                    state = STATE_PLAYING
                elif event.key == pygame.K_q:
                    running = False

        if state == STATE_START:
            renderer.draw_start_screen()
        
        elif state == STATE_PLAYING:
            game.update()
            renderer.draw(game)
            if game.done:
                state = STATE_OVER
        
        elif state == STATE_OVER:
            renderer.draw(game)
            renderer.draw_winner(game)
            
        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()

if __name__ == "__main__":
    main()
