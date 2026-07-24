import os
import sys
import typing
from abc import ABC, abstractmethod

# --- PATCH PER PYTHON 3.14 (Salva EmbASP) ---
sys.modules['typing.io'] = typing
# --------------------------------------------

# Calculate root repo directory and add EmbASP-Python to path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EMBASP_PATH = os.path.join(BASE_DIR, "libraries", "EmbASP-Python")
if EMBASP_PATH not in sys.path:
    sys.path.append(EMBASP_PATH)

try:
    # pyrefly: ignore [missing-import]
    from embasp.platforms.desktop.desktop_handler import DesktopHandler
    # pyrefly: ignore [missing-import]
    from embasp.specializations.dlv2.desktop.dlv2_desktop_service import DLV2DesktopService
    # pyrefly: ignore [missing-import]
    from embasp.languages.asp.asp_input_program import ASPInputProgram
    # pyrefly: ignore [missing-import]
    from embasp.base.option_descriptor import OptionDescriptor
except ImportError as e:
    print(f"\n[FATAL ERROR] Libreria EmbASP non trovata!")
    print(f"Assicurati che la cartella 'EmbASP-Python' sia presente in '{EMBASP_PATH}'.")
    print(f"Errore tecnico: {e}")
    sys.exit(1)

class TronAgent(ABC):
    """
    Base class for Tron agents using EmbASP.
    Works like a Thread: the base class handles the execution logic,
    and child classes implement the specific ASP interaction.
    """

    def __init__(self, team_name, player_id, solver_path, dlv_path):
        self.team_name = team_name
        self.player_id = player_id
        self.solver_path = solver_path
        if not os.path.exists(self.solver_path):
            print(f"\n[FATAL ERROR] Eseguibile DLV non trovato!")
            print(f"Percorso specificato: {self.solver_path}")
            print(f"Assicurati che il percorso in src/core/config.py sia corretto.")
            sys.exit(1)

        self.dlv_path = dlv_path
        
        self.DIR_TO_INT = {(0, -1): 0, (0, 1): 1, (-1, 0): 2, (1, 0): 3}
        self.INT_TO_DIR = {0: (0, -1), 1: (0, 1), 2: (-1, 0), 3: (1, 0)}

        self.use_base_dlv = False
        if not os.path.exists(self.dlv_path):
            print(f"[WARNING] {self.team_name} (ID: {self.player_id}): file DLV '{self.dlv_path}' non trovato. Verrà utilizzata la base logic ASP di interfaccia.")
            self.use_base_dlv = True

        self.error_printed = False

    def get_move(self, game_state):
        """
        Template method that handles the EmbASP workflow.
        """
        try:
            # 1. Initialize EmbASP
            service = DLV2DesktopService(self.solver_path)
            handler = DesktopHandler(service)
            input_program = ASPInputProgram()
            
            # 2. Add the team logic file OR the base logic file
            if self.use_base_dlv:
                base_logic_path = os.path.join(os.path.dirname(__file__), "base_logic.dlv")
                input_program.add_files_path(base_logic_path)
            else:
                input_program.add_files_path(self.dlv_path)
            
            # 3. Collect facts from the implementation OR from base logic
            if self.use_base_dlv:
                facts = self._provide_base_facts(game_state)
            else:
                facts = self.provide_facts(game_state)
                
            if facts:
                input_program.add_program(" ".join(facts))
            
            handler.add_program(input_program)
            handler.add_option(OptionDescriptor("--silent"))
            
            # 4. Run solver
            output = handler.start_sync()
            
            if output.get_errors():
                if not self.error_printed:
                    print(f"DLV Error for {self.team_name}: {output.get_errors()}")
                    self.error_printed = True
                return self.fallback_move(game_state)

            # 5. Handle results
            answer_sets = output.get_answer_sets()
            if not answer_sets:
                return self.fallback_move(game_state)
            
            # Use the last answer set
            ans = answer_sets[-1].get_answer_set()
            if self.use_base_dlv:
                return self._handle_base_answer_set(ans)
            else:
                return self.handle_answer_set(ans, game_state)

        except Exception as e:
            if not self.error_printed:
                print(f"Exception in {self.team_name} logic: {e}")
                self.error_printed = True
            return self.fallback_move(game_state)

    @abstractmethod
    def provide_facts(self, game_state):
        """
        Override this to provide ASP facts based on the game state.
        Returns: list of strings (facts).
        """
        pass

    @abstractmethod
    def handle_answer_set(self, answer_set, game_state):
        """
        Override this to extract the move from the answer set.
        Returns: tuple (dx, dy).
        """
        pass

    def _provide_base_facts(self, game_state):
        """
        Internal fact generator used exclusively by base_logic.dlv.
        """
        facts = []
        my_id = game_state['me']
        my_bike = game_state['players'][my_id]
        
        facts.append(f"my_head({my_bike['head'][0]}, {my_bike['head'][1]}).")
        d_int = self.DIR_TO_INT.get(my_bike['dir'], 0)
        facts.append(f"my_dir({d_int}).")
        
        for pid, bike in game_state['players'].items():
            # La scia rimane anche se il giocatore è morto
            for (x, y) in bike['trail']:
                facts.append(f"trail({x}, {y}).")
            
            # La testa la segnaliamo solo se è vivo ed è un nemico
            if bike['alive'] and pid != my_id:
                facts.append(f"enemy_head({bike['head'][0]}, {bike['head'][1]}).")
        
        return facts

    def _handle_base_answer_set(self, answer_set):
        """
        Internal answer set handler used exclusively by base_logic.dlv.
        """
        for atom in answer_set:
            if atom.startswith("move("):
                try:
                    d_int = int(atom[5:-1])
                    return self.INT_TO_DIR.get(d_int, (0, -1))
                except:
                    pass
        return (0, -1)

    def fallback_move(self, game_state):
        """
        Default fallback se anche la base_logic ASP fallisce o crasha tutto.
        """
        return (0, -1)

    def __str__(self):
        return f"Agent {self.team_name} (ID: {self.player_id})"