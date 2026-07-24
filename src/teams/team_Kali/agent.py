import os
from collections import deque
from src.core.interface import TronAgent

class KaliAgent(TronAgent):
    def __init__(self, player_id, solver_path):
        dlv_path = os.path.join(os.path.dirname(__file__), "AM.dlv")
        super().__init__(
            team_name="Kali", 
            player_id=player_id, 
            solver_path=solver_path, 
            dlv_path=dlv_path
        )

    def provide_facts(self, game_state):
        """
        Fatti passati a python e precalcoli:
        - my_bfs(X,Y,D):                distanza BFS reale dalla nostra testa a (X,Y)
        - enemy_bfs(X,Y,D):             distanza BFS minima da qualsiasi nemico vivo a (X,Y)
        - cand_bfs(Dir,X,Y,D):          distanza BFS dal candidato Dir a (X,Y)
        - diff_hx(X,DX), diff_hy(Y,DY): distanza Manhattan decomposta
        - isolated:                     se la nostra BFS non interseca alcun nemico
        """
        facts = []
        my_id = game_state['me']
        my_bike = game_state['players'][my_id]
        
        # 1. Direzione corrente
        dir_to_str = {(0, -1): "up", (0, 1): "down", (-1, 0): "left", (1, 0): "right"}
        curr_dir = dir_to_str.get(my_bike['dir'], "up")
        facts.append(f"current_direction({curr_dir}).")
        
        # 2. Testa e stato
        head_x, head_y = my_bike['head']
        facts.append(f"head(p1, {head_x}, {head_y}).")

        if my_bike['alive']:
            facts.append("alive(p1).")
        
        # 3. Scie (separate: nostre vs nemiche)
        trail_len = len(my_bike['trail'])
        for i, (x, y) in enumerate(my_bike['trail']):
            facts.append(f"trail({x},{y}).")
            facts.append(f"my_trail({x},{y}).")
            age = trail_len - i
            facts.append(f"my_trail_age({x},{y},{age}).")
        
        # 4. Nemici e scie nemiche
        opponent_number = 2
        for playerId, bike in game_state['players'].items():
            if playerId != my_id:
                for (x, y) in bike['trail']:
                    facts.append(f"trail({x},{y}).")
                    facts.append(f"enemy_trail({x},{y}).")
                
                p_name = f"p{opponent_number}"
                opponent_number += 1

                if bike['alive']:
                    facts.append(f"alive({p_name}).")
                    facts.append(f"head({p_name},{bike['head'][0]},{bike['head'][1]}).")
        
        # 5.Manhattan
        for x in range(80):
            facts.append(f"diff_hx({x},{abs(x - head_x)}).")
        for y in range(60):
            facts.append(f"diff_hy({y},{abs(y - head_y)}).")
            
        # 6. Blocked set
        cols, rows = game_state['board_size']
        blocked = set()
        for playerId, bike in game_state['players'].items():
            blocked.update(bike['trail'])
            if bike['alive']:
                blocked.add(bike['head'])
        
        # 7. BFS dalla nostra testa
        my_dist = {(head_x, head_y): 0}
        my_queue = deque([(head_x, head_y, 0)])
        while my_queue:
            x, y, d = my_queue.popleft()
            for dx, dy in [(0, -1), (0, 1), (-1, 0), (1, 0)]:
                nx, ny = x + dx, y + dy
                if 0 <= nx < cols and 0 <= ny < rows and (nx, ny) not in blocked and (nx, ny) not in my_dist:
                    my_dist[(nx, ny)] = d + 1
                    my_queue.append((nx, ny, d + 1))
                    
        MAX_VISION_CELLS = 4800
        
        for (x, y), d in list(my_dist.items())[:MAX_VISION_CELLS]:
            if (x, y) != (head_x, head_y):
                facts.append(f"my_bfs({x},{y},{d}).")
        
        # 8. BFS multi-sorgente da tutti i nemici
        enemy_dist = {}
        enemy_queue = deque()
        for playerId, bike in game_state['players'].items():
            if playerId != my_id and bike['alive']:
                ex, ey = bike['head']
                enemy_queue.append((ex, ey, 0))
                enemy_dist[(ex, ey)] = 0
        while enemy_queue:
            x, y, d = enemy_queue.popleft()
            for dx, dy in [(0, -1), (0, 1), (-1, 0), (1, 0)]:
                nx, ny = x + dx, y + dy
                if 0 <= nx < cols and 0 <= ny < rows and (nx, ny) not in blocked:
                    if (nx, ny) not in enemy_dist:
                        enemy_dist[(nx, ny)] = d + 1
                        enemy_queue.append((nx, ny, d + 1))
        for (x, y), d in list(enemy_dist.items())[:MAX_VISION_CELLS]:
            facts.append(f"enemy_bfs({x},{y},{d}).")
        
        # 9. Candidati e BFS per candidato
        candidates = {}
        for direction_id, dir_val in [("up", (0, -1)), ("down", (0, 1)), ("left", (-1, 0)), ("right", (1, 0))]:
            if dir_val[0] == -my_bike['dir'][0] and dir_val[1] == -my_bike['dir'][1]:
                continue
            nx, ny = head_x + dir_val[0], head_y + dir_val[1]
            if 0 <= nx < cols and 0 <= ny < rows and (nx, ny) not in blocked:
                candidates[direction_id] = (nx, ny)
        
        any_enemy_reachable = False
        for direction_id, (cx, cy) in candidates.items():
            cand_dist = {(cx, cy): 0}
            cand_queue = deque([(cx, cy, 0)])
            while cand_queue:
                x, y, d = cand_queue.popleft()
                if (x, y) in enemy_dist:
                    any_enemy_reachable = True
                for dx, dy in [(0, -1), (0, 1), (-1, 0), (1, 0)]:
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < cols and 0 <= ny < rows and (nx, ny) not in blocked and (nx, ny) not in cand_dist:
                        cand_dist[(nx, ny)] = d + 1
                        cand_queue.append((nx, ny, d + 1))
            for (x, y), d in list(cand_dist.items())[:MAX_VISION_CELLS]:
                facts.append(f"cand_bfs({direction_id},{x},{y},{d}).")
        
        # 10. Isolated: nessun nemico raggiungibile dalla nostra BFS
        if candidates and not any_enemy_reachable:
            facts.append("isolated.")
        
        return facts

    def handle_answer_set(self, answer_set, game_state):
        """
        Parse the move and vision data from the answer set.
        """
        move = None
        for atom in answer_set:
            if atom.startswith("move("):
                try:
                    dir_int = int(atom[5:-1])
                    move = self.INT_TO_DIR.get(dir_int, (0, -1))
                except: pass
        final_move = move if move else self.fallback_move(game_state)
        return final_move
