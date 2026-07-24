import os

# Base directory of the project
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# --- Game Engine Configuration ---
CELL_SIZE = 10
COLS = 80
ROWS = 60
FPS = 60

# --- Competition Configuration ---
AGENT_TIMEOUT = 5.0  # Seconds to wait for an agent's move

# --- Solver Configuration ---
import platform as _platform
SOLVER_PATH = os.path.join(BASE_DIR, "assets", "dlv-2.1.1-windows64.exe") if _platform.system() == "Windows" else os.path.join(BASE_DIR, "assets", "dlv-2.1.2-arm64")

# --- UI & Visuals ---
HUD_HEIGHT = 60
C_BG = (10, 10, 18)
C_GRID = (24, 26, 32)
C_BORDER = (0, 180, 255)
C_TEXT = (220, 240, 255)

PLAYER_COLORS = [
    ((0, 210, 255), (255, 255, 255)),   # Team 1: Cyan
    ((255, 160, 0), (255, 255, 255)),   # Team 2: Orange
    ((0, 255, 100), (255, 255, 255)),   # Team 3: Green
    ((255, 50, 50), (255, 255, 255)),   # Team 4: Red
]

# --- Directions ---
UP = (0, -1)
DOWN = (0, 1)
LEFT = (-1, 0)
RIGHT = (1, 0)
ALL_DIRS = [UP, DOWN, LEFT, RIGHT]

