import os
from collections import deque
from src.core.interface import TronAgent

GRID_COLUMNS = 80
GRID_ROWS = 60
DIRECTIONS = [(0, -1), (0, 1), (-1, 0), (1, 0)]  # UP, DOWN, LEFT, RIGHT


class AlbertEinsteinAgent(TronAgent):

    def __init__(self, player_id, solver_path):
        super().__init__(
            team_name="Albert and Einstein",
            player_id=player_id,
            solver_path=solver_path,
            dlv_path=os.path.join(os.path.dirname(__file__), "logic.dlv"),
        )

    # bfs
    def _bfs(self, sources, obstacles):
        distances = {}
        queue = deque()
        for source in sources:
            if source not in obstacles:
                distances[source] = 0
                queue.append(source)
        while queue:
            current_x, current_y = queue.popleft()
            distance = distances[(current_x, current_y)]
            for delta_x, delta_y in DIRECTIONS:
                next_x, next_y = current_x + delta_x, current_y + delta_y
                if 0 <= next_x < GRID_COLUMNS and 0 <= next_y < GRID_ROWS:
                    if (next_x, next_y) not in obstacles and (next_x, next_y) not in distances:
                        distances[(next_x, next_y)] = distance + 1
                        queue.append((next_x, next_y))
        return distances

    #  calcola quante celle sono raggiungibili prima dell'avversario
    def check_space(self, start_cell, enemy_distances, obstacles):
        queue = deque([start_cell])
        my_distances = {start_cell: 0}
        my_space = 0
        enemy_space = 0
        shared_space = 0

        while queue:
            current_x, current_y = queue.popleft()
            my_distance = my_distances[(current_x, current_y)]
            enemy_distance = enemy_distances.get((current_x, current_y), float("inf"))

            if my_distance < enemy_distance:
                my_space += 1
                for delta_x, delta_y in DIRECTIONS:
                    next_x, next_y = current_x + delta_x, current_y + delta_y
                    if 0 <= next_x < GRID_COLUMNS and 0 <= next_y < GRID_ROWS:
                        if (next_x, next_y) not in obstacles and (next_x, next_y) not in my_distances:
                            my_distances[(next_x, next_y)] = my_distance + 1
                            queue.append((next_x, next_y))
            elif my_distance == enemy_distance:
                shared_space += 1
            else:
                enemy_space += 1

        return my_space, enemy_space, shared_space


    # fatti ASP
    def provide_facts(self, game_state):
        facts = []
        my_player_id = game_state["me"]
        my_player_bike = game_state["players"][my_player_id]
        my_head_x, my_head_y = my_player_bike["head"]

        facts.append(f"my_head({my_head_x}, {my_head_y}).")
        facts.append(f"my_dir({self.DIR_TO_INT.get(my_player_bike['dir'], 0)}).")

        # Ostacoli e nemici
        obstacles = set()
        enemy_heads = []
        for player_id, player_bike in game_state["players"].items():
            for trail_coordinate in player_bike["trail"]:
                obstacles.add(trail_coordinate)
            if player_bike["alive"] and player_id != my_player_id:
                enemy_head_pos = player_bike["head"]
                obstacles.add(enemy_head_pos)
                enemy_heads.append(enemy_head_pos)
                facts.append(f"enemy_head({enemy_head_pos[0]}, {enemy_head_pos[1]}).")

        for x, y in obstacles:
            facts.append(f"trail({x}, {y}).")

        #calcolo mosse nemiche future
        enemy_future_positions = set()
        for enemy_x, enemy_y in enemy_heads:
            for delta_x, delta_y in DIRECTIONS:
                next_x, next_y = enemy_x + delta_x, enemy_y + delta_y
                if 0 <= next_x < GRID_COLUMNS and 0 <= next_y < GRID_ROWS and (next_x, next_y) not in obstacles:
                    enemy_future_positions.add((next_x, next_y))

        enemy_distances = self._bfs(list(enemy_future_positions), obstacles) if enemy_future_positions else {}

        for next_x, next_y in enemy_future_positions:
            facts.append(f"possible_enemy_dest({next_x}, {next_y}).")

        # calcolo cammino reale (senza contare teste degli avversari) partendo dalla nostra testa
        my_distances = self._bfs([(my_head_x, my_head_y)], obstacles - {(my_head_x, my_head_y)} - set(enemy_heads))

        if enemy_heads:
            minimum_distance = min((my_distances.get(enemy_head_pos, 9999) for enemy_head_pos in enemy_heads), default=9999)
            facts.append(f"bfs_dist_to_enemy({minimum_distance if minimum_distance != float('inf') else 9999}).")
            if minimum_distance == 9999 or minimum_distance == float("inf"):
                facts.append("separated.")
        else:
            facts.append("bfs_dist_to_enemy(9999).")
            facts.append("separated.")

        # calcolo direzioni possibili
        candidates = []
        for direction_index, (delta_x, delta_y) in self.INT_TO_DIR.items():
            next_x, next_y = my_head_x + delta_x, my_head_y + delta_y
            if not (0 <= next_x < GRID_COLUMNS and 0 <= next_y < GRID_ROWS) or (next_x, next_y) in obstacles:
                continue
            candidates.append((direction_index, next_x, next_y))
            facts.append(f"dest({direction_index}, {next_x}, {next_y}).")
            free_routes = 0
            for neighbor_delta_x, neighbor_delta_y in DIRECTIONS:
                check_x = next_x + neighbor_delta_x
                check_y = next_y + neighbor_delta_y
                if 0 <= check_x < GRID_COLUMNS and 0 <= check_y < GRID_ROWS:
                    if (check_x, check_y) not in obstacles:
                        free_routes += 1

            facts.append(f"free_routes({direction_index}, {free_routes}).")
            if free_routes == 0:
                facts.append(f"no_escape({direction_index}).")


        for direction_index, next_x, next_y in candidates:
            my_space, enemy_space, shared_space = self.check_space((next_x, next_y), enemy_distances, obstacles)
            facts.append(f"direction_space({direction_index}, {my_space}).")
            facts.append(f"enemy_space({direction_index}, {enemy_space}).")
            facts.append(f"shared_space({direction_index}, {shared_space}).")
            facts.append(f"dir_enemy_dist({direction_index}, {enemy_distances.get((next_x, next_y), 9999)}).")

        return facts

    # ------------------------------------------------------------------

    def handle_answer_set(self, answer_set, game_state):
        for atom in answer_set:
            if atom.startswith("move("):
                try:
                    return self.INT_TO_DIR.get(int(atom[5:-1]), (0, -1))
                except ValueError:
                    pass
        return self.fallback_move(game_state)