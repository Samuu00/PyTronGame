import os
from collections import deque
from src.core.interface import TronAgent

class PaonessaCaligiuriAgent(TronAgent):
    def __init__(self, player_id, solver_path):
        dlv_path = os.path.join(os.path.dirname(__file__), "logic.dlv")
        super().__init__(
            team_name="Paonessa Caligiuri", 
            player_id=player_id, 
            solver_path=solver_path, 
            dlv_path=dlv_path
        )


    def _calcola_distanze_base(self, starts, muri, width=80, height=60):
        distanze = {}
        queue = deque([(x, y, 0) for x, y in starts])
        
        while queue:
            x, y, dist = queue.popleft() 
            if (x, y) in distanze: continue 
            distanze[(x, y)] = dist 
            
            for nx, ny in [(x, y-1), (x, y+1), (x-1, y), (x+1, y)]: 
                if 0 <= nx < width and 0 <= ny < height and (nx, ny) not in muri:
                    if (nx, ny) not in distanze:
                        queue.append((nx, ny, dist + 1)) 
        return distanze
    


    def calcola_numero_vicini_safe(self, nx, ny, muri, width=80, height=60):
        vicini_safe = 0
        for nnx, nny in [(nx, ny-1), (nx, ny+1), (nx-1, ny), (nx+1, ny)]: 
            if 0 <= nnx < width and 0 <= nny < height and (nnx, nny) not in muri:
                vicini_safe += 1 
            
        return vicini_safe
        


    
    def provide_facts(self, game_state):
        facts = []
        my_id = game_state['me']
        
        my_head = None
        enemy_heads = [] 
        muri_python = set() 
        
        
        for pid, player in game_state['players'].items():
            for (x, y) in player['trail']:
                facts.append(f"trail({x}, {y}).")
                muri_python.add((x, y))
            
            if pid == my_id:
                my_head = player['head']
                facts.append(f"my_head({my_head[0]}, {my_head[1]}).")
                muri_python.add((my_head[0], my_head[1])) 
                facts.append(f"trail({my_head[0]}, {my_head[1]}).")
            elif player['alive']:
                head = player['head']
                enemy_heads.append(tuple(head))
                facts.append(f"enemy_head({head[0]}, {head[1]}).")
                facts.append(f"trail({head[0]}, {head[1]}).")
                muri_python.add((head[0], head[1]))


        if my_head and enemy_heads:
            dist_nemici = self._calcola_distanze_base(enemy_heads, muri_python)
            
            mosse = {
                0: (my_head[0], my_head[1]-1),  
                1: (my_head[0], my_head[1]+1),  
                2: (my_head[0]-1, my_head[1]),  
                3: (my_head[0]+1, my_head[1])  
            }
            
            for direzione, (nx, ny) in mosse.items():
                if not (0 <= nx < 80 and 0 <= ny < 60) or (nx, ny) in muri_python:
                    continue
                
                
                dist_fisica = self._calcola_distanze_base([(nx, ny)], muri_python)
                spazio_fisico = len(dist_fisica)

                spazio_mio = 0
                for cella, mia_d in dist_fisica.items():
                    nemico_d = dist_nemici.get(cella, float('inf'))
                    if (mia_d + 1) < nemico_d:
                        spazio_mio += 1

                distanza_centro_testa = abs(nx - 40) + abs(ny - 30)

                vicini_safe=self.calcola_numero_vicini_safe(nx,ny,muri_python)

                facts.append(
                    f"valutazione_mossa("
                    f"{direzione},"
                    f"{spazio_fisico},"
                    f"{vicini_safe},"
                    f"{spazio_mio},"
                    f"{distanza_centro_testa}"
                    f")."
                )

        return facts
    


    def handle_answer_set(self, answer_set, game_state):
        for atom in answer_set:
            if atom.startswith("move("):
                try:
                    d_int = int(atom[5:-1])
                    return self.INT_TO_DIR.get(d_int, self.fallback_move(game_state))
                except ValueError:
                    pass
        return self.fallback_move(game_state)