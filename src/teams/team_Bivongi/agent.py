import os
import re
import logging
from collections import deque
from src.core.interface import TronAgent

logger = logging.getLogger(__name__)

class BivongiAgent(TronAgent):
    # Direzioni standard: 0: UP, 1: DOWN, 2: LEFT, 3: RIGHT
    VECTORS = {0: (0, -1), 1: (0, 1), 2: (-1, 0), 3: (1, 0)}

    def __init__(self, player_id, solver_path):
        dlv_path = os.path.join(os.path.dirname(__file__), "logic.dlv")
        super().__init__(
            team_name="Bivongi",
            player_id=player_id,
            solver_path=solver_path,
            dlv_path=dlv_path
        )
        self.fallback_pattern = re.compile(r'move\((\d)\)')

    def provide_facts(self, game_state):
        facts = []
        try:
            board_size = game_state.get('board_size', (80, 60))
            bw, bh = board_size[0], board_size[1]
            me_id = game_state.get('me', 0)
            players = game_state.get('players', {})

            alive_count = sum(1 for p in players.values() if p.get('alive', False))
            is_endgame = alive_count <= 2

            grid = [[0 for _ in range(bw)] for _ in range(bh)]
            my_x, my_y = (0, 0)
            enemy_x, enemy_y = (0, 0)
            my_dir = 0

            for p_id, p_data in players.items():
                if not p_data.get('alive', False):
                    continue

                for pos in p_data.get('trail', set()):
                    px, py = pos[0], pos[1]
                    if 0 <= py < bh and 0 <= px < bw:
                        grid[py][px] = 1

                head_x, head_y = p_data.get('head', (0, 0))
                dir_vector = p_data.get('dir', (0, 0))

                if p_id == me_id:
                    my_x, my_y = head_x, head_y
                    if dir_vector == (0, -1):
                        my_dir = 0
                    elif dir_vector == (0, 1):
                        my_dir = 1
                    elif dir_vector == (-1, 0):
                        my_dir = 2
                    elif dir_vector == (1, 0):
                        my_dir = 3
                else:
                    enemy_x, enemy_y = head_x, head_y

            # Facts Generation
            facts.append(f"my_dir({my_dir}).")
            facts.append(f"phase({'endgame' if is_endgame else 'combat'}).")

            space_metrics, voronoi_metrics, enemy_dist = self._analyze_grid(
                grid, (my_x, my_y), (enemy_x, enemy_y)
            )

            for d, vec in self.VECTORS.items():
                nx, ny = my_x + vec[0], my_y + vec[1]

                if not self._is_valid_cell(grid, nx, ny):
                    facts.append(f"space({d}, 0).")
                    continue

                facts.append(f"space({d}, {space_metrics.get(d, 0)}).")
                facts.append(f"voronoi({d}, {voronoi_metrics.get(d, 0)}).")
                facts.append(f"enemy_dist({d}, {enemy_dist.get(d, 999)}).")

            # Territory Advantage
            my_total_v = sum(voronoi_metrics.values())
            enemy_total_v = sum(space_metrics.values()) - my_total_v
            facts.append(f"territory_adv({int(my_total_v - enemy_total_v)}).")

        except Exception as e:
            logger.error(f"Errore critico durante la costruzione dei fatti: {e}", exc_info=True)

        return facts

    def handle_answer_set(self, answer_set, game_state):
        if not answer_set:
            logger.warning("Answer set vuoto dal DLV. Esecuzione fallback.")
            return self.fallback_move(game_state)

        try:
            match = re.search(r'move\((\d)\)', str(answer_set))
            if match:
                return self.VECTORS[int(match.group(1))]

            logger.warning(f"Predicato move/1 non trovato. Raw AS: {answer_set}")
            return self.fallback_move(game_state)

        except Exception as e:
            logger.critical(f"Parsing dell'answer set fallito: {e}")
            return self.fallback_move(game_state)

    def _get_true_enemy_distances(self, grid, enemy_pos):
        """
        Mappa le distanze reali dall'avversario usando BFS (aggira i muri).
        """
        distances = {}
        queue = deque([(enemy_pos[0], enemy_pos[1], 0)])
        visited = set([(enemy_pos[0], enemy_pos[1])])

        while queue:
            x, y, dist = queue.popleft()
            distances[(x, y)] = dist

            for vec in self.VECTORS.values():
                nx, ny = x + vec[0], y + vec[1]
                if self._is_valid_cell(grid, nx, ny) and (nx, ny) not in visited:
                    visited.add((nx, ny))
                    queue.append((nx, ny, dist + 1))

        return distances

    def _analyze_grid(self, grid, my_pos, enemy_pos):
        """
        Esegue la valutazione tattica tramite BFS multi-sorgente.
        """
        space = {0: 0, 1: 0, 2: 0, 3: 0}
        voronoi = {0: 0, 1: 0, 2: 0, 3: 0}
        enemy_dist = {0: 999, 1: 999, 2: 999, 3: 999}

        # Pre-calcolo mappa distanze nemiche reali
        true_enemy_distances = self._get_true_enemy_distances(grid, enemy_pos)

        queue = deque()
        visited = {}

        # BFS Multi-Source
        for d, vec in self.VECTORS.items():
            nx, ny = my_pos[0] + vec[0], my_pos[1] + vec[1]
            if self._is_valid_cell(grid, nx, ny):
                queue.append((nx, ny, 'me', d, 1))
                visited[(nx, ny)] = ('me', 1)
                space[d] += 1
                voronoi[d] += 1
                enemy_dist[d] = true_enemy_distances.get((nx, ny), 999)

        for vec in self.VECTORS.values():
            ex, ey = enemy_pos[0] + vec[0], enemy_pos[1] + vec[1]
            if self._is_valid_cell(grid, ex, ey) and (ex, ey) not in visited:
                queue.append((ex, ey, 'enemy', None, 1))
                visited[(ex, ey)] = ('enemy', 1)

        while queue:
            x, y, owner, start_dir, dist = queue.popleft()

            for vec in self.VECTORS.values():
                nx, ny = x + vec[0], y + vec[1]

                if self._is_valid_cell(grid, nx, ny):
                    if (nx, ny) not in visited:
                        visited[(nx, ny)] = (owner, dist + 1)
                        queue.append((nx, ny, owner, start_dir, dist + 1))

                        if owner == 'me':
                            space[start_dir] += 1
                            voronoi[start_dir] += 1
                    else:
                        prev_owner, prev_dist = visited[(nx, ny)]
                        if owner == 'me' and prev_owner == 'enemy' and dist + 1 == prev_dist:
                            voronoi[start_dir] += 0.5

        return space, voronoi, enemy_dist

    @staticmethod
    def _is_valid_cell(grid, x, y):
        try:
            return 0 <= y < len(grid) and 0 <= x < len(grid[0]) and grid[y][x] == 0
        except IndexError:
            return False